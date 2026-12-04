"""Activités multiples : ajouter un autre commerce au compte, le gérer à part, et la vue globale de toutes les activités.

Le compte titulaire choisit l'activité affichée avec l'en-tête X-Activite (voir deps.current_merchant) : chaque page de
l'espace commerçant (tableau de bord, transactions, alertes, crédit…) montre alors cette activité seule. La vue globale
additionne toutes les activités ouvertes du compte sur la période choisie."""
import sqlite3

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from .. import activities, config
from ..alerts import evaluate
from ..analytics import CATEGORIES, in_period, kpis, load_tx, period_bounds, period_info, previous_period, series
from ..db import get_db
from ..deps import as_of_dep, current_account
from ..i18n import CATEGORY, label, lang_dep, tr
from ..schemas import ActivityIn
from ..simulation import seed_history

router = APIRouter(prefix="/activites", tags=["Activités"])
DEMO_DAYS = 150  # historique de démonstration : 5 mois, assez pour un score de crédit complet


def _listing(conn: sqlite3.Connection, acc: dict, lang: str) -> list[dict]:
    out = activities.listing(conn, acc)
    for a in out:
        a["categorie_libelle"] = label(CATEGORY, lang, a["category"])
        a["transactions"] = conn.execute("SELECT COUNT(*) FROM transactions WHERE merchant_id = ?", (a["merchant_id"],)).fetchone()[0]
    return out


@router.get("")
def my_activities(acc: dict = Depends(current_account), conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    return {"offre": activities.offer(), "activites": _listing(conn, acc, lang), "ouvertes": activities.count_open(conn, acc["merchant_id"]),
            "paiements": activities.payments(conn, acc["merchant_id"])}


@router.post("", status_code=201)
def add_activity(body: ActivityIn, acc: dict = Depends(current_account), conn: sqlite3.Connection = Depends(get_db),
                 as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    if body.categorie not in CATEGORIES:
        raise HTTPException(422, tr(lang, "err_category"))
    if activities.count_open(conn, acc["merchant_id"]) >= config.ACTIVITY_MAX:
        raise HTTPException(409, {"code": "activites_max", "message": tr(lang, "err_activity_max", n=config.ACTIVITY_MAX)})
    if config.ACTIVITY_PRICE_DA > 0 and not body.accepte_prix:
        raise HTTPException(422, {"code": "prix_non_accepte", "message": tr(lang, "err_activity_price")})
    name = body.nom.strip()
    if conn.execute("SELECT 1 FROM merchants WHERE (merchant_id = ? OR owner_id = ?) AND LOWER(business_name) = LOWER(?)",
                    (acc["merchant_id"], acc["merchant_id"], name)).fetchone():
        raise HTTPException(409, {"code": "nom_deja_utilise", "message": tr(lang, "err_activity_name")})
    row = activities.create(conn, acc, name, body.categorie, body.ville.strip(), body.adresse.strip(), body.telephone.strip(),
                            float(body.objectif_mensuel or 0))
    added = seed_history(conn, row, as_of, DEMO_DAYS) if body.historique_demo else 0
    return {"activite": {"merchant_id": row["merchant_id"], "business_name": row["business_name"]}, "transactions": added,
            "activites": _listing(conn, acc, lang), "message": tr(lang, "msg_activity_added", nom=row["business_name"])}


def _own(conn: sqlite3.Connection, acc: dict, activity_id: str, lang: str) -> dict:
    row = conn.execute("SELECT * FROM merchants WHERE merchant_id = ? AND owner_id = ?", (activity_id, acc["merchant_id"])).fetchone()
    if not row:
        raise HTTPException(404, tr(lang, "err_not_found"))
    return dict(row)


@router.post("/{activity_id}/resilier")
def cancel_activity(activity_id: str, acc: dict = Depends(current_account), conn: sqlite3.Connection = Depends(get_db),
                    lang: str = Depends(lang_dep)):
    _own(conn, acc, activity_id, lang)
    activities.cancel(conn, activity_id)
    return {"activites": _listing(conn, acc, lang)}


@router.post("/{activity_id}/reprendre")
def resume_activity(activity_id: str, acc: dict = Depends(current_account), conn: sqlite3.Connection = Depends(get_db),
                    lang: str = Depends(lang_dep)):
    _own(conn, acc, activity_id, lang)
    if activities.count_open(conn, acc["merchant_id"]) >= config.ACTIVITY_MAX and not activities.usable(conn, activity_id):
        raise HTTPException(409, {"code": "activites_max", "message": tr(lang, "err_activity_max", n=config.ACTIVITY_MAX)})
    activities.resume(conn, acc["merchant_id"], activity_id)
    return {"activites": _listing(conn, acc, lang)}


def _last_credit(conn: sqlite3.Connection, merchant_id: str) -> dict | None:
    r = conn.execute("SELECT created_at, score, probabilite, avis, statut FROM credit_calculs WHERE merchant_id = ? "
                     "ORDER BY created_at DESC, id DESC LIMIT 1", (merchant_id,)).fetchone()
    return dict(r) if r else None


@router.get("/synthese")
def overview(date_debut: str | None = None, date_fin: str | None = None, acc: dict = Depends(current_account),
             conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    """Vue globale : chaque activité ouverte et le total du compte sur la période (30 derniers jours par défaut),
    comparés à la période précédente, et l'encaissé des 6 derniers mois par activité."""
    start, end = period_bounds(as_of, date_debut, date_fin)
    p_start, p_end = previous_period(start, end)
    m_start = (as_of.normalize().replace(day=1) - pd.DateOffset(months=5)).normalize()
    load_from = min(p_start, m_start)
    items, frames_cur, frames_prev, monthly = [], [], [], {}
    for a in activities.listing(conn, acc):
        if not a["accessible"]:
            continue
        b = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (a["merchant_id"],)).fetchone())
        df = load_tx(conn, b["merchant_id"], load_from, max(end, as_of))
        cur, prev = in_period(df, start, end), in_period(df, p_start, p_end)
        frames_cur.append(cur)
        frames_prev.append(prev)
        k, kp = kpis(cur), kpis(prev)
        al = [x for x in evaluate(conn, b, as_of, lang)["alertes"] if x["en_cours"]]
        last = df["transaction_date"].max() if len(df) else None
        items.append({
            "merchant_id": b["merchant_id"], "business_name": b["business_name"], "categorie_libelle": label(CATEGORY, lang, b["category"]),
            "city": b["city"], "principal": a["principal"], "indicateurs": k,
            "variation": round((k["montant_encaisse"] - kp["montant_encaisse"]) / kp["montant_encaisse"], 4) if kp["montant_encaisse"] else None,
            "precedent": kp["montant_encaisse"], "alertes": len(al), "alertes_critiques": sum(1 for x in al if x["niveau"] == "critique"),
            "derniere_vente": last.isoformat() if last is not None and not pd.isna(last) else None,
            "objectif": float(b["monthly_goal"] or 0), "credit": _last_credit(conn, b["merchant_id"]),
        })
        for s in series(in_period(df, m_start, as_of), m_start, as_of, granularity="mois", lang=lang):
            monthly.setdefault(s["periode"], {"periode": s["periode"], "label": s["label"], "partiel": s["partiel"], "valeurs": {}})
            monthly[s["periode"]]["valeurs"][b["merchant_id"]] = s["encaisse"]
    cur_all = pd.concat(frames_cur) if frames_cur else pd.DataFrame(columns=["transaction_status", "amount"])
    prev_all = pd.concat(frames_prev) if frames_prev else pd.DataFrame(columns=["transaction_status", "amount"])
    tk, tp = kpis(cur_all), kpis(prev_all)
    total_enc = tk["montant_encaisse"]
    for it in items:
        it["part"] = round(it["indicateurs"]["montant_encaisse"] / total_enc, 4) if total_enc else 0.0
    best = max(items, key=lambda x: x["indicateurs"]["montant_encaisse"], default=None)
    growing = [x for x in items if x["variation"] is not None]
    return {
        "date_reference": as_of.isoformat(), "periode": period_info(start, end), "periode_precedente": period_info(p_start, p_end),
        "activites": items,
        "total": {**tk, "variation": round((total_enc - tp["montant_encaisse"]) / tp["montant_encaisse"], 4) if tp["montant_encaisse"] else None,
                  "precedent": tp["montant_encaisse"], "alertes": sum(x["alertes"] for x in items),
                  "alertes_critiques": sum(x["alertes_critiques"] for x in items),
                  "objectif": sum(x["objectif"] for x in items)},
        "mensuel": [monthly[k] for k in sorted(monthly)],
        "meilleure": best["merchant_id"] if best and best["indicateurs"]["montant_encaisse"] > 0 else None,
        "plus_forte_hausse": max(growing, key=lambda x: x["variation"])["merchant_id"] if growing else None,
        "plus_forte_baisse": min(growing, key=lambda x: x["variation"])["merchant_id"] if growing and min(x["variation"] for x in growing) < 0 else None,
    }
