"""Abonnement mensuel « Merchant Pay Crédit » : essai gratuit, abonnement, résiliation et reprise.

Démonstration : aucun paiement réel. Chaque échéance est enregistrée comme « paiement simulé » ; en production,
le prélèvement passerait par la banque du commerçant ou par la plateforme de paiement en ligne CIB / Edahabia.
Le prix (MP_CREDIT_PRIX_DA) et la durée de l'essai (MP_CREDIT_ESSAI_JOURS) se règlent dans la configuration."""
from __future__ import annotations

import calendar
import sqlite3
from datetime import datetime, timedelta

from . import config
from .db import DATE_FMT

PLAN = "credit"


def now() -> datetime:
    return datetime.now().replace(microsecond=0)


def _fmt(d: datetime | None) -> str | None:
    return d.strftime(DATE_FMT) if d else None


def _parse(s: str | None) -> datetime | None:
    return datetime.strptime(s, DATE_FMT) if s else None


def add_month(d: datetime) -> datetime:
    month = d.month % 12 + 1
    year = d.year + (d.month == 12)
    return d.replace(year=year, month=month, day=min(d.day, calendar.monthrange(year, month)[1]))


def _row(conn: sqlite3.Connection, merchant_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM subscriptions WHERE merchant_id = ?", (merchant_id,)).fetchone()
    return dict(r) if r else None


def _save(conn: sqlite3.Connection, merchant_id: str, **changes) -> None:
    changes["updated_at"] = _fmt(now())
    sets = ", ".join(f"{k} = ?" for k in changes)
    conn.execute(f"UPDATE subscriptions SET {sets} WHERE merchant_id = ?", (*changes.values(), merchant_id))


def _pay(conn: sqlite3.Connection, merchant_id: str, amount: int, start: datetime, end: datetime) -> None:
    conn.execute("INSERT INTO subscription_payments (merchant_id, amount_da, period_start, period_end, method, created_at, plan) "
                 "VALUES (?,?,?,?, 'simulation', ?, ?)", (merchant_id, amount, _fmt(start), _fmt(end), _fmt(now()), PLAN))


def refresh(conn: sqlite3.Connection, merchant_id: str) -> dict | None:
    """Met l'abonnement à jour à l'instant présent : fin d'essai, renouvellement mensuel (paiement simulé), expiration."""
    sub = _row(conn, merchant_id)
    if not sub:
        return None
    t = now()
    status, trial_end, period_end = sub["status"], _parse(sub["trial_ends_at"]), _parse(sub["current_period_end"])
    if status == "essai" and trial_end and trial_end < t:
        _save(conn, merchant_id, status="expire")
    elif status == "actif" and period_end and period_end < t:
        while period_end < t:  # une échéance par mois écoulé
            nxt = add_month(period_end)
            _pay(conn, merchant_id, sub["price_da"], period_end, nxt)
            period_end = nxt
        _save(conn, merchant_id, current_period_end=_fmt(period_end))
    elif status == "resilie":
        until = period_end or trial_end
        if not until or until < t:
            _save(conn, merchant_id, status="expire")
    conn.commit()
    return _row(conn, merchant_id)


def state(conn: sqlite3.Connection, merchant_id: str) -> dict:
    """Ce que l'interface affiche : statut, accès au module, dates, prix, échéances payées."""
    sub = refresh(conn, merchant_id)
    out = {"plan": PLAN, "prix": config.CREDIT_PRICE_DA, "essai_jours": config.CREDIT_TRIAL_DAYS, "statut": None, "acces": False,
           "essai_disponible": sub is None, "fin_essai": None, "fin_periode": None, "prochain_prelevement": None, "paiements": []}
    if not sub:
        return out
    t = now()
    trial_end, period_end = _parse(sub["trial_ends_at"]), _parse(sub["current_period_end"])
    out.update(statut=sub["status"], prix=sub["price_da"], fin_essai=sub["trial_ends_at"], fin_periode=sub["current_period_end"],
               debut=sub["started_at"], resiliation=sub["canceled_at"])
    if sub["status"] == "essai":
        out["acces"] = bool(trial_end and trial_end >= t)
        out["jours_restants"] = max(0, (trial_end - t).days + (1 if (trial_end - t).seconds else 0)) if trial_end else 0
    elif sub["status"] == "actif":
        out["acces"] = True
        out["prochain_prelevement"] = sub["current_period_end"]
    elif sub["status"] == "resilie":
        until = period_end or trial_end
        out["acces"] = bool(until and until >= t)
        out["fin_acces"] = _fmt(until)
    out["paiements"] = [dict(r) for r in conn.execute(
        "SELECT id, amount_da, period_start, period_end, method, created_at FROM subscription_payments WHERE merchant_id = ? "
        "AND plan = ? ORDER BY created_at DESC, id DESC LIMIT 12", (merchant_id, PLAN))]
    return out


def start_trial(conn: sqlite3.Connection, merchant_id: str) -> str | None:
    """Démarre l'essai gratuit. Renvoie un code d'erreur si l'essai a déjà été utilisé."""
    if _row(conn, merchant_id):
        return "essai_deja_utilise"
    t = now()
    conn.execute("INSERT INTO subscriptions (merchant_id, plan, status, price_da, started_at, trial_ends_at, trial_used, updated_at) "
                 "VALUES (?,?, 'essai', ?, ?, ?, 1, ?)",
                 (merchant_id, PLAN, config.CREDIT_PRICE_DA, _fmt(t), _fmt(t + timedelta(days=config.CREDIT_TRIAL_DAYS)), _fmt(t)))
    conn.commit()
    return None


def subscribe(conn: sqlite3.Connection, merchant_id: str) -> None:
    """Abonnement mensuel. Pendant l'essai, le premier prélèvement a lieu à la fin de l'essai ; sinon, tout de suite."""
    sub = refresh(conn, merchant_id)
    t = now()
    if sub and sub["status"] == "actif":
        return
    trial_end = _parse(sub["trial_ends_at"]) if sub else None
    if sub and sub["status"] in ("essai", "resilie") and trial_end and trial_end >= t and not sub["current_period_end"]:
        _save(conn, merchant_id, status="actif", current_period_end=_fmt(trial_end), canceled_at=None)
    elif sub and sub["status"] == "resilie" and sub["current_period_end"] and _parse(sub["current_period_end"]) >= t:
        _save(conn, merchant_id, status="actif", canceled_at=None)
    else:
        end = add_month(t)
        if sub:
            _save(conn, merchant_id, status="actif", current_period_end=_fmt(end), canceled_at=None, price_da=config.CREDIT_PRICE_DA)
        else:
            conn.execute("INSERT INTO subscriptions (merchant_id, plan, status, price_da, started_at, current_period_end, trial_used, updated_at) "
                         "VALUES (?,?, 'actif', ?, ?, ?, 0, ?)", (merchant_id, PLAN, config.CREDIT_PRICE_DA, _fmt(t), _fmt(end), _fmt(t)))
        _pay(conn, merchant_id, config.CREDIT_PRICE_DA, t, end)
    conn.commit()


def cancel(conn: sqlite3.Connection, merchant_id: str) -> None:
    """Résiliation : l'accès reste ouvert jusqu'à la fin de la période payée (ou de l'essai)."""
    sub = refresh(conn, merchant_id)
    if sub and sub["status"] in ("essai", "actif"):
        _save(conn, merchant_id, status="resilie", canceled_at=_fmt(now()))
        conn.commit()


def has_access(conn: sqlite3.Connection, merchant_id: str) -> bool:
    return state(conn, merchant_id)["acces"]


def summary(conn: sqlite3.Connection) -> dict:
    """Pour l'administrateur : essais, abonnés, revenu mensuel récurrent, encaissé (simulé)."""
    for (mid,) in conn.execute("SELECT merchant_id FROM subscriptions").fetchall():
        refresh(conn, mid)
    counts = dict(conn.execute("SELECT status, COUNT(*) FROM subscriptions GROUP BY status").fetchall())
    mrr = conn.execute("SELECT COALESCE(SUM(price_da), 0) FROM subscriptions WHERE status = 'actif'").fetchone()[0]
    paid = conn.execute("SELECT COALESCE(SUM(amount_da), 0), COUNT(*) FROM subscription_payments WHERE plan = ?", (PLAN,)).fetchone()
    return {"essais": counts.get("essai", 0), "actifs": counts.get("actif", 0), "resilies": counts.get("resilie", 0),
            "expires": counts.get("expire", 0), "revenu_mensuel": int(mrr), "encaisse": int(paid[0]), "paiements": int(paid[1]),
            "prix": config.CREDIT_PRICE_DA}
