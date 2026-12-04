"""Cinq commerçants de démonstration pour le score de crédit, ajoutés à la base (comptes validés, mot de passe de démo).

Les 30 commerçants du jeu FINOVIA sont presque tous en bonne santé : leur score est favorable. Ces cinq fiches,
générées avec le même générateur que le jeu d'entraînement, montrent les autres situations et les garde-fous :
- MER-7301 Électroménager Bab Ezzouar : auto-transactions récentes (montants ronds, la nuit) → « à vérifier » ;
- MER-7302 Bazar Les Arcades : activité en déclin et rejets en hausse → défavorable ;
- MER-7303 Épicerie du Port : ouverte depuis début octobre → score provisoire (démarrage à froid) ;
- MER-7304 Agence Sahara Voyages : beaucoup de paiements rejetés → à étudier ;
- MER-7305 Optique Lumière : en croissance régulière → favorable.
Ils ne sont jamais dans le jeu d'entraînement du modèle."""
from __future__ import annotations

import sqlite3
from datetime import date

import numpy as np
import pandas as pd

from .. import caisses as caisses_mod
from .. import config
from ..db import DATE_FMT, ID_LOCK, next_transaction_ids
from ..security import hash_password
from ..synth import CHANNELS, load_calibration
from .generate import FRAUD_AMOUNTS, _Calendar, merchant_transactions

DEMO = [
    # identifiant, enseigne, catégorie, ville, gérant, profil, graine, objectif mensuel
    ("MER-7301", "Électroménager Bab Ezzouar", "Electronics & Tech", "Alger", "Sofiane Brahimi", "stable", 7301, 1_400_000),
    ("MER-7302", "Bazar Les Arcades", "Retail & Apparel", "Oran", "Hakim Benali", "declin", 7302, 1_800_000),
    ("MER-7303", "Épicerie du Port", "Groceries & Supermarkets", "Annaba", "Amina Djellal", "croissance", 7303, 1_500_000),
    ("MER-7304", "Agence Sahara Voyages", "Travel & Hospitality", "Ghardaïa", "Mourad Taleb", "rejets", 7304, 900_000),
    ("MER-7305", "Optique Lumière", "Healthcare & Pharmacy", "Constantine", "Selma Bouzidi", "croissance", 7305, 2_000_000),
]
DEMO_IDS = {d[0] for d in DEMO}
COLD_START = date(2026, 10, 6)          # ouverture de l'Épicerie du Port
BURSTS = (date(2026, 10, 20), date(2026, 11, 22))  # auto-transactions de l'Électroménager


def _bursts(rng: np.random.Generator, mid: str, cat: str) -> pd.DataFrame:
    days = pd.date_range(BURSTS[0], BURSTS[1], freq="D")
    days = days[rng.random(len(days)) < 0.55]
    sizes = rng.integers(5, 16, len(days))
    n = int(sizes.sum())
    when = np.repeat(days.values, sizes)
    hours = rng.choice([21, 22, 23, 0, 1, 2, 3], n)
    return pd.DataFrame({
        "merchant_id": mid,
        "transaction_date": pd.to_datetime(when) + pd.to_timedelta(hours, "h") + pd.to_timedelta(rng.integers(0, 60, n), "m"),
        "amount": rng.choice(FRAUD_AMOUNTS, n),
        "payment_channel": rng.choice(np.array(CHANNELS)[[0, 2]], n, p=[0.6, 0.4]),
        "transaction_status": rng.choice(["Accepted", "Cancelled", "Refunded"], n, p=[0.88, 0.04, 0.08]),
        "merchant_category": cat,
    })


def build() -> tuple[list[dict], pd.DataFrame]:
    calib = load_calibration(config.CALIBRATION_JSON)
    cal = _Calendar()
    merchants, frames = [], []
    for mid, name, cat, city, owner, profile, seed, goal in DEMO:
        rng = np.random.default_rng(seed)
        tx, _ = merchant_transactions(rng, mid, profile, cat, calib, cal, realism=False)
        if mid == "MER-7301":
            tx = pd.concat([tx[tx["transaction_date"].dt.date >= date(2026, 5, 1)].sample(frac=0.55, random_state=seed),
                            _bursts(rng, mid, cat)], ignore_index=True)
        if mid == "MER-7303":
            tx = tx[tx["transaction_date"].dt.date >= COLD_START]
        frames.append(tx)
        first = tx["transaction_date"].min() if len(tx) else pd.Timestamp(COLD_START)
        merchants.append({"merchant_id": mid, "business_name": name, "category": cat, "city": city, "owner_name": owner,
                          "monthly_goal": goal, "created_at": (first.normalize() - pd.Timedelta(days=1) + pd.Timedelta(hours=9)).strftime(DATE_FMT)})
    out = pd.concat(frames, ignore_index=True).sort_values(["transaction_date", "merchant_id"], kind="mergesort").reset_index(drop=True)
    return merchants, out


def ensure(conn: sqlite3.Connection) -> int:
    """Ajoute les commerçants de démonstration absents de la base. Renvoie le nombre de transactions ajoutées."""
    have = {r[0] for r in conn.execute(f"SELECT merchant_id FROM merchants WHERE merchant_id IN ({','.join('?' * len(DEMO_IDS))})",
                                       sorted(DEMO_IDS))}
    if have == DEMO_IDS:
        return 0
    merchants, tx = build()
    merchants = [m for m in merchants if m["merchant_id"] not in have]
    keep = {m["merchant_id"] for m in merchants}
    tx = tx[tx["merchant_id"].isin(keep)]
    pwd = hash_password(config.DEMO_PASSWORD)
    for m in merchants:
        n = m["merchant_id"][4:]
        conn.execute(
            """INSERT INTO merchants (merchant_id, business_name, category, city, address, phone, email, password_hash, monthly_goal,
                                      created_at, owner_name, consent_at, consent_version)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (m["merchant_id"], m["business_name"], m["category"], m["city"], f"12, boulevard principal, {m['city']}",
             f"05{n}{n[:2]}00", f"mer{n}@merchantpay.test", pwd, m["monthly_goal"], m["created_at"], m["owner_name"],
             m["created_at"], config.CONSENT_VERSION))
    with ID_LOCK:
        ids = next_transaction_ids(conn, len(tx))
        conn.executemany(
            """INSERT INTO transactions (transaction_id, merchant_id, transaction_date, amount, payment_channel, transaction_status,
                                         merchant_category, source, caisse_id) VALUES (?,?,?,?,?,?,?,'enrichi',NULL)""",
            [(i, r.merchant_id, r.transaction_date.strftime(DATE_FMT), float(r.amount), r.payment_channel, r.transaction_status,
              r.merchant_category) for i, r in zip(ids, tx.itertuples(index=False))])
    caisses_mod.backfill(conn)
    conn.commit()
    print(f"Merchant Pay : {len(merchants)} commerçants de démonstration du score de crédit ajoutés ({len(tx)} transactions)", flush=True)
    return len(tx)

