"""Contact (page d'accueil) et boîte à idées (espace commerçant), lus et traités par l'administrateur."""
import sqlite3
import threading
import time
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from .. import mailer
from ..db import DATE_FMT, get_db
from ..deps import account_of, current_admin, current_merchant
from ..i18n import lang_dep, tr
from ..schemas import ContactIn, MessageStatusIn, SuggestionIn
from .auth import EMAIL_RE

router = APIRouter(tags=["Messages"])
_RATE: dict[str, list[float]] = {}
_RATE_LOCK = threading.Lock()


def _rate_ok(key: str, limit: int, window: int = 3600) -> bool:
    """Limite simple en mémoire : au plus `limit` envois par `window` secondes et par clé."""
    now = time.monotonic()
    with _RATE_LOCK:
        hits = [t for t in _RATE.get(key, []) if now - t < window]
        if len(hits) >= limit:
            _RATE[key] = hits
            return False
        _RATE[key] = hits + [now]
        return True


def _notify_admins(admin_emails: list[str], kind: str, name: str, email: str, text: str) -> None:
    extrait = text if len(text) <= 160 else text[:157].rstrip() + "…"
    for to in admin_emails:
        mailer.send_notice(to, "new_message", "fr", type=tr("fr", f"kind_{kind}"), name=name, email=email, extrait=extrait)


def _store(conn: sqlite3.Connection, background: BackgroundTasks, kind: str, merchant_id: str | None, name: str, email: str,
           categorie: str, text: str) -> int:
    cur = conn.execute("""INSERT INTO messages (kind, merchant_id, name, email, categorie, body, status, created_at)
                          VALUES (?,?,?,?,?,?,'nouveau',?)""",
                       (kind, merchant_id, name, email, categorie, text, datetime.now().strftime(DATE_FMT)))
    conn.commit()
    admins = [r[0] for r in conn.execute("SELECT email FROM admins").fetchall()]
    background.add_task(_notify_admins, admins, kind, name, email, text)
    return cur.lastrowid


@router.post("/contact", status_code=201)
def contact(body: ContactIn, request: Request, background: BackgroundTasks, conn: sqlite3.Connection = Depends(get_db),
            lang: str = Depends(lang_dep)):
    """Formulaire de contact public (page d'accueil). Le champ caché « site » piège les robots."""
    if body.site.strip():
        return {"ok": True, "message": tr(lang, "msg_contact_sent")}
    name, email, text = body.nom.strip(), body.email.strip().lower(), body.message.strip()
    if len(name) < 2:
        raise HTTPException(422, tr(lang, "err_message_name"))
    if not EMAIL_RE.match(email):
        raise HTTPException(422, tr(lang, "err_email"))
    if len(text) < 10:
        raise HTTPException(422, tr(lang, "err_message_short"))
    ip = request.client.host if request.client else "inconnu"
    if not _rate_ok(f"contact:{ip}", 5) or not _rate_ok(f"contact:{email}", 5):
        raise HTTPException(429, tr(lang, "err_message_rate"))
    _store(conn, background, "contact", None, name, email, "contact", text)
    return {"ok": True, "message": tr(lang, "msg_contact_sent")}


@router.post("/suggestions", status_code=201)
def suggestion(body: SuggestionIn, background: BackgroundTasks, m: dict = Depends(current_merchant),
               conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    """Boîte à idées : une amélioration proposée par un commerçant connecté."""
    text = body.message.strip()
    if len(text) < 10:
        raise HTTPException(422, tr(lang, "err_message_short"))
    if not _rate_ok(f"suggestion:{m['merchant_id']}", 10):
        raise HTTPException(429, tr(lang, "err_message_rate"))
    acc = account_of(m)  # adresse du titulaire, même depuis une activité supplémentaire
    _store(conn, background, "suggestion", m["merchant_id"], acc.get("owner_name") or m["business_name"], acc["email"],
           body.categorie, text)
    return {"ok": True, "message": tr(lang, "msg_suggestion_sent")}


@router.get("/suggestions")
def my_suggestions(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db)):
    """Les idées déjà envoyées par le commerçant, avec leur suivi."""
    rows = conn.execute("""SELECT id, categorie, body, status, created_at, handled_at FROM messages
                           WHERE kind = 'suggestion' AND merchant_id = ? ORDER BY id DESC LIMIT 20""", (m["merchant_id"],)).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/admin/messages")
def admin_messages(type: str = "all", statut: str = "all", admin: dict = Depends(current_admin),
                   conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    if type not in ("all", "contact", "suggestion") or statut not in ("all", "nouveau", "lu", "traite"):
        raise HTTPException(422, tr(lang, "err_bad_action"))
    sql, args = """SELECT ms.*, mc.business_name, ad.full_name AS handled_by_name FROM messages ms
                   LEFT JOIN merchants mc ON mc.merchant_id = ms.merchant_id
                   LEFT JOIN admins ad ON ad.admin_id = ms.handled_by WHERE 1 = 1""", []
    if type != "all":
        sql += " AND ms.kind = ?"
        args.append(type)
    if statut != "all":
        sql += " AND ms.status = ?"
        args.append(statut)
    rows = conn.execute(sql + " ORDER BY ms.id DESC LIMIT 300", args).fetchall()
    counts = {"all": 0, "contact": 0, "suggestion": 0, "nouveau": 0, "lu": 0, "traite": 0}
    for kind, status, n in conn.execute("SELECT kind, status, COUNT(*) FROM messages GROUP BY kind, status"):
        counts["all"] += n
        counts[kind] += n
        counts[status] += n
    return {"comptes": counts, "items": [dict(r) for r in rows]}


@router.post("/admin/messages/{message_id}/statut")
def admin_message_status(message_id: int, body: MessageStatusIn, admin: dict = Depends(current_admin),
                         conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
    if not row:
        raise HTTPException(404, tr(lang, "err_message_not_found"))
    handled = (datetime.now().strftime(DATE_FMT), admin["admin_id"]) if body.statut != "nouveau" else (None, None)
    conn.execute("UPDATE messages SET status = ?, handled_at = ?, handled_by = ? WHERE id = ?", (body.statut, *handled, message_id))
    if body.statut == "traite":
        conn.execute("INSERT INTO admin_audit (admin_id, action, merchant_id, detail, created_at) VALUES (?,?,?,?,?)",
                     (admin["admin_id"], "message_traite", row["merchant_id"], f"{row['kind']} n° {message_id} : {row['name']}",
                      datetime.now().strftime(DATE_FMT)))
    conn.commit()
    return {"ok": True}
