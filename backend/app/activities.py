"""Activités multiples : un commerçant peut gérer d'autres commerces (activités) en parallèle de son commerce principal.

Chaque activité est un commerce à part entière (ligne de la table merchants avec owner_id = compte titulaire) : ses
transactions, ses caisses, ses alertes, son tableau de bord, son score de crédit. Le compte titulaire garde la
connexion, le mot de passe, l'adresse des alertes et l'abonnement Crédit, valables pour toutes ses activités.

Formule « activité supplémentaire » : prix mensuel par activité (MP_ACTIVITE_PRIX_DA, 1 900 DA HT par défaut ; 0 pour
la rendre gratuite). Démonstration : aucun paiement réel, chaque échéance est enregistrée comme « paiement simulé ».
Après résiliation, l'activité reste ouverte jusqu'à la fin du mois payé, puis passe en lecture seule (expirée) :
ses données sont conservées et elle peut être réactivée."""
from __future__ import annotations

import sqlite3
from datetime import datetime

from . import caisses as caisses_mod
from . import config
from .db import DATE_FMT
from .subscriptions import add_month, now

PLAN = "activite"


def _fmt(d: datetime | None) -> str | None:
    return d.strftime(DATE_FMT) if d else None


def _parse(s: str | None) -> datetime | None:
    return datetime.strptime(s, DATE_FMT) if s else None


def _plan(conn: sqlite3.Connection, activity_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM activity_plans WHERE activity_id = ?", (activity_id,)).fetchone()
    return dict(r) if r else None


def _save(conn: sqlite3.Connection, activity_id: str, **changes) -> None:
    changes["updated_at"] = _fmt(now())
    sets = ", ".join(f"{k} = ?" for k in changes)
    conn.execute(f"UPDATE activity_plans SET {sets} WHERE activity_id = ?", (*changes.values(), activity_id))


def _pay(conn: sqlite3.Connection, owner_id: str, activity_id: str, amount: int, start: datetime, end: datetime) -> None:
    if amount <= 0:
        return
    conn.execute("INSERT INTO subscription_payments (merchant_id, amount_da, period_start, period_end, method, created_at, plan, activity_id) "
                 "VALUES (?,?,?,?, 'simulation', ?, ?, ?)", (owner_id, amount, _fmt(start), _fmt(end), _fmt(now()), PLAN, activity_id))


def refresh(conn: sqlite3.Connection, activity_id: str) -> dict | None:
    """Échéances mensuelles (paiements simulés) et fin d'accès après résiliation, à l'instant présent."""
    p = _plan(conn, activity_id)
    if not p:
        return None
    t = now()
    end = _parse(p["current_period_end"])
    if p["status"] == "actif" and end and end < t:
        while end < t:
            nxt = add_month(end)
            _pay(conn, p["owner_id"], activity_id, p["price_da"], end, nxt)
            end = nxt
        _save(conn, activity_id, current_period_end=_fmt(end))
        conn.commit()
    elif p["status"] == "resilie" and (not end or end < t):
        _save(conn, activity_id, status="expire")
        conn.commit()
    return _plan(conn, activity_id)


def usable(conn: sqlite3.Connection, activity_id: str) -> bool:
    """L'activité peut être consultée et alimentée (formule active, ou résiliée mais payée jusqu'à la fin du mois)."""
    p = refresh(conn, activity_id)
    return bool(p and p["status"] in ("actif", "resilie"))


def _state(p: dict | None) -> dict:
    if not p:
        return {"statut": "actif", "prix": 0, "fin_periode": None, "resiliation": None}
    return {"statut": p["status"], "prix": p["price_da"], "debut": p["started_at"], "fin_periode": p["current_period_end"],
            "resiliation": p["canceled_at"]}


def offer() -> dict:
    return {"plan": PLAN, "prix": config.ACTIVITY_PRICE_DA, "gratuit": config.ACTIVITY_PRICE_DA <= 0, "max": config.ACTIVITY_MAX}


def listing(conn: sqlite3.Connection, owner: dict) -> list[dict]:
    """Le commerce principal puis les activités du compte, dans l'ordre de création."""
    rows = conn.execute("SELECT * FROM merchants WHERE owner_id = ? ORDER BY created_at, merchant_id", (owner["merchant_id"],)).fetchall()
    out = [{"merchant_id": owner["merchant_id"], "business_name": owner["business_name"], "category": owner["category"],
            "city": owner["city"], "principal": True, "formule": None, "accessible": True, "approval_status": owner["approval_status"]}]
    for r in rows:
        p = refresh(conn, r["merchant_id"])
        st = _state(p)
        out.append({"merchant_id": r["merchant_id"], "business_name": r["business_name"], "category": r["category"], "city": r["city"],
                    "principal": False, "formule": st, "created_at": r["created_at"], "approval_status": r["approval_status"],
                    "accessible": r["approval_status"] == "approved" and st["statut"] in ("actif", "resilie")})
    return out


def count_open(conn: sqlite3.Connection, owner_id: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM merchants m LEFT JOIN activity_plans p ON p.activity_id = m.merchant_id "
                        "WHERE m.owner_id = ? AND COALESCE(p.status, 'actif') <> 'expire'", (owner_id,)).fetchone()[0]


def new_id(conn: sqlite3.Connection) -> str:
    taken = {r[0] for r in conn.execute("SELECT merchant_id FROM merchants")}
    n = 1000
    while f"MER-{n}" in taken:
        n += 1
    return f"MER-{n}"


def create(conn: sqlite3.Connection, owner: dict, name: str, category: str, city: str, address: str, phone: str,
           monthly_goal: float) -> dict:
    """Crée l'activité (commerce validé, sans connexion propre), sa caisse principale et sa formule mensuelle."""
    mid = new_id(conn)
    t = now()
    conn.execute(
        """INSERT INTO merchants (merchant_id, business_name, category, city, address, phone, email, password_hash, monthly_goal,
                                  created_at, owner_name, consent_at, consent_version, email_verified, approval_status,
                                  reviewed_at, reviewed_by, owner_id, langue, auth_provider)
           VALUES (?,?,?,?,?,?, NULL, '!', ?, ?, ?, ?, ?, 1, 'approved', ?, 'titulaire', ?, ?, 'activite')""",
        (mid, name, category, city, address, phone, monthly_goal, _fmt(t), owner.get("owner_name") or "", owner.get("consent_at"),
         owner.get("consent_version"), _fmt(t), owner["merchant_id"], owner.get("langue") or "fr"))
    price = config.ACTIVITY_PRICE_DA
    end = add_month(t) if price > 0 else None
    conn.execute("INSERT INTO activity_plans (activity_id, owner_id, status, price_da, started_at, current_period_end, updated_at) "
                 "VALUES (?,?, 'actif', ?, ?, ?, ?)", (mid, owner["merchant_id"], max(0, price), _fmt(t), _fmt(end), _fmt(t)))
    if end:
        _pay(conn, owner["merchant_id"], mid, price, t, end)
    caisses_mod.ensure_default(conn, mid)
    conn.commit()
    return dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = ?", (mid,)).fetchone())


def cancel(conn: sqlite3.Connection, activity_id: str) -> None:
    """Résiliation : l'activité reste ouverte jusqu'à la fin de la période payée (immédiatement si elle est gratuite)."""
    p = refresh(conn, activity_id)
    if p and p["status"] == "actif":
        if p["price_da"] <= 0 or not p["current_period_end"]:
            _save(conn, activity_id, status="expire", canceled_at=_fmt(now()))
        else:
            _save(conn, activity_id, status="resilie", canceled_at=_fmt(now()))
        conn.commit()


def resume(conn: sqlite3.Connection, owner_id: str, activity_id: str) -> None:
    """Reprise : annule la résiliation (période déjà payée) ou réactive une activité expirée (nouvelle échéance)."""
    p = refresh(conn, activity_id)
    if not p or p["status"] == "actif":
        return
    t = now()
    end = _parse(p["current_period_end"])
    if p["status"] == "resilie" and end and end >= t:
        _save(conn, activity_id, status="actif", canceled_at=None)
    else:
        price = config.ACTIVITY_PRICE_DA
        nxt = add_month(t) if price > 0 else None
        _save(conn, activity_id, status="actif", canceled_at=None, price_da=max(0, price), current_period_end=_fmt(nxt))
        if nxt:
            _pay(conn, owner_id, activity_id, price, t, nxt)
    conn.commit()


def payments(conn: sqlite3.Connection, owner_id: str, limit: int = 12) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT p.id, p.amount_da, p.period_start, p.period_end, p.method, p.created_at, p.activity_id, m.business_name "
        "FROM subscription_payments p LEFT JOIN merchants m ON m.merchant_id = p.activity_id "
        "WHERE p.merchant_id = ? AND p.plan = ? ORDER BY p.created_at DESC, p.id DESC LIMIT ?", (owner_id, PLAN, limit))]


def summary(conn: sqlite3.Connection) -> dict:
    """Pour l'administrateur : activités supplémentaires ouvertes, revenu mensuel récurrent et encaissé (simulés)."""
    for (aid,) in conn.execute("SELECT activity_id FROM activity_plans").fetchall():
        refresh(conn, aid)
    counts = dict(conn.execute("SELECT status, COUNT(*) FROM activity_plans GROUP BY status").fetchall())
    mrr = conn.execute("SELECT COALESCE(SUM(price_da), 0) FROM activity_plans WHERE status = 'actif'").fetchone()[0]
    paid = conn.execute("SELECT COALESCE(SUM(amount_da), 0), COUNT(*) FROM subscription_payments WHERE plan = ?", (PLAN,)).fetchone()
    owners = conn.execute("SELECT COUNT(DISTINCT owner_id) FROM activity_plans WHERE status <> 'expire'").fetchone()[0]
    return {"actives": counts.get("actif", 0), "resiliees": counts.get("resilie", 0), "expirees": counts.get("expire", 0),
            "titulaires": owners, "revenu_mensuel": int(mrr), "encaisse": int(paid[0]), "paiements": int(paid[1]),
            "prix": config.ACTIVITY_PRICE_DA}
