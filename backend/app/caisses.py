"""Caisses (points d'encaissement) d'un commerçant : comptoirs équipés d'un TPE et vente en ligne.

Chaque transaction est rattachée à une caisse. Règle d'affectation, identique pour le jeu de données,
la migration d'une ancienne base et les transactions simulées :
  - e-commerce et virement            -> caisse « vente en ligne » (créée au premier paiement en ligne) ;
  - TPE, sans contact, paiement mobile -> une caisse de comptoir, choisie de façon stable à partir de
                                          l'identifiant de la transaction (même résultat à chaque calcul).
Scénario de démonstration : les rejets de la dernière semaine du Restaurant Le Djurdjura (MER-2535)
viennent surtout de sa caisse 2, pour montrer le diagnostic « terminal à vérifier »."""
from __future__ import annotations

import sqlite3
import zlib
from datetime import datetime

ONLINE_CHANNELS = {"E-commerce (CIB / Edahabia)", "Bank Transfer / Virement"}
TYPES = ("comptoir", "en_ligne")
MAX_CAISSES = 12
SPLIT = {1: [100], 2: [60, 40], 3: [50, 30, 20]}  # répartition des ventes au comptoir entre caisses
DEMO_MERCHANT = "MER-2535"
DEMO_FAULT_FROM = "2026-11-16"  # début de la panne simulée du terminal de la caisse 2
DATE_FMT = "%Y-%m-%d %H:%M:%S"


def caisse_id(merchant_id: str, n: int | None = None, online: bool = False) -> str:
    return f"{merchant_id}-WEB" if online else f"{merchant_id}-C{n}"


def _bucket(transaction_id: str) -> int:
    return zlib.crc32(transaction_id.encode()) % 100


def choose(transaction_id: str, merchant_id: str, channel: str, status: str, date: str,
           counters: list[str], online: str | None) -> str | None:
    """Caisse d'une transaction. `counters` : caisses de comptoir actives, dans l'ordre ; `online` : caisse en ligne."""
    if channel in ONLINE_CHANNELS and online:
        return online
    if not counters:
        return online
    b = _bucket(transaction_id)
    if (merchant_id == DEMO_MERCHANT and len(counters) >= 2 and status == "Declined"
            and date[:10] >= DEMO_FAULT_FROM):
        return counters[1] if b < 85 else counters[0]
    weights = SPLIT.get(len(counters)) or [100 // len(counters)] * len(counters)
    acc = 0
    for c, w in zip(counters, weights):
        acc += w
        if b < acc:
            return c
    return counters[-1]


def plan_for_dataset(merchants: list[str], counts: dict[str, int], online_merchants: set[str]) -> list[dict]:
    """Caisses du jeu de données : 2 caisses de comptoir pour les commerces les plus fréquentés (30 % du haut)."""
    ranked = sorted(counts.values())
    cut = ranked[int(len(ranked) * 0.7)] if ranked else 0
    out = []
    for mid in merchants:
        n = 2 if (counts.get(mid, 0) >= cut or mid == DEMO_MERCHANT) else 1
        for i in range(1, n + 1):
            out.append({"caisse_id": caisse_id(mid, i), "merchant_id": mid, "nom": None, "type": "comptoir", "rang": i})
        if mid in online_merchants:
            out.append({"caisse_id": caisse_id(mid, online=True), "merchant_id": mid, "nom": None, "type": "en_ligne", "rang": 0})
    return out


# --------------------------------------------------------------------------- base de données
def active(conn: sqlite3.Connection, merchant_id: str) -> tuple[list[str], str | None]:
    rows = conn.execute("SELECT caisse_id, type FROM caisses WHERE merchant_id = ? AND actif = 1 ORDER BY rang, caisse_id",
                        (merchant_id,)).fetchall()
    counters = [r["caisse_id"] for r in rows if r["type"] == "comptoir"]
    online = next((r["caisse_id"] for r in rows if r["type"] == "en_ligne"), None)
    return counters, online


def ensure_default(conn: sqlite3.Connection, merchant_id: str) -> None:
    """Toute boutique a au moins une caisse de comptoir (créée à l'ouverture du compte)."""
    if not conn.execute("SELECT 1 FROM caisses WHERE merchant_id = ?", (merchant_id,)).fetchone():
        conn.execute("INSERT INTO caisses (caisse_id, merchant_id, nom, type, rang, actif, created_at) VALUES (?,?,?,?,?,1,?)",
                     (caisse_id(merchant_id, 1), merchant_id, None, "comptoir", 1, datetime.now().strftime(DATE_FMT)))


def ensure_online(conn: sqlite3.Connection, merchant_id: str) -> str:
    row = conn.execute("SELECT caisse_id, actif FROM caisses WHERE merchant_id = ? AND type = 'en_ligne' ORDER BY rang LIMIT 1",
                       (merchant_id,)).fetchone()
    if row:
        if not row["actif"]:
            conn.execute("UPDATE caisses SET actif = 1 WHERE caisse_id = ?", (row["caisse_id"],))
        return row["caisse_id"]
    cid = caisse_id(merchant_id, online=True)
    conn.execute("INSERT INTO caisses (caisse_id, merchant_id, nom, type, rang, actif, created_at) VALUES (?,?,?,?,0,1,?)",
                 (cid, merchant_id, None, "en_ligne", datetime.now().strftime(DATE_FMT)))
    return cid


def assign_rows(conn: sqlite3.Connection, merchant_id: str, rows: list[dict]) -> None:
    """Complète `caisse_id` des transactions d'un commerçant avant insertion (simulation, historique de démonstration)."""
    ensure_default(conn, merchant_id)
    counters, online = active(conn, merchant_id)
    if online is None and any(r["payment_channel"] in ONLINE_CHANNELS for r in rows):
        online = ensure_online(conn, merchant_id)
    for r in rows:
        r["caisse_id"] = choose(r["transaction_id"], merchant_id, r["payment_channel"], r["transaction_status"],
                                str(r["transaction_date"]), counters, online)


def backfill(conn: sqlite3.Connection) -> int:
    """Ancienne base : crée les caisses par défaut et rattache chaque transaction sans caisse. Renvoie le nombre rattaché."""
    pending = conn.execute("SELECT DISTINCT merchant_id FROM transactions WHERE caisse_id IS NULL").fetchall()
    if not pending and conn.execute("SELECT COUNT(*) FROM caisses").fetchone()[0]:
        return 0
    counts = dict(conn.execute("SELECT merchant_id, COUNT(*) FROM transactions GROUP BY merchant_id").fetchall())
    online_m = {r[0] for r in conn.execute(
        f"SELECT DISTINCT merchant_id FROM transactions WHERE payment_channel IN ({','.join('?' * len(ONLINE_CHANNELS))})",
        sorted(ONLINE_CHANNELS))}
    merchants = [r[0] for r in conn.execute("SELECT merchant_id FROM merchants")]
    have = {r[0] for r in conn.execute("SELECT DISTINCT merchant_id FROM caisses")}
    now = datetime.now().strftime(DATE_FMT)
    plan = [c for c in plan_for_dataset([m for m in merchants if m not in have], counts, online_m)]
    conn.executemany("INSERT OR IGNORE INTO caisses (caisse_id, merchant_id, nom, type, rang, actif, created_at) VALUES (?,?,?,?,?,1,?)",
                     [(c["caisse_id"], c["merchant_id"], c["nom"], c["type"], c["rang"], now) for c in plan])
    total = 0
    for (mid,) in pending:
        ensure_default(conn, mid)
        counters, online = active(conn, mid)
        rows = conn.execute("SELECT transaction_id, payment_channel, transaction_status, transaction_date FROM transactions "
                            "WHERE merchant_id = ? AND caisse_id IS NULL", (mid,)).fetchall()
        if online is None and any(r["payment_channel"] in ONLINE_CHANNELS for r in rows):
            online = ensure_online(conn, mid)
        updates = [(choose(r["transaction_id"], mid, r["payment_channel"], r["transaction_status"], r["transaction_date"],
                           counters, online), r["transaction_id"]) for r in rows]
        conn.executemany("UPDATE transactions SET caisse_id = ? WHERE transaction_id = ?", updates)
        total += len(updates)
    return total
