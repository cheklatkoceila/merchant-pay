"""Dépendances partagées : commerçant connecté et date de référence."""
from __future__ import annotations

import sqlite3

import pandas as pd
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config
from .db import get_db
from .i18n import lang_dep, tr
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def current_account(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    conn: sqlite3.Connection = Depends(get_db),
    lang: str = Depends(lang_dep),
) -> dict:
    """Le compte connecté (titulaire), quelle que soit l'activité affichée."""
    merchant_id = decode_token(creds.credentials, "merchant") if creds else None
    row = conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (merchant_id,)).fetchone() if merchant_id else None
    if not row or row["owner_id"]:  # une activité supplémentaire n'ouvre jamais de session à elle seule
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, tr(lang, "err_session"), headers={"WWW-Authenticate": "Bearer"})
    if row["approval_status"] != "approved":  # compte suspendu pendant la session
        raise HTTPException(status.HTTP_403_FORBIDDEN, {"code": f"compte_{row['approval_status']}",
                                                        "message": tr(lang, "err_account_inactive")})
    return dict(row)


def current_merchant(
    acc: dict = Depends(current_account),
    conn: sqlite3.Connection = Depends(get_db),
    activite: str | None = Header(None, alias="X-Activite"),
) -> dict:
    """Le commerce affiché : le commerce principal du compte, ou l'activité choisie dans l'en-tête X-Activite
    (une activité du même titulaire, validée et dont la formule est en cours ; sinon le commerce principal).
    Les réglages du compte (adresse e-mail, alertes, mot de passe, abonnement Crédit) restent ceux du titulaire,
    disponibles sous la clé « _compte »."""
    m = acc
    if activite and activite != acc["merchant_id"]:
        from . import activities  # import tardif : activities dépend de la base
        row = conn.execute("SELECT * FROM merchants WHERE merchant_id = ? AND owner_id = ? AND approval_status = 'approved'",
                           (activite, acc["merchant_id"])).fetchone()
        if row and activities.usable(conn, activite):
            m = dict(row)
    return {**m, "_compte": acc}


def account_of(m: dict) -> dict:
    """Compte titulaire d'un commerce renvoyé par current_merchant."""
    return m.get("_compte") or m


def current_admin(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    conn: sqlite3.Connection = Depends(get_db),
    lang: str = Depends(lang_dep),
) -> dict:
    admin_id = decode_token(creds.credentials, "admin") if creds else None
    row = conn.execute("SELECT * FROM admins WHERE admin_id = ?", (admin_id,)).fetchone() if admin_id else None
    if not row:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, tr(lang, "err_admin_only"), headers={"WWW-Authenticate": "Bearer"})
    return dict(row)


def get_as_of(conn: sqlite3.Connection) -> pd.Timestamp:
    """« Aujourd'hui » pour l'application : MP_AS_OF ou la dernière transaction enregistrée."""
    if config.AS_OF:
        return pd.Timestamp(config.AS_OF)
    last = conn.execute("SELECT MAX(transaction_date) FROM transactions").fetchone()[0]
    return pd.Timestamp(last) if last else pd.Timestamp.now().floor("min")


def as_of_dep(conn: sqlite3.Connection = Depends(get_db)) -> pd.Timestamp:
    return get_as_of(conn)


def public_merchant(m: dict) -> dict:
    return {k: v for k, v in m.items() if k not in ("password_hash", "google_sub", "commerce_document") and not k.startswith("_")}


def public_admin(a: dict) -> dict:
    return {k: a[k] for k in ("admin_id", "email", "full_name", "created_at", "last_login_at") if k in a.keys()} | {"role": "admin"}
