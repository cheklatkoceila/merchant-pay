"""Module 1 – Authentification.

Parcours d'un nouveau commerçant : formulaire + registre de commerce -> code reçu par e-mail ->
validation du registre par l'administrateur -> e-mail « compte activé » -> connexion.
Connexion Google pour les comptes existants ; connexion séparée de l'administrateur."""
import hashlib
import hmac
import logging
import re
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from .. import caisses, config, mailer
from ..analytics import CATEGORIES
from ..db import DATE_FMT, get_db
from ..deps import public_admin, public_merchant
from ..i18n import lang_dep, tr
from ..schemas import ForgotIn, GoogleIn, LoginIn, ResendIn, ResetIn, VerifyIn
from ..security import create_ticket, create_token, decode_ticket, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentification"])
log = logging.getLogger("merchant_pay.auth")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Mobiles 05/06/07 et fixes, avec 0 ou +213 (espaces, points et tirets ignorés)
PHONE_RE = re.compile(r"^(?:\+213|00213|0)[2-7]\d{7,8}$")


def _new_id(conn: sqlite3.Connection) -> str:
    from ..activities import new_id
    return new_id(conn)


def _session(conn: sqlite3.Connection, merchant_id: str, **extra) -> dict:
    conn.execute("UPDATE merchants SET last_login_at = ? WHERE merchant_id = ?", (datetime.now().strftime(DATE_FMT), merchant_id))
    conn.commit()
    m = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (merchant_id,)).fetchone())
    return {"access_token": create_token(merchant_id, "merchant"), "token_type": "bearer", "commercant": public_merchant(m), **extra}


def _check_status(row, lang: str) -> None:
    """Refuse la connexion d'un compte en attente, refusé ou suspendu, avec un code exploitable par l'interface."""
    status = row["approval_status"]
    if status == "approved":
        return
    motif = (row["rejection_reason"] or "").strip() or tr(lang, "no_reason")
    message = {"pending": tr(lang, "err_pending"), "rejected": tr(lang, "err_rejected", motif=motif),
               "suspended": tr(lang, "err_suspended", motif=motif)}[status]
    raise HTTPException(403, {"code": f"compte_{status}", "message": message, "email": row["email"]})


# --------------------------------------------------------------------------- registre de commerce
DOC_TYPES = {
    "application/pdf": (".pdf", lambda d: d.startswith(b"%PDF-")),
    "image/jpeg": (".jpg", lambda d: d.startswith(b"\xff\xd8\xff")),
    "image/png": (".png", lambda d: d.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/webp": (".webp", lambda d: d.startswith(b"RIFF") and d[8:12] == b"WEBP"),
}


async def _save_document(file: UploadFile | None, lang: str) -> tuple[str, str]:
    """Vérifie le type réel (signature du fichier) et la taille, puis enregistre sous un nom aléatoire."""
    if file is None or not file.filename:
        raise HTTPException(422, tr(lang, "err_document_required"))
    if file.content_type not in DOC_TYPES:
        raise HTTPException(415, tr(lang, "err_document_type"))
    data = await file.read(config.DOCUMENT_MAX_BYTES + 1)
    if len(data) > config.DOCUMENT_MAX_BYTES:
        raise HTTPException(413, tr(lang, "err_document_size"))
    suffix, signature_ok = DOC_TYPES[file.content_type]
    if not data or not signature_ok(data):
        raise HTTPException(415, tr(lang, "err_document_content"))
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{suffix}"
    (config.UPLOAD_DIR / stored).write_bytes(data)
    original = re.sub(r"[^\w.\- ]", "_", file.filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1])[:120]
    return stored, original


def _remove_document(name: str | None) -> None:
    if name and re.fullmatch(r"[a-f0-9]{32}\.(pdf|jpg|png|webp)", name):
        (config.UPLOAD_DIR / name).unlink(missing_ok=True)


# --------------------------------------------------------------------------- code de vérification par e-mail
def _code_hash(merchant_id: str, code: str) -> str:
    return hmac.new(config.SECRET_KEY.encode(), f"{merchant_id}:{code}".encode(), hashlib.sha256).hexdigest()


def _issue_code(conn: sqlite3.Connection, m: dict, lang: str) -> dict:
    """Crée un nouveau code (l'ancien devient invalide) et l'envoie par e-mail."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    now = datetime.now()
    conn.execute("INSERT OR REPLACE INTO email_codes (merchant_id, code_hash, expires_at, sent_at, attempts) VALUES (?,?,?,?,0)",
                 (m["merchant_id"], _code_hash(m["merchant_id"], code),
                  (now + timedelta(minutes=config.CODE_MINUTES)).strftime(DATE_FMT), now.strftime(DATE_FMT)))
    conn.commit()
    try:
        envoi = mailer.send_code(m["email"], code, lang, m.get("owner_name") or m.get("business_name") or "")
    except Exception as exc:  # serveur SMTP injoignable, identifiants refusés…
        log.debug("Échec de l'envoi du code à %s", m["email"], exc_info=True)
        mailer.print_console(m["email"], code, f"e-mail non envoyé : {mailer.explain(exc)}")
        envoi = "echec"
    return {"verification_requise": True, "email": m["email"], "envoi": envoi,
            "minutes": config.CODE_MINUTES, "delai_renvoi": config.CODE_RESEND_SECONDS}


def _seconds_since_sent(conn: sqlite3.Connection, merchant_id: str) -> float | None:
    row = conn.execute("SELECT sent_at FROM email_codes WHERE merchant_id = ?", (merchant_id,)).fetchone()
    return None if not row else (datetime.now() - datetime.strptime(row["sent_at"], DATE_FMT)).total_seconds()


def _pending(conn: sqlite3.Connection, email: str, lang: str) -> dict:
    row = conn.execute("SELECT * FROM merchants WHERE LOWER(email) = ?", (email.strip().lower(),)).fetchone()
    if not row:
        raise HTTPException(404, tr(lang, "err_no_pending"))
    if row["email_verified"]:
        raise HTTPException(409, tr(lang, "err_already_verified"))
    return dict(row)


@router.post("/connexion")
def login(body: LoginIn, conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    ident = body.identifiant.strip()
    row = conn.execute("SELECT * FROM merchants WHERE (LOWER(email) = LOWER(?) OR UPPER(merchant_id) = UPPER(?)) AND owner_id IS NULL",
                       (ident, ident)).fetchone()
    if not row or not verify_password(body.mot_de_passe, row["password_hash"]):
        raise HTTPException(401, tr(lang, "err_login"))
    if not row["email_verified"]:
        since = _seconds_since_sent(conn, row["merchant_id"])
        info = (_issue_code(conn, dict(row), lang) if since is None or since >= config.CODE_RESEND_SECONDS else
                {"verification_requise": True, "email": row["email"], "envoi": "deja_envoye", "minutes": config.CODE_MINUTES,
                 "delai_renvoi": max(0, int(config.CODE_RESEND_SECONDS - since))})
        raise HTTPException(403, {"code": "email_non_verifie", "message": tr(lang, "err_unverified"), **info})
    _check_status(row, lang)
    return _session(conn, row["merchant_id"])


@router.post("/inscription", status_code=201)
async def register(
    owner_name: str = Form(..., max_length=80),
    email: str = Form(..., max_length=120),
    phone: str = Form(..., max_length=20),
    business_name: str = Form(..., max_length=80),
    category: str = Form(...),
    city: str = Form("", max_length=60),
    address: str = Form("", max_length=160),
    mot_de_passe: str = Form("", max_length=128, description="Facultatif pour une inscription commencée avec Google"),
    confirmation_mot_de_passe: str = Form("", max_length=128),
    accepte_conditions: bool = Form(False),
    document: UploadFile | None = File(None, description="Registre de commerce : PDF, JPG, PNG ou WEBP, 8 Mo au plus"),
    google_ticket: str = Form("", max_length=2000, description="Jeton remis par /auth/google : adresse déjà vérifiée par Google"),
    conn: sqlite3.Connection = Depends(get_db),
    lang: str = Depends(lang_dep),
):
    """Demande d'ouverture de compte : informations, registre de commerce et consentement.
    Un code est envoyé par e-mail, sauf si l'inscription a commencé avec Google (adresse déjà vérifiée)."""
    phone_n = re.sub(r"[\s.\-()]", "", phone)
    email = email.strip().lower()
    google = None
    if google_ticket:
        google = decode_ticket(google_ticket)
        if not google:
            raise HTTPException(401, tr(lang, "err_google_ticket"))
        email = google["email"].lower()  # l'adresse vérifiée par Google fait foi
    password_given = bool(mot_de_passe) or not google
    checks = [
        (len(owner_name.strip()) >= 3, "err_name"),
        (len(business_name.strip()) >= 2, "err_business"),
        (bool(EMAIL_RE.match(email)), "err_email"),
        (bool(PHONE_RE.match(phone_n)), "err_phone"),
        (category in CATEGORIES, "err_category"),
        (not password_given or (len(mot_de_passe) >= 8 and any(c.isdigit() for c in mot_de_passe)), "err_pw_weak"),
        (not password_given or mot_de_passe == confirmation_mot_de_passe, "err_pw_mismatch"),
        (accepte_conditions, "err_consent"),
    ]
    for ok, key in checks:
        if not ok:
            raise HTTPException(422, tr(lang, key))
    existing = conn.execute("SELECT * FROM merchants WHERE LOWER(email) = ?", (email,)).fetchone()
    # Une demande jamais confirmée ou refusée peut être refaite ; un compte actif, en attente ou suspendu, non
    if existing and existing["email_verified"] and existing["approval_status"] != "rejected":
        raise HTTPException(409, tr(lang, "err_exists"))
    stored, original = await _save_document(document, lang)
    now = datetime.now().strftime(DATE_FMT)
    # Inscription Google sans mot de passe : mot de passe aléatoire inutilisable (connexion par Google, ou « mot de passe oublié »)
    pw_hash = hash_password(mot_de_passe if password_given else secrets.token_urlsafe(24))
    verified = 1 if google else 0
    provider = "google" if google else "email"
    sub = google["sub"] if google else None
    values = (business_name.strip(), category, city.strip(), address.strip(), phone_n, email, pw_hash,
              now, owner_name.strip(), now, config.CONSENT_VERSION, stored, original, provider, verified, sub)
    if existing:  # demande non confirmée ou refusée : on la remplace (même adresse, nouvelles informations et nouveau document)
        merchant_id = existing["merchant_id"]
        _remove_document(existing["commerce_document"])
        conn.execute(
            """UPDATE merchants SET business_name = ?, category = ?, city = ?, address = ?, phone = ?, email = ?,
                   password_hash = ?, created_at = ?, owner_name = ?, consent_at = ?, consent_version = ?,
                   commerce_document = ?, commerce_document_name = ?, auth_provider = ?, email_verified = ?,
                   google_sub = COALESCE(?, google_sub), approval_status = 'pending', rejection_reason = ''
               WHERE merchant_id = ?""", (*values, merchant_id))
    else:
        merchant_id = _new_id(conn)
        conn.execute(
            """INSERT INTO merchants (business_name, category, city, address, phone, email, password_hash, created_at,
                                      owner_name, consent_at, consent_version, commerce_document, commerce_document_name,
                                      auth_provider, email_verified, google_sub, merchant_id, monthly_goal, approval_status)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,'pending')""", (*values, merchant_id))
    caisses.ensure_default(conn, merchant_id)
    conn.commit()
    m = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (merchant_id,)).fetchone())
    if google:  # adresse déjà vérifiée par Google : directement en validation chez l'administrateur
        conn.execute("DELETE FROM email_codes WHERE merchant_id = ?", (merchant_id,))
        conn.commit()
        _notify_admins(conn, m)
        return {"verification_requise": False, "statut": "en_attente_validation", "email": email,
                "message": tr(lang, "msg_pending"), "merchant_id": merchant_id}
    return {**_issue_code(conn, m, lang), "merchant_id": merchant_id}


def _notify_admins(conn: sqlite3.Connection, m: dict) -> None:
    for (admin_email,) in conn.execute("SELECT email FROM admins").fetchall():
        mailer.send_notice(admin_email, "new_request", "fr", name=m["business_name"], email=m["email"])


@router.post("/verifier-email")
def verify_email(body: VerifyIn, conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    """Confirme l'adresse avec le code reçu, puis ouvre la session."""
    m = _pending(conn, body.email, lang)
    row = conn.execute("SELECT * FROM email_codes WHERE merchant_id = ?", (m["merchant_id"],)).fetchone()
    if not row:
        raise HTTPException(400, tr(lang, "err_code_none"))
    if row["attempts"] >= config.CODE_MAX_ATTEMPTS:
        raise HTTPException(429, tr(lang, "err_code_attempts"))
    if datetime.now() > datetime.strptime(row["expires_at"], DATE_FMT):
        raise HTTPException(400, tr(lang, "err_code_expired"))
    code = re.sub(r"\D", "", body.code)
    if not hmac.compare_digest(row["code_hash"], _code_hash(m["merchant_id"], code)):
        conn.execute("UPDATE email_codes SET attempts = attempts + 1 WHERE merchant_id = ?", (m["merchant_id"],))
        conn.commit()
        left = config.CODE_MAX_ATTEMPTS - row["attempts"] - 1
        raise HTTPException(429 if left <= 0 else 400, tr(lang, "err_code_attempts") if left <= 0 else tr(lang, "err_code_wrong", n=left))
    conn.execute("UPDATE merchants SET email_verified = 1 WHERE merchant_id = ?", (m["merchant_id"],))
    conn.execute("DELETE FROM email_codes WHERE merchant_id = ?", (m["merchant_id"],))
    conn.commit()
    if m["approval_status"] == "approved":  # compte déjà validé (créé par l'administrateur)
        return _session(conn, m["merchant_id"], nouveau=True)
    _notify_admins(conn, m)
    return {"statut": "en_attente_validation", "email": m["email"], "message": tr(lang, "msg_pending")}


@router.post("/renvoyer-code")
def resend_code(body: ResendIn, conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    """Envoie un nouveau code (au plus un par minute)."""
    m = _pending(conn, body.email, lang)
    since = _seconds_since_sent(conn, m["merchant_id"])
    if since is not None and since < config.CODE_RESEND_SECONDS:
        raise HTTPException(429, tr(lang, "err_resend_wait", n=int(config.CODE_RESEND_SECONDS - since) + 1))
    return _issue_code(conn, m, lang)


def verify_google_token(credential: str) -> dict:
    """Vérifie la signature du jeton Google (ID token) et renvoie ses informations."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    return id_token.verify_oauth2_token(credential, google_requests.Request(), config.GOOGLE_CLIENT_ID)


@router.post("/google")
def google_login(body: GoogleIn, conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    if not config.GOOGLE_CLIENT_ID:
        raise HTTPException(503, tr(lang, "err_google_off"))
    try:
        info = verify_google_token(body.credential)
    except Exception:
        raise HTTPException(401, tr(lang, "err_google_bad"))
    email = (info.get("email") or "").lower()
    if not email or not info.get("email_verified"):
        raise HTTPException(401, tr(lang, "err_google_bad"))
    row = conn.execute("SELECT * FROM merchants WHERE google_sub = ? OR LOWER(email) = ?", (info["sub"], email)).fetchone()
    if not row:
        # Toute ouverture de compte passe par le formulaire (registre de commerce) : on le pré-remplit, et le ticket
        # signé prouve que l'adresse a été vérifiée par Google (pas de code e-mail à saisir)
        ticket = create_ticket({"sub": info["sub"], "email": email, "name": info.get("name", "")}, config.GOOGLE_TICKET_MINUTES)
        raise HTTPException(409, {"code": "inscription_requise", "message": tr(lang, "err_google_register"),
                                  "email": email, "nom": info.get("name", ""), "ticket": ticket})
    if not row["google_sub"] or not row["email_verified"]:  # Google garantit que l'adresse appartient à l'utilisateur
        conn.execute("UPDATE merchants SET google_sub = ?, email_verified = 1 WHERE merchant_id = ?", (info["sub"], row["merchant_id"]))
        conn.execute("DELETE FROM email_codes WHERE merchant_id = ?", (row["merchant_id"],))
        conn.commit()
        row = conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (row["merchant_id"],)).fetchone()
    _check_status(row, lang)
    return _session(conn, row["merchant_id"], nouveau=False)


# --------------------------------------------------------------------------- mot de passe oublié
def _reset_row(conn: sqlite3.Connection, merchant_id: str):
    return conn.execute("SELECT * FROM password_resets WHERE merchant_id = ?", (merchant_id,)).fetchone()


@router.post("/mot-de-passe-oublie")
def forgot_password(body: ForgotIn, conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    """Envoie un code pour choisir un nouveau mot de passe. Même réponse que l'adresse soit connue ou non."""
    email = body.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(422, tr(lang, "err_email"))
    answer = {"email": email, "minutes": config.CODE_MINUTES, "delai_renvoi": config.CODE_RESEND_SECONDS,
              "envoi": "email" if mailer.smtp_configured() and mailer.deliverable(email) else "console",
              "message": tr(lang, "msg_reset_sent")}
    row = conn.execute("SELECT * FROM merchants WHERE LOWER(email) = ?", (email,)).fetchone()
    if not row:
        return answer
    prev = _reset_row(conn, row["merchant_id"])
    if prev:
        since = (datetime.now() - datetime.strptime(prev["sent_at"], DATE_FMT)).total_seconds()
        if since < config.CODE_RESEND_SECONDS:
            raise HTTPException(429, tr(lang, "err_resend_wait", n=int(config.CODE_RESEND_SECONDS - since) + 1))
    code = f"{secrets.randbelow(1_000_000):06d}"
    now = datetime.now()
    conn.execute("INSERT OR REPLACE INTO password_resets (merchant_id, code_hash, expires_at, sent_at, attempts) VALUES (?,?,?,?,0)",
                 (row["merchant_id"], _code_hash("reset:" + row["merchant_id"], code),
                  (now + timedelta(minutes=config.CODE_MINUTES)).strftime(DATE_FMT), now.strftime(DATE_FMT)))
    conn.commit()
    try:
        answer["envoi"] = mailer.send_code(email, code, lang, row["owner_name"] or row["business_name"], kind="reset")
    except Exception as exc:
        log.debug("Échec de l'envoi du code de réinitialisation à %s", email, exc_info=True)
        mailer.print_console(email, code, f"nouveau mot de passe, e-mail non envoyé : {mailer.explain(exc)}")
        answer["envoi"] = "echec"
    return answer


@router.post("/reinitialiser-mot-de-passe")
def reset_password(body: ResetIn, conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    email = body.email.strip().lower()
    row = conn.execute("SELECT * FROM merchants WHERE LOWER(email) = ?", (email,)).fetchone()
    r = _reset_row(conn, row["merchant_id"]) if row else None
    if not r:
        raise HTTPException(400, tr(lang, "err_code_none"))
    if r["attempts"] >= config.CODE_MAX_ATTEMPTS:
        raise HTTPException(429, tr(lang, "err_code_attempts"))
    if datetime.now() > datetime.strptime(r["expires_at"], DATE_FMT):
        raise HTTPException(400, tr(lang, "err_code_expired"))
    code = re.sub(r"\D", "", body.code)
    if not hmac.compare_digest(r["code_hash"], _code_hash("reset:" + row["merchant_id"], code)):
        conn.execute("UPDATE password_resets SET attempts = attempts + 1 WHERE merchant_id = ?", (row["merchant_id"],))
        conn.commit()
        left = config.CODE_MAX_ATTEMPTS - r["attempts"] - 1
        raise HTTPException(429 if left <= 0 else 400, tr(lang, "err_code_attempts") if left <= 0 else tr(lang, "err_code_wrong", n=left))
    pw = body.mot_de_passe
    if len(pw) < 8 or not any(c.isdigit() for c in pw):
        raise HTTPException(422, tr(lang, "err_pw_weak"))
    if pw != body.confirmation_mot_de_passe:
        raise HTTPException(422, tr(lang, "err_pw_mismatch"))
    # Le code reçu prouve que l'adresse appartient au commerçant : elle est considérée comme confirmée
    conn.execute("UPDATE merchants SET password_hash = ?, email_verified = 1 WHERE merchant_id = ?", (hash_password(pw), row["merchant_id"]))
    conn.execute("DELETE FROM password_resets WHERE merchant_id = ?", (row["merchant_id"],))
    conn.execute("DELETE FROM email_codes WHERE merchant_id = ?", (row["merchant_id"],))
    conn.commit()
    mailer.send_notice(email, "password_changed", lang)
    return {"ok": True, "message": tr(lang, "msg_password_reset")}


# --------------------------------------------------------------------------- administrateur
@router.post("/admin/connexion")
def admin_login(body: LoginIn, conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    row = conn.execute("SELECT * FROM admins WHERE LOWER(email) = ?", (body.identifiant.strip().lower(),)).fetchone()
    if not row or not verify_password(body.mot_de_passe, row["password_hash"]):
        raise HTTPException(401, tr(lang, "err_admin_login"))
    now = datetime.now().strftime(DATE_FMT)
    conn.execute("UPDATE admins SET last_login_at = ? WHERE admin_id = ?", (now, row["admin_id"]))
    # Chaque connexion à l'administration est inscrite au journal d'audit
    conn.execute("INSERT INTO admin_audit (admin_id, action, merchant_id, detail, created_at) VALUES (?, 'connexion', NULL, '', ?)",
                 (row["admin_id"], now))
    conn.commit()
    return {"access_token": create_token(row["admin_id"], "admin"), "token_type": "bearer", "admin": public_admin(dict(row))}
