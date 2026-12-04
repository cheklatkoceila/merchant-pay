"""Module complémentaire « Merchant Pay Crédit » : score de crédit, abonnement mensuel, demandes de financement.

Commerçant : son score (avec l'abonnement ou l'essai gratuit), les explications, une simulation, l'historique et le
financement indicatif ; il peut envoyer une demande de financement à sa banque. Administrateur (banque, SATIM) : le
portefeuille noté, les demandes à décider, les abonnements et la fiche du modèle."""
import json
import sqlite3
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from .. import activities, config, mailer, notifications, subscriptions as subs
from ..credit import service as credit
from ..db import DATE_FMT, get_db
from ..deps import account_of, as_of_dep, current_admin, current_merchant
from ..i18n import CATEGORY, CHANNEL, label, lang_dep, tr
from ..schemas import CreditDecisionIn, CreditRequestIn, CreditSimulationIn

router = APIRouter(tags=["Merchant Pay Crédit"])
ADVANTAGES = ["score", "explications", "simulation", "historique", "dossier", "financement"]


def _requests(conn: sqlite3.Connection, merchant_id: str) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT id, amount_da, duration_months, purpose, score, model_decision, status, admin_note, created_at, decided_at "
        "FROM credit_requests WHERE merchant_id = ? ORDER BY created_at DESC, id DESC", (merchant_id,))]


def _sub_id(m: dict) -> str:
    """L'abonnement Crédit est celui du compte titulaire : il couvre toutes ses activités."""
    return account_of(m)["merchant_id"]


def _need_access(conn: sqlite3.Connection, m: dict, lang: str) -> None:
    if not subs.has_access(conn, _sub_id(m)):
        raise HTTPException(402, {"code": "abonnement_requis", "message": tr(lang, "err_credit_subscription")})


def _calc_row(r) -> dict:
    return {"id": r["id"], "date": r["created_at"], "score": r["score"], "probabilite": r["probabilite"],
            "credit_accorde": r["credit_accorde"], "statut": r["statut"], "avis": r["avis"], "fiabilite": r["fiabilite"],
            "transactions": r["transactions"]}


def _calcs(conn: sqlite3.Connection, merchant_id: str, limit: int = 8) -> list[dict]:
    return [_calc_row(r) for r in conn.execute("SELECT * FROM credit_calculs WHERE merchant_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
                                               (merchant_id, limit))]


def _last(conn: sqlite3.Connection, merchant_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM credit_calculs WHERE merchant_id = ? ORDER BY created_at DESC, id DESC LIMIT 1", (merchant_id,)).fetchone()
    if not r:
        return None
    d = json.loads(r["details"])
    return {"calcul": _calc_row(r), "credit": d.get("credit"), "collecte": d.get("collecte")}


def _labels(collecte: dict | None, m: dict, lang: str) -> dict | None:
    """Libellés dans la langue de l'interface (le calcul enregistré garde les codes des canaux et des catégories)."""
    if not collecte:
        return collecte
    out = {**collecte, "categorie": label(CATEGORY, lang, m["category"])}
    out["canaux"] = [{**c, "libelle": label(CHANNEL, lang, c["canal"])} for c in collecte.get("canaux", [])]
    return out


def _dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))


@router.get("/credit")
def my_credit(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
              as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    """Offre et abonnement ; avec l'accès, le résultat du dernier calcul (rien n'est calculé sans que le commerçant le demande)."""
    state = subs.state(conn, _sub_id(m))
    out = {"abonnement": state, "offre": {"prix": state["prix"], "essai_jours": state["essai_jours"], "avantages": ADVANTAGES},
           "modele": {k: v for k, v in credit.model_card().items() if k in ("version", "modele", "modele_nom", "test", "jeu", "entraine_le")}}
    if state["acces"]:
        last = _last(conn, m["merchant_id"])
        out["dernier_calcul"] = last["calcul"] if last else None
        out["credit"] = last["credit"] if last else None
        out["collecte"] = _labels(last["collecte"], m, lang) if last else None
        out["calculs"] = _calcs(conn, m["merchant_id"])
        out["demandes"] = _requests(conn, m["merchant_id"])
        out["commerce"] = {"nom": m["business_name"], "categorie": label(CATEGORY, lang, m["category"]), "ville": m["city"]}
        # nouvelles transactions depuis le dernier calcul : l'interface propose de recalculer
        if last:
            n = conn.execute("SELECT COUNT(*) FROM transactions WHERE merchant_id = ? AND transaction_date > ?",
                             (m["merchant_id"], last["collecte"]["fin"] + " 23:59:59" if last.get("collecte") else last["calcul"]["date"])).fetchone()[0]
            out["nouvelles_transactions"] = int(n)
    return out


@router.post("/credit/calcul")
def calculate(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
              as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    """« Calculer ma probabilité d'obtenir un crédit » : lit en arrière-plan les transactions des 5 derniers mois, calcule
    les 20 indicateurs utilisés à l'entraînement, applique le modèle et enregistre le résultat (historique des calculs)."""
    _need_access(conn, m, lang)
    c = credit.score_merchant(conn, m, as_of)
    collecte = credit.collection(conn, m, c)
    now = datetime.now().strftime(DATE_FMT)
    cur = conn.execute(
        "INSERT INTO credit_calculs (merchant_id, created_at, score, probabilite, credit_accorde, statut, avis, fiabilite, transactions, details) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (m["merchant_id"], now, c.get("score"), c.get("probabilite"), c.get("credit_accorde"), c.get("statut") or "normal", c.get("avis"),
         c.get("fiabilite"), collecte["transactions"], _dumps({"credit": c, "collecte": collecte})))
    conn.commit()
    row = conn.execute("SELECT * FROM credit_calculs WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {"calcul": _calc_row(row), "credit": c, "collecte": _labels(collecte, m, lang), "calculs": _calcs(conn, m["merchant_id"])}


@router.get("/credit/segmentation")
def kmeans_view(m: dict = Depends(current_merchant)):
    """Les 300 commerces de référence selon les 3 critères K-Means de l'étiquette « crédit accordé » (pédagogie)."""
    return credit.public_segmentation()


@router.post("/credit/simulation")
def simulate(body: CreditSimulationIn, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
             as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    _need_access(conn, m, lang)
    return credit.simulate(conn, m, as_of, body.taux_rejet, body.jours_actifs_mois, body.hausse_ca_pct)


@router.post("/abonnement/essai")
def start_trial(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    err = subs.start_trial(conn, _sub_id(m))
    if err:
        raise HTTPException(409, {"code": err, "message": tr(lang, "err_trial_used")})
    return subs.state(conn, _sub_id(m))


@router.post("/abonnement/souscrire")
def subscribe(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db)):
    subs.subscribe(conn, _sub_id(m))
    return subs.state(conn, _sub_id(m))


@router.post("/abonnement/resilier")
def cancel(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db)):
    subs.cancel(conn, _sub_id(m))
    return subs.state(conn, _sub_id(m))


@router.get("/offre")
def public_offer():
    """Prix public de l'option (page d'accueil) : réglable par MP_CREDIT_PRIX_DA et MP_CREDIT_ESSAI_JOURS."""
    return {"plan": subs.PLAN, "prix": config.CREDIT_PRICE_DA, "essai_jours": config.CREDIT_TRIAL_DAYS}


@router.get("/abonnement")
def my_subscription(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db)):
    return subs.state(conn, _sub_id(m))


@router.post("/credit/demandes", status_code=201)
def request_financing(body: CreditRequestIn, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
                      as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    _need_access(conn, m, lang)
    if conn.execute("SELECT 1 FROM credit_requests WHERE merchant_id = ? AND status = 'en_attente'", (m["merchant_id"],)).fetchone():
        raise HTTPException(409, {"code": "demande_en_cours", "message": tr(lang, "err_credit_pending")})
    sc = credit.score_merchant(conn, m, as_of, details=False)
    if sc.get("score") is None:
        raise HTTPException(409, {"code": "historique_insuffisant", "message": tr(lang, "err_credit_history")})
    conn.execute(
        "INSERT INTO credit_requests (merchant_id, amount_da, duration_months, purpose, score, model_decision, reliability, created_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (m["merchant_id"], body.montant, body.duree_mois, body.objet.strip(), sc["score"], sc["credit_accorde"], sc["fiabilite"],
         datetime.now().strftime(DATE_FMT)))
    conn.commit()
    return {"demandes": _requests(conn, m["merchant_id"])}


@router.post("/credit/demandes/{request_id}/annuler")
def cancel_request(request_id: int, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
                   lang: str = Depends(lang_dep)):
    cur = conn.execute("UPDATE credit_requests SET status = 'annulee', decided_at = ? WHERE id = ? AND merchant_id = ? AND status = 'en_attente'",
                       (datetime.now().strftime(DATE_FMT), request_id, m["merchant_id"]))
    if not cur.rowcount:
        raise HTTPException(404, tr(lang, "err_not_found"))
    conn.commit()
    return {"demandes": _requests(conn, m["merchant_id"])}


# ----------------------------------------------------------------------------- administration

@router.get("/admin/credit")
def portfolio(admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db),
              as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    rows = credit.portfolio(conn, as_of)
    status = dict(conn.execute("SELECT merchant_id, status FROM subscriptions").fetchall())
    # une activité supplémentaire profite de l'abonnement de son titulaire
    owner = dict(conn.execute("SELECT merchant_id, COALESCE(owner_id, merchant_id) FROM merchants").fetchall())
    for r in rows:
        r["categorie_libelle"] = label(CATEGORY, lang, r["category"])
        r["abonnement"] = status.get(owner.get(r["merchant_id"], r["merchant_id"]))
        r["titulaire"] = owner.get(r["merchant_id"]) if owner.get(r["merchant_id"]) != r["merchant_id"] else None
    scored = [r for r in rows if r["score"] is not None]
    bins = [0, 20, 40, 60, 80, 101]
    dist = [{"de": a, "a": min(b, 100), "commercants": sum(1 for r in scored if a <= r["score"] < b)} for a, b in zip(bins, bins[1:])]
    by_cat: dict = {}
    for r in scored:
        by_cat.setdefault(r["categorie_libelle"], []).append(r["score"])
    requests = [dict(x) for x in conn.execute(
        """SELECT c.*, m.business_name, m.category, m.city FROM credit_requests c JOIN merchants m USING (merchant_id)
           ORDER BY CASE c.status WHEN 'en_attente' THEN 0 ELSE 1 END, c.created_at DESC LIMIT 100""")]
    return {
        "portefeuille": rows,
        "synthese": {
            "commercants": len(rows), "notes": len(scored),
            "favorables": sum(1 for r in scored if r.get("avis") == "favorable"),
            "defavorables": sum(1 for r in scored if r.get("avis") == "defavorable"),
            "a_verifier": sum(1 for r in scored if r.get("avis") == "verification"),
            "provisoires": sum(1 for r in rows if r["statut"] == "provisoire"),
            "sans_score": sum(1 for r in rows if r["score"] is None),
            "score_moyen": round(sum(r["score"] for r in scored) / len(scored), 1) if scored else None,
            "distribution": dist,
            "par_categorie": sorted(({"categorie": k, "score_moyen": round(sum(v) / len(v), 1), "commercants": len(v)}
                                     for k, v in by_cat.items()), key=lambda d: -d["score_moyen"]),
        },
        "demandes": requests,
        "abonnements": subs.summary(conn),
        "activites": activities.summary(conn),
        "modele": credit.model_card(),
        "date_reference": as_of.isoformat(),
    }


@router.get("/admin/credit/compteurs")
def counters(admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db)):
    """Demandes de financement en attente (pastille du menu de l'espace administrateur)."""
    return {"demandes_en_attente": conn.execute("SELECT COUNT(*) FROM credit_requests WHERE status = 'en_attente'").fetchone()[0]}


@router.get("/admin/credit/{merchant_id}")
def merchant_credit(merchant_id: str, admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db),
                    as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    row = conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (merchant_id,)).fetchone()
    if not row:
        raise HTTPException(404, tr(lang, "err_not_found"))
    m = dict(row)
    return {"commerce": {"merchant_id": merchant_id, "nom": m["business_name"], "categorie": label(CATEGORY, lang, m["category"]),
                         "ville": m["city"]},
            "credit": credit.score_merchant(conn, m, as_of), "demandes": _requests(conn, merchant_id),
            "abonnement": subs.state(conn, m.get("owner_id") or merchant_id)}


@router.post("/admin/credit/demandes/{request_id}/decision")
def decide(request_id: int, body: CreditDecisionIn, admin: dict = Depends(current_admin), conn: sqlite3.Connection = Depends(get_db),
           lang: str = Depends(lang_dep)):
    req = conn.execute("SELECT c.*, m.business_name FROM credit_requests c JOIN merchants m USING (merchant_id) "
                       "WHERE c.id = ?", (request_id,)).fetchone()
    if not req:
        raise HTTPException(404, tr(lang, "err_not_found"))
    if req["status"] != "en_attente":
        raise HTTPException(409, {"code": "deja_decidee", "message": tr(lang, "err_credit_decided")})
    if body.decision == "refusee" and not body.note.strip():
        raise HTTPException(422, tr(lang, "err_reason_required"))
    now = datetime.now().strftime(DATE_FMT)
    conn.execute("UPDATE credit_requests SET status = ?, admin_note = ?, decided_at = ?, decided_by = ? WHERE id = ?",
                 (body.decision, body.note.strip(), now, admin["admin_id"], request_id))
    conn.execute("INSERT INTO admin_audit (admin_id, action, merchant_id, detail, created_at) VALUES (?,?,?,?,?)",
                 (admin["admin_id"], f"credit_{body.decision}", req["merchant_id"],
                  f"{req['amount_da']} DA / {req['duration_months']} mois" + (f" : {body.note.strip()}" if body.note.strip() else ""), now))
    conn.commit()
    # réponse envoyée au titulaire du compte (adresse des alertes, sinon adresse du compte), dans sa langue
    business = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (req["merchant_id"],)).fetchone())
    acc = notifications.account(conn, business)
    mlang = acc.get("langue") or "fr"
    to = notifications.recipient(business, conn)
    envoi = mailer.send_notice(to, f"credit_{body.decision}", mlang, montant=mailer.da_text(req["amount_da"], mlang),
                               duree=req["duration_months"], motif=body.note.strip() or "—")
    return {"statut": body.decision, "envoi": envoi}
