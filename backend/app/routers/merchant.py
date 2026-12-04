"""Module 1 – Espace commerçant : informations de l'établissement et réglages."""
import sqlite3

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from .. import config, mailer, notifications
from ..analytics import CATEGORIES
from ..db import get_db
from ..deps import account_of, as_of_dep, current_merchant, public_merchant
from ..i18n import CATEGORY, label, lang_dep, tr
from ..schemas import MerchantUpdate, PasswordChangeIn
from ..security import hash_password, verify_password

router = APIRouter(prefix="/commercant", tags=["Commerçant"])


# Réglages du compte (titulaire) ; les autres champs décrivent le commerce affiché (principal ou activité)
ACCOUNT_FIELDS = ("owner_name", "email", "notif_email", "alert_email", "langue", "auth_provider", "email_verified",
                  "consent_at", "consent_version", "last_login_at", "notif_last_at", "notif_last_to", "notif_last_result",
                  "notif_last_count")


def _sender() -> str:
    return (config.SMTP_FROM or config.SMTP_USER or "").strip().lower()


def alert_email_info(acc: dict, conn: sqlite3.Connection) -> dict:
    """Où partent les alertes, si l'adresse peut les recevoir, et le résultat du dernier envoi."""
    to = notifications.recipient(acc, conn)
    sender = _sender()
    return {"adresse": to, "livrable": mailer.deliverable(to), "serveur": mailer.smtp_configured(),
            "frequence_minutes": config.NOTIF_MINUTES, "dernier": notifications.last_status(acc),
            # Gmail range un message envoyé à soi-même dans « Messages envoyés » (et parfois seulement là)
            "meme_expediteur": bool(sender and to and to.lower() == sender)}


def merchant_view(conn: sqlite3.Connection, m: dict, lang: str, as_of: pd.Timestamp | None = None) -> dict:
    acc = account_of(m)
    stats = conn.execute(
        """SELECT COUNT(*) AS n, MIN(transaction_date) AS premiere, MAX(transaction_date) AS derniere,
                  SUM(CASE WHEN source = 'officiel' THEN 1 ELSE 0 END) AS n_officiel
           FROM transactions WHERE merchant_id = ?""", (m["merchant_id"],)).fetchone()
    out = {**public_merchant(m), **{k: acc.get(k) for k in ACCOUNT_FIELDS},
           "categorie_libelle": label(CATEGORY, lang, m["category"]), "statistiques": dict(stats),
           "alertes_email": alert_email_info(acc, conn),
           "compte": {"merchant_id": acc["merchant_id"], "business_name": acc["business_name"]},
           "activite": m["merchant_id"] != acc["merchant_id"]}
    if as_of is not None:
        out["date_reference"] = as_of.isoformat()
    return out


@router.get("/moi")
def me(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
       as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    return merchant_view(conn, m, lang, as_of)


def _apply(conn: sqlite3.Connection, merchant_id: str, changes: dict) -> None:
    if changes:
        sets = ", ".join(f"{k} = ?" for k in changes)  # noms de colonnes issus du modèle, jamais de l'utilisateur
        conn.execute(f"UPDATE merchants SET {sets} WHERE merchant_id = ?", (*changes.values(), merchant_id))


@router.put("/moi")
def update_me(body: MerchantUpdate, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
              as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    acc = account_of(m)
    changes = body.model_dump(exclude_none=True)
    if "category" in changes and changes["category"] not in CATEGORIES:
        raise HTTPException(422, tr(lang, "err_category"))
    if "email" in changes:
        clash = conn.execute("SELECT 1 FROM merchants WHERE LOWER(email) = LOWER(?) AND merchant_id <> ?",
                             (changes["email"], acc["merchant_id"])).fetchone()
        if clash:
            raise HTTPException(409, tr(lang, "err_email_used"))
        changes["email"] = changes["email"].lower()
    if "notif_email" in changes:
        changes["notif_email"] = int(bool(changes["notif_email"]))
        changes["langue"] = lang  # langue des e-mails d'alerte : celle de l'interface au moment du réglage
    if "alert_email" in changes:
        changes["alert_email"] = changes["alert_email"].strip().lower()
        changes["langue"] = lang
    new_address = "alert_email" in changes and changes["alert_email"] != (acc.get("alert_email") or "")
    if new_address:
        # nouvelle adresse : elle reçoit les alertes en cours, même celles déjà envoyées à l'ancienne
        ids = [b["merchant_id"] for b in notifications.businesses(conn, acc)]
        conn.execute(f"DELETE FROM alert_notifications WHERE merchant_id IN ({','.join('?' * len(ids))})", ids)
    # Adresse, alertes et nom du titulaire : réglages du compte ; le reste décrit le commerce affiché
    _apply(conn, acc["merchant_id"], {k: v for k, v in changes.items() if k in ACCOUNT_FIELDS})
    _apply(conn, m["merchant_id"], {k: v for k, v in changes.items() if k not in ACCOUNT_FIELDS})
    conn.commit()
    acc = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (acc["merchant_id"],)).fetchone())
    row = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (m["merchant_id"],)).fetchone())
    out = merchant_view(conn, {**row, "_compte": acc}, lang, as_of)
    # Alertes activées (ou nouvelle adresse) : les alertes en cours partent tout de suite, et l'écran dit ce qui s'est passé
    turned_on = changes.get("notif_email") == 1 and not account_of(m).get("notif_email")
    if acc.get("notif_email") and (turned_on or new_address):
        r = notifications.send_now(conn, acc)
        acc = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (acc["merchant_id"],)).fetchone())
        out["alertes_email"] = alert_email_info(acc, conn)
        out["envoi_alertes"] = {**r, "message": _send_message(lang, r)}
    return out


def _send_message(lang: str, r: dict) -> str:
    """Phrase affichée après un envoi d'alertes (activation, nouvelle adresse, envoi de test)."""
    res, to, n = r["resultat"], r["adresse"], r["nombre"]
    if res == "email":
        return tr(lang, "msg_alerts_sent", n=n, email=to)
    if res == "demo":
        return tr(lang, "msg_notif_demo", email=to)
    if res == "console":
        return tr(lang, "msg_notif_console")
    if res == "echec":
        return tr(lang, "err_notif_failed")
    return tr(lang, "msg_alerts_none", email=to)


@router.post("/mot-de-passe")
def change_password(body: PasswordChangeIn, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
                    lang: str = Depends(lang_dep)):
    """Changer de mot de passe depuis son espace. Un compte ouvert avec Google peut en définir un sans l'ancien.
    Le mot de passe est celui du compte titulaire, quelle que soit l'activité affichée."""
    m = account_of(m)
    google_only = m.get("auth_provider") == "google" and not body.actuel
    if not google_only and not verify_password(body.actuel, m["password_hash"]):
        raise HTTPException(400, tr(lang, "err_pw_current"))
    if len(body.nouveau) < 8 or not any(c.isdigit() for c in body.nouveau):
        raise HTTPException(422, tr(lang, "err_pw_weak"))
    if body.nouveau != body.confirmation:
        raise HTTPException(422, tr(lang, "err_pw_mismatch"))
    conn.execute("UPDATE merchants SET password_hash = ? WHERE merchant_id = ?", (hash_password(body.nouveau), m["merchant_id"]))
    conn.commit()
    mailer.send_notice(m["email"], "password_changed", lang)
    return {"ok": True, "message": tr(lang, "msg_password_changed")}


@router.post("/notifications/test")
def test_notification(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
                      lang: str = Depends(lang_dep)):
    """Envoie tout de suite les alertes en cours par e-mail (vérifier la réception sur son téléphone)."""
    r = notifications.send_test(conn, m, lang)
    if r["envoi"] == "echec":
        raise HTTPException(502, tr(lang, "err_notif_failed"))
    message = (tr(lang, "msg_notif_sent", email=r["email"]) if r["envoi"] == "email"
               else tr(lang, "msg_notif_demo", email=r["email"]) if r["envoi"] == "demo" else tr(lang, "msg_notif_console"))
    acc = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (account_of(m)["merchant_id"],)).fetchone())
    return {**r, "message": message, "alertes_email": alert_email_info(acc, conn)}


@router.get("/notifications")
def notifications_feed(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
                       lang: str = Depends(lang_dep)):
    """Alertes en cours, version légère interrogée régulièrement par l'interface (notifications dans l'application
    et notifications du système sur téléphone ou ordinateur)."""
    keep = ("id", "type", "niveau", "titre", "message", "detail", "date", "lien")
    items = [{k: a.get(k) for k in keep} for a in notifications.current_alerts(conn, m, lang)]
    acc = account_of(m)
    return {"items": items, "notif_email": bool(acc.get("notif_email")), "email": notifications.recipient(acc, conn)}
