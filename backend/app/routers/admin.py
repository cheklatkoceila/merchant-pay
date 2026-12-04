"""Espace administrateur : validation des demandes, gestion des comptes, vue portefeuille et journal d'audit.

Toutes les routes exigent un jeton administrateur (rôle « admin » signé dans le jeton).
Chaque action sur un compte est inscrite dans le journal (qui, quoi, quand, motif).
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from .. import caisses as cz
from .. import config, geo, mailer, notifications
from ..alerts import evaluate
from ..analytics import CATEGORIES, channels, in_period, kpis, load_tx, period_bounds, period_info, previous_period, series, variations
from ..db import DATE_FMT, get_db
from ..deps import as_of_dep, current_admin, public_admin, public_merchant
from ..health import adoption_by_month, merchant_health, portfolio
from ..i18n import CATEGORY, CHANNEL, STATUS, label, lang_dep, tr
from ..schemas import AdminMerchantIn, DecisionIn, StatusIn
from ..security import hash_password
from .auth import EMAIL_RE, PHONE_RE, _new_id
from .caisses import caisses_with_stats

router = APIRouter(prefix="/admin", tags=["Administration"])
STATUSES = ("pending", "approved", "rejected", "suspended")
MEDIA = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def _audit(conn: sqlite3.Connection, admin: dict, action: str, merchant_id: str | None, detail: str = "") -> None:
    conn.execute("INSERT INTO admin_audit (admin_id, action, merchant_id, detail, created_at) VALUES (?,?,?,?,?)",
                 (admin["admin_id"], action, merchant_id, detail, datetime.now().strftime(DATE_FMT)))


def _merchant(conn: sqlite3.Connection, merchant_id: str, lang: str) -> dict:
    row = conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (merchant_id,)).fetchone()
    if not row:
        raise HTTPException(404, tr(lang, "err_merchant_not_found"))
    return dict(row)


def _summary(m: dict, lang: str) -> dict:
    """Champs d'un commerçant utiles aux listes de l'administrateur (sans secret)."""
    keep = ("merchant_id", "business_name", "owner_name", "email", "phone", "category", "city", "created_at", "approval_status",
            "rejection_reason", "email_verified", "commerce_document_name", "reviewed_at", "last_login_at", "auth_provider", "monthly_goal",
            "owner_id")
    return {**{k: m.get(k) for k in keep}, "categorie_libelle": label(CATEGORY, lang, m["category"]),
            "a_document": bool(m.get("commerce_document"))}


@router.get("/moi")
def me(admin: dict = Depends(current_admin)):
    return public_admin(admin)


# --------------------------------------------------------------------------- vue d'ensemble du portefeuille
@router.get("/vue-ensemble")
def overview(date_debut: str | None = None, date_fin: str | None = None, admin: dict = Depends(current_admin),
             conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    start, end = period_bounds(as_of, date_debut, date_fin)
    p_start, p_end = previous_period(start, end)
    tx = pd.read_sql_query(
        """SELECT t.merchant_id, t.transaction_date, t.amount, t.payment_channel, t.transaction_status, m.category, m.city
           FROM transactions t JOIN merchants m ON m.merchant_id = t.merchant_id
           WHERE m.approval_status = 'approved' AND t.transaction_date >= ? AND t.transaction_date <= ?""",
        conn, params=[p_start.strftime(DATE_FMT), end.strftime(DATE_FMT)])
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"])
    cur, prev = in_period(tx, start, end), in_period(tx, p_start, p_end)
    k, kp = kpis(cur), kpis(prev)

    counts = {s: 0 for s in STATUSES}
    for r in conn.execute("SELECT approval_status, COUNT(*) FROM merchants GROUP BY approval_status"):
        counts[r[0]] = r[1]
    waiting = conn.execute("SELECT COUNT(*) FROM merchants WHERE approval_status = 'pending' AND email_verified = 1").fetchone()[0]
    unverified = conn.execute("SELECT COUNT(*) FROM merchants WHERE approval_status = 'pending' AND email_verified = 0").fetchone()[0]

    acc = cur[cur.transaction_status == "Accepted"]
    by_cat = []
    for cat, g in cur.groupby("category"):
        ga = g[g.transaction_status == "Accepted"]
        by_cat.append({"categorie": cat, "libelle": label(CATEGORY, lang, cat), "commercants": int(g.merchant_id.nunique()),
                       "encaisse": round(float(ga.amount.sum()), 2), "taux_rejet": round(float((g.transaction_status == "Declined").mean()), 4)})
    by_cat.sort(key=lambda x: -x["encaisse"])
    by_city = (acc.groupby("city").agg(encaisse=("amount", "sum"), commercants=("merchant_id", "nunique"))
               .sort_values("encaisse", ascending=False).head(8))
    active = int(acc.merchant_id.nunique())

    rows = portfolio(conn, as_of, lang)
    scored = [r for r in rows if r["score"] is not None]
    bands = {b: sum(1 for r in scored if r["niveau"] == b) for b in ("excellent", "bon", "surveiller", "fragile")}
    risk = sorted((r for r in rows if r["signaux"] or (r["score"] is not None and r["score"] < 50)),
                  key=lambda r: (r["score"] if r["score"] is not None else -1))
    top = sorted(rows, key=lambda r: -r["mesures"]["enc30"])[:5]

    def row(r):
        m = r["mesures"]
        return {**_summary(r["merchant"], lang), "score": r["score"], "niveau": r["niveau"], "libelle": r["libelle"],
                "signaux": r["signaux"], "encaisse_30j": round(m["enc30"], 2), "variation_7j": m["variation_7j"],
                "taux_rejet_7j": round(m["taux_rejet_7j"], 4), "jours_sans_vente": m["jours_sans_vente"]}

    return {
        "carte": network_map(conn, cur, risk),
        "date_reference": as_of.isoformat(), "periode": period_info(start, end), "periode_precedente": period_info(p_start, p_end),
        "comptes": {**counts, "a_valider": waiting, "email_non_confirme": unverified, "total": sum(counts.values()),
                    "actifs_sur_periode": active},
        "indicateurs": k, "variations": variations(k, kp),
        "evolution": series(cur, start, end, "jour", lang),
        "canaux": channels(cur, lang),
        "adoption": adoption_by_month(conn, as_of, 6, lang),
        "par_categorie": by_cat,
        "par_ville": [{"ville": c or "—", "encaisse": round(float(v.encaisse), 2), "commercants": int(v.commercants)} for c, v in by_city.iterrows()],
        "sante": {"moyenne": round(sum(r["score"] for r in scored) / len(scored)) if scored else None, "repartition": bands},
        "a_risque": [row(r) for r in risk[:8]],
        "meilleurs": [row(r) for r in top],
    }


def network_map(conn: sqlite3.Connection, cur: pd.DataFrame, risk: list[dict]) -> list[dict]:
    """Une bulle par wilaya : commerçants actifs, encaissements de la période, taux de rejet et comptes à surveiller."""
    places: dict[str, dict] = {}
    at_risk = {r["merchant"]["merchant_id"] for r in risk}
    for mid, city in conn.execute("SELECT merchant_id, city FROM merchants WHERE approval_status = 'approved'"):
        loc = geo.locate(city or "")
        if not loc:
            continue
        p = places.setdefault(loc[0], {"wilaya": loc[0], "lat": loc[1], "lng": loc[2], "commercants": 0, "a_surveiller": 0,
                                        "encaisse": 0.0, "nb_transactions": 0, "taux_rejet": 0.0, "_ids": set()})
        p["commercants"] += 1
        p["a_surveiller"] += mid in at_risk
        p["_ids"].add(mid)
    for p in places.values():
        g = cur[cur.merchant_id.isin(p.pop("_ids"))]
        p["encaisse"] = round(float(g[g.transaction_status == "Accepted"].amount.sum()), 2)
        p["nb_transactions"] = int(len(g))
        p["taux_rejet"] = round(float((g.transaction_status == "Declined").mean()), 4) if len(g) else 0.0
    return sorted(places.values(), key=lambda p: -p["encaisse"])


# --------------------------------------------------------------------------- comptes
@router.get("/commercants")
def merchants(statut: str = "all", q: str = "", categorie: str = "", admin: dict = Depends(current_admin),
              conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    if statut not in ("all", "a_valider", "email_non_confirme", *STATUSES):
        raise HTTPException(422, tr(lang, "err_bad_action"))
    sql, args = "SELECT * FROM merchants WHERE 1 = 1", []
    if statut == "a_valider":
        sql += " AND approval_status = 'pending' AND email_verified = 1"
    elif statut == "email_non_confirme":
        sql += " AND approval_status = 'pending' AND email_verified = 0"
    elif statut != "all":
        sql += " AND approval_status = ?"
        args.append(statut)
    if categorie:
        sql += " AND category = ?"
        args.append(categorie)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        sql += " AND (LOWER(business_name) LIKE ? OR LOWER(owner_name) LIKE ? OR LOWER(email) LIKE ? OR LOWER(merchant_id) LIKE ? OR LOWER(city) LIKE ?)"
        args += [like] * 5
    found = [dict(r) for r in conn.execute(sql + " ORDER BY created_at DESC, merchant_id", args).fetchall()]
    scores = {r["merchant"]["merchant_id"]: r for r in portfolio(conn, as_of, lang)}
    out = []
    for m in found:
        p = scores.get(m["merchant_id"])
        out.append({**_summary(m, lang),
                    "score": p["score"] if p else None, "niveau": p["niveau"] if p else None, "signaux": p["signaux"] if p else [],
                    "encaisse_30j": round(p["mesures"]["enc30"], 2) if p else None,
                    "variation_7j": p["mesures"]["variation_7j"] if p else None,
                    "derniere_vente": p["mesures"]["derniere_vente"] if p else None})
    counts = {s: conn.execute("SELECT COUNT(*) FROM merchants WHERE approval_status = ?", (s,)).fetchone()[0] for s in STATUSES}
    counts["a_valider"] = conn.execute("SELECT COUNT(*) FROM merchants WHERE approval_status = 'pending' AND email_verified = 1").fetchone()[0]
    counts["email_non_confirme"] = counts["pending"] - counts["a_valider"]
    counts["all"] = sum(counts[s] for s in STATUSES)
    return {"total": len(out), "comptes": counts, "items": out}


@router.get("/commercants/{merchant_id}")
def merchant_detail(merchant_id: str, admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db),
                    as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    m = _merchant(conn, merchant_id, lang)
    day = as_of.normalize()
    df = load_tx(conn, merchant_id, day - pd.Timedelta(days=62), as_of)
    k30 = kpis(in_period(df, day - pd.Timedelta(days=29), as_of))
    kp = kpis(in_period(df, day - pd.Timedelta(days=59), day - pd.Timedelta(days=29) - pd.Timedelta(seconds=1)))
    has_tx = conn.execute("SELECT 1 FROM transactions WHERE merchant_id = ? LIMIT 1", (merchant_id,)).fetchone() is not None
    alerts = evaluate(conn, m, as_of, lang) if has_tx else {"alertes": [], "recommandations": []}
    last = conn.execute("""SELECT transaction_id, transaction_date, amount, payment_channel, transaction_status FROM transactions
                           WHERE merchant_id = ? ORDER BY transaction_date DESC LIMIT 8""", (merchant_id,)).fetchall()
    history = conn.execute("""SELECT a.action, a.detail, a.created_at, ad.full_name FROM admin_audit a
                              JOIN admins ad ON ad.admin_id = a.admin_id WHERE a.merchant_id = ? ORDER BY a.id DESC LIMIT 20""",
                           (merchant_id,)).fetchall()
    return {
        "commercant": {**public_merchant(m), "categorie_libelle": label(CATEGORY, lang, m["category"]), "a_document": bool(m["commerce_document"])},
        "sante": merchant_health(conn, m, as_of, lang) if has_tx else None,
        "indicateurs_30j": k30, "variations_30j": variations(k30, kp),
        "alertes": [a for a in alerts["alertes"] if a["en_cours"]],
        "dernieres_transactions": [{**dict(r), "canal_libelle": label(CHANNEL, lang, r["payment_channel"]),
                                    "statut_libelle": label(STATUS, lang, r["transaction_status"])} for r in last],
        "historique": [dict(r) for r in history],
        "caisses": caisses_with_stats(conn, merchant_id, day - pd.Timedelta(days=29), as_of, lang),
    }


@router.get("/commercants/{merchant_id}/document")
def document(merchant_id: str, admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db),
             lang: str = Depends(lang_dep)):
    """Registre de commerce déposé à l'inscription. Chaque consultation est journalisée."""
    m = _merchant(conn, merchant_id, lang)
    name = m["commerce_document"] or ""
    path = (config.UPLOAD_DIR / name).resolve()
    if not re.fullmatch(r"[a-f0-9]{32}\.(pdf|jpg|png|webp)", name) or not path.is_file() or config.UPLOAD_DIR.resolve() not in path.parents:
        raise HTTPException(404, tr(lang, "err_no_document"))
    _audit(conn, admin, "document_consulte", merchant_id, m["commerce_document_name"] or name)
    conn.commit()
    return FileResponse(path, media_type=MEDIA[path.suffix], filename=m["commerce_document_name"] or name,
                        content_disposition_type="inline", headers={"Cache-Control": "no-store"})


@router.post("/commercants/{merchant_id}/decision")
def decide(merchant_id: str, body: DecisionIn, admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db),
           lang: str = Depends(lang_dep)):
    """Valide ou refuse une demande d'ouverture de compte (motif obligatoire pour un refus)."""
    m = _merchant(conn, merchant_id, lang)
    if body.action not in ("approve", "reject"):
        raise HTTPException(422, tr(lang, "err_bad_action"))
    if m["approval_status"] != "pending":
        raise HTTPException(409, tr(lang, "err_already_decided"))
    if not m["email_verified"]:
        raise HTTPException(409, tr(lang, "err_not_verified_yet"))
    motif = body.motif.strip()
    if body.action == "reject" and len(motif) < 3:
        raise HTTPException(422, tr(lang, "err_reason_required"))
    status = "approved" if body.action == "approve" else "rejected"
    conn.execute("UPDATE merchants SET approval_status = ?, rejection_reason = ?, reviewed_at = ?, reviewed_by = ? WHERE merchant_id = ?",
                 (status, motif if status == "rejected" else "", datetime.now().strftime(DATE_FMT), admin["admin_id"], merchant_id))
    _audit(conn, admin, "demande_validee" if status == "approved" else "demande_refusee", merchant_id, motif)
    conn.commit()
    envoi = mailer.send_notice(m["email"], status, lang, motif=motif or tr(lang, "no_reason"))
    return {"merchant_id": merchant_id, "approval_status": status, "envoi_email": envoi}


@router.post("/commercants/{merchant_id}/statut")
def change_status(merchant_id: str, body: StatusIn, admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db),
                  lang: str = Depends(lang_dep)):
    """Suspend un compte actif (motif obligatoire) ou réactive un compte suspendu."""
    m = _merchant(conn, merchant_id, lang)
    motif = body.motif.strip()
    if body.statut == "suspended" and m["approval_status"] == "approved":
        if len(motif) < 3:
            raise HTTPException(422, tr(lang, "err_reason_required"))
        action, notice = "compte_suspendu", "suspended"
    elif body.statut == "approved" and m["approval_status"] == "suspended":
        action, notice, motif = "compte_reactive", "reactivated", motif
    else:
        raise HTTPException(409, tr(lang, "err_bad_action"))
    conn.execute("UPDATE merchants SET approval_status = ?, rejection_reason = ?, reviewed_at = ?, reviewed_by = ? WHERE merchant_id = ?",
                 (body.statut, motif if body.statut == "suspended" else "", datetime.now().strftime(DATE_FMT), admin["admin_id"], merchant_id))
    _audit(conn, admin, action, merchant_id, motif)
    conn.commit()
    # une activité supplémentaire n'a pas d'adresse propre : le titulaire du compte est prévenu
    envoi = mailer.send_notice(m["email"] or notifications.recipient(m, conn), notice, lang, motif=motif or tr(lang, "no_reason"))
    return {"merchant_id": merchant_id, "approval_status": body.statut, "envoi_email": envoi}


@router.post("/commercants", status_code=201)
def create_merchant(body: AdminMerchantIn, admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db),
                    lang: str = Depends(lang_dep)):
    """Ouverture d'un compte sur place : pièces vérifiées en agence, compte actif immédiatement."""
    email = body.email.strip().lower()
    phone = re.sub(r"[\s.\-()]", "", body.phone)
    checks = [
        (len(body.owner_name.strip()) >= 3, "err_name"), (len(body.business_name.strip()) >= 2, "err_business"),
        (bool(EMAIL_RE.match(email)), "err_email"), (bool(PHONE_RE.match(phone)), "err_phone"),
        (body.category in CATEGORIES, "err_category"),
        (len(body.mot_de_passe) >= 8 and any(c.isdigit() for c in body.mot_de_passe), "err_pw_weak"),
        (body.consentement, "err_consent"),
    ]
    for ok, key in checks:
        if not ok:
            raise HTTPException(422, tr(lang, key))
    if conn.execute("SELECT 1 FROM merchants WHERE LOWER(email) = ?", (email,)).fetchone():
        raise HTTPException(409, tr(lang, "err_exists"))
    merchant_id = _new_id(conn)
    now = datetime.now().strftime(DATE_FMT)
    conn.execute(
        """INSERT INTO merchants (merchant_id, business_name, category, city, address, phone, email, password_hash, monthly_goal,
                                  created_at, owner_name, auth_provider, consent_at, consent_version, email_verified,
                                  approval_status, reviewed_at, reviewed_by)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,'email',?,?,1,'approved',?,?)""",
        (merchant_id, body.business_name.strip(), body.category, body.city.strip(), body.address.strip(), phone, email,
         hash_password(body.mot_de_passe), float(body.monthly_goal), now, body.owner_name.strip(), now, config.CONSENT_VERSION,
         now, admin["admin_id"]))
    cz.ensure_default(conn, merchant_id)
    _audit(conn, admin, "compte_cree", merchant_id, body.business_name.strip())
    conn.commit()
    mailer.send_notice(email, "approved", lang)
    return {"merchant_id": merchant_id, "email": email, "approval_status": "approved"}


@router.get("/journal")
def journal(limit: int = 100, admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute(
        """SELECT a.id, a.action, a.detail, a.created_at, a.merchant_id, m.business_name, ad.full_name AS admin_name
           FROM admin_audit a JOIN admins ad ON ad.admin_id = a.admin_id LEFT JOIN merchants m ON m.merchant_id = a.merchant_id
           ORDER BY a.id DESC LIMIT ?""", (max(1, min(limit, 500)),)).fetchall()
    return {"items": [dict(r) for r in rows]}
