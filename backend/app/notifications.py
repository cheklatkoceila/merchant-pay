"""Alertes envoyées par e-mail : le commerçant qui active l'option reçoit ses nouvelles alertes, donc une
notification sur son téléphone par son application de messagerie (Gmail, Outlook…).

Chaque alerte n'est envoyée qu'une fois (table alert_notifications). Vérification toutes les MP_NOTIF_MINUTES
minutes en arrière-plan, et tout de suite après l'ajout de transactions simulées (démonstration en direct)."""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime

from . import config, mailer
from .alerts import evaluate
from .db import DATE_FMT, connect
from .deps import get_as_of
from .i18n import tr

log = logging.getLogger("merchant_pay.notifications")
_RUN_LOCK = threading.Lock()


def account(conn, merchant: dict) -> dict:
    """Compte qui reçoit les alertes : le commerçant lui-même, ou le titulaire d'une activité supplémentaire."""
    owner = merchant.get("owner_id")
    if owner and owner != merchant.get("merchant_id") and conn is not None:
        row = conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (owner,)).fetchone()
        if row:
            return dict(row)
    return merchant


def recipient(merchant: dict, conn=None) -> str:
    """Adresse de réception des alertes : celle choisie dans « Mon commerce », sinon l'adresse du compte."""
    a = account(conn, merchant)
    return (a.get("alert_email") or "").strip() or a.get("email") or ""


def _record(conn, merchant_id: str, to: str, result: str, count: int) -> None:
    """Garde la trace du dernier envoi (affichée dans « Mon commerce » : quand, à qui, avec quel résultat)."""
    conn.execute("UPDATE merchants SET notif_last_at = ?, notif_last_to = ?, notif_last_result = ?, notif_last_count = ? "
                 "WHERE merchant_id = ?", (datetime.now().strftime(DATE_FMT), to, result, count, merchant_id))
    conn.commit()


def last_status(merchant: dict) -> dict | None:
    if not merchant.get("notif_last_at"):
        return None
    return {"date": merchant["notif_last_at"], "adresse": merchant.get("notif_last_to") or "",
            "resultat": merchant.get("notif_last_result") or "", "nombre": merchant.get("notif_last_count") or 0}


def current_alerts(conn, merchant: dict, lang: str) -> list[dict]:
    return [a for a in evaluate(conn, merchant, get_as_of(conn), lang)["alertes"] if a["en_cours"]]


def _greeting(acc: dict, merchant: dict) -> str:
    return acc.get("owner_name") or merchant.get("owner_name") or merchant["business_name"]


def check_merchant(conn, merchant: dict, detail: bool = False):
    """Envoie les alertes en cours pas encore envoyées (une seule fois chacune). Renvoie le nombre d'alertes envoyées,
    ou, avec detail=True, le résultat complet {resultat, nombre, adresse}."""
    acc = account(conn, merchant)
    to = recipient(merchant, conn)
    nothing = {"resultat": "rien", "nombre": 0, "adresse": to}
    if not acc.get("notif_email") or merchant.get("approval_status") != "approved" or not to:
        return nothing if detail else 0
    lang = acc.get("langue") or "fr"
    sent = {r[0] for r in conn.execute("SELECT alert_id FROM alert_notifications WHERE merchant_id = ?", (merchant["merchant_id"],))}
    fresh = [a for a in current_alerts(conn, merchant, lang) if a["id"] not in sent]
    if not fresh:
        return nothing if detail else 0
    result = mailer.send_alerts(to, lang, _greeting(acc, merchant), fresh, business=merchant["business_name"])
    _record(conn, acc["merchant_id"], to, result, len(fresh))
    if result == "echec":
        return {"resultat": "echec", "nombre": 0, "adresse": to} if detail else 0
    now = datetime.now().strftime(DATE_FMT)
    conn.executemany("INSERT OR IGNORE INTO alert_notifications (merchant_id, alert_id, sent_at) VALUES (?,?,?)",
                     [(merchant["merchant_id"], a["id"], now) for a in fresh])
    conn.commit()
    return {"resultat": result, "nombre": len(fresh), "adresse": to} if detail else len(fresh)


def businesses(conn, acc: dict) -> list[dict]:
    """Le commerce principal et ses activités supplémentaires (même titulaire)."""
    rows = conn.execute("SELECT * FROM merchants WHERE (merchant_id = ? OR owner_id = ?) AND approval_status = 'approved' "
                        "ORDER BY created_at", (acc["merchant_id"], acc["merchant_id"])).fetchall()
    return [dict(r) for r in rows] or [acc]


def send_now(conn, acc: dict) -> dict:
    """Tout de suite (activation de l'option, nouvelle adresse) : les alertes en cours de chaque activité du compte."""
    out = {"resultat": "rien", "nombre": 0, "adresse": recipient(acc, conn)}
    rank = {"echec": 4, "email": 3, "demo": 2, "console": 1, "rien": 0}
    for b in businesses(conn, acc):
        r = check_merchant(conn, b, detail=True)
        out["nombre"] += r["nombre"]
        if rank[r["resultat"]] > rank[out["resultat"]]:
            out["resultat"] = r["resultat"]
    return out


def send_test(conn, merchant: dict, lang: str) -> dict:
    """Envoi immédiat des alertes en cours (ou d'un message « tout va bien »), sans attendre la vérification."""
    alerts = current_alerts(conn, merchant, lang) or [{"titre": tr(lang, "notif_ok_title"), "message": tr(lang, "notif_ok_msg"),
                                                         "niveau": "succes", "id": None}]
    acc = account(conn, merchant)
    to = recipient(merchant, conn)
    result = mailer.send_alerts(to, lang, _greeting(acc, merchant), alerts, business=merchant["business_name"])
    _record(conn, acc["merchant_id"], to, result, len([a for a in alerts if a.get("id")]))
    if result != "echec":
        now = datetime.now().strftime(DATE_FMT)
        conn.executemany("INSERT OR IGNORE INTO alert_notifications (merchant_id, alert_id, sent_at) VALUES (?,?,?)",
                         [(merchant["merchant_id"], a["id"], now) for a in alerts if a.get("id")])
        conn.commit()
    return {"envoi": result, "email": to, "alertes": len([a for a in alerts if a.get("id")])}


def run_once() -> int:
    if not _RUN_LOCK.acquire(blocking=False):
        return 0
    try:
        conn = connect()
        try:
            # comptes qui ont activé l'option, et les activités supplémentaires de ces comptes
            rows = conn.execute("""SELECT m.* FROM merchants m LEFT JOIN merchants o ON o.merchant_id = m.owner_id
                                   WHERE m.approval_status = 'approved' AND
                                         ((m.owner_id IS NULL AND m.notif_email = 1) OR
                                          (m.owner_id IS NOT NULL AND o.notif_email = 1 AND o.approval_status = 'approved'))""").fetchall()
            return sum(check_merchant(conn, dict(r)) for r in rows)
        finally:
            conn.close()
    except Exception:  # une vérification ratée ne doit jamais arrêter le serveur
        log.exception("Vérification des alertes par e-mail impossible")
        return 0
    finally:
        _RUN_LOCK.release()


def check_soon(merchant_id: str) -> None:
    """Après une action qui peut créer une alerte (transactions simulées, activation des alertes par e-mail) :
    vérification immédiate en arrière-plan, sans attendre la boucle périodique."""
    if config.NOTIF_MINUTES <= 0:
        return

    def job():
        conn = connect()
        try:
            row = conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (merchant_id,)).fetchone()
            if row:
                check_merchant(conn, dict(row))
        except Exception:
            log.exception("Envoi des alertes de %s impossible", merchant_id)
        finally:
            conn.close()

    threading.Thread(target=job, name="notif-now", daemon=True).start()


def start_loop() -> None:
    if config.NOTIF_MINUTES <= 0:
        return

    def loop():
        time.sleep(20)
        while True:
            run_once()
            time.sleep(config.NOTIF_MINUTES * 60)

    threading.Thread(target=loop, name="notif-loop", daemon=True).start()
