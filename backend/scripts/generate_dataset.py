"""Construit le jeu de données de travail de Merchant Pay.

Entrée  : data/payment_transactions_dataset_officiel.xlsx (jeu fourni par FINOVIA, inchangé)
Sorties : data/merchant_pay_transactions.csv / .xlsx  (150 lignes officielles + historique enrichi)
          data/merchant_pay_merchants.csv              (fiche de chaque commerçant)
          data/calibration.json                        (paramètres estimés sur le jeu officiel)

Usage : python scripts/generate_dataset.py   (depuis le dossier backend/)
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.caisses import ONLINE_CHANNELS, choose, plan_for_dataset  # noqa: E402
from app.synth import (  # noqa: E402
    MerchantProfile, assign_ids, calibrate, generate_history,
)

DATA = ROOT / "data"
OFFICIAL = DATA / "payment_transactions_dataset_officiel.xlsx"
START, END = date(2026, 5, 1), date(2026, 11, 22)
SEED = 2026
DEMO_MERCHANT = "MER-2535"
INACTIVE_MERCHANT = "MER-4657"

NAMES = {
    "Food & Dining": [
        ("Restaurant Le Djurdjura", "Tizi Ouzou"), ("Café des Remparts", "Béjaïa"),
        ("Pizzeria La Corniche", "Oran"), ("Grill Les Oliviers", "Blida"),
        ("Snack El Medina", "Constantine"), ("Pâtisserie Tassili", "Alger"),
        ("Restaurant Le Hoggar", "Sétif"), ("Café des Sources", "Bouira"),
    ],
    "Retail & Apparel": [
        ("Boutique Zinat", "Alger"), ("Mode Taddart", "Tizi Ouzou"),
        ("Chaussures El Wafa", "Oran"), ("Boutique Nour", "Annaba"),
        ("Prêt-à-porter Yasmine", "Constantine"), ("Maroquinerie Tamazgha", "Béjaïa"),
        ("Atelier Lalla Fatma", "Tlemcen"), ("Kids Mode Mitidja", "Blida"),
        ("Boutique Sidi Fredj", "Alger"),
    ],
    "Groceries & Supermarkets": [
        ("Supérette El Baraka", "Tizi Ouzou"), ("Supermarché Les Palmiers", "Alger"),
        ("Alimentation Générale Amel", "Sétif"), ("Supérette Ennour", "Batna"),
    ],
    "Healthcare & Pharmacy": [("Pharmacie Ibn Sina", "Alger"), ("Pharmacie El Chifa", "Oran")],
    "Travel & Hospitality": [
        ("Agence Horizon Évasion", "Alger"), ("Résidence Bleu Marine", "Béjaïa"),
        ("Agence Rihla Tours", "Constantine"), ("Gîte Les Cèdres", "Tizi Ouzou"),
    ],
    "Digital Services & Telecom": [("Cyber Espace Net", "Boumerdès"), ("Multiservices Flexy Pro", "Oran")],
    "Electronics & Tech": [("Tech Zone", "Sétif")],
}


def mode_first(s: pd.Series) -> str:
    vc = s.value_counts()
    top = set(vc[vc == vc.max()].index)
    return next(v for v in s if v in top)


def daterange(a: date, b: date):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


def demo_metrics(rows: list[dict], official_rows: pd.DataFrame) -> dict:
    """Indicateurs du scénario de démo, pour vérifier qu'il reste lisible malgré l'aléa."""
    df = pd.concat([pd.DataFrame(rows), official_rows], ignore_index=True)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    asof = pd.Timestamp(END) + pd.Timedelta(hours=23, minutes=59)
    acc = df[df.transaction_status == "Accepted"]
    last7 = acc[acc.transaction_date > asof - pd.Timedelta(days=7)].amount.sum()
    prev7 = acc[(acc.transaction_date > asof - pd.Timedelta(days=14)) & (acc.transaction_date <= asof - pd.Timedelta(days=7))].amount.sum()
    win = df[df.transaction_date > asof - pd.Timedelta(days=7)]
    base = df[(df.transaction_date > asof - pd.Timedelta(days=35)) & (df.transaction_date <= asof - pd.Timedelta(days=7))]
    oct_acc = acc[acc.transaction_date.dt.month == 10].sort_values("transaction_date")
    goal = float(np.floor(oct_acc.amount.sum() * 0.93 / 50_000) * 50_000)
    reached = oct_acc[oct_acc.amount.cumsum() >= goal].transaction_date.min()
    nov = acc[acc.transaction_date.dt.month == 11]
    daily14 = acc[acc.transaction_date > asof - pd.Timedelta(days=14)].amount.sum() / 14
    projection = nov.amount.sum() + 8 * daily14
    return {
        "drop": (last7 - prev7) / prev7 if prev7 else 0.0,
        "rej_up": (win.transaction_status == "Declined").mean() - (base.transaction_status == "Declined").mean(),
        "reached_day": reached.day if pd.notna(reached) else 99,
        "proj_ratio": projection / goal if goal else 0.0,
    }


def pick_demo_seed(profile, official_rows: pd.DataFrame, calib: dict) -> int:
    """Choisit une graine où le bruit aléatoire ne masque pas le scénario scripté."""
    for k in range(1, 200):
        rows = generate_history(np.random.default_rng(SEED + k), profile, START, END, calib)
        m = demo_metrics(rows, official_rows)
        if -0.35 <= m["drop"] <= -0.22 and m["rej_up"] >= 0.12 and 24 <= m["reached_day"] <= 30 \
                and 0.75 <= m["proj_ratio"] <= 0.92:
            print(f"Graine du scénario de démo : {SEED + k} -> " + ", ".join(f"{a}={b:.2f}" for a, b in m.items()))
            return SEED + k
    raise RuntimeError("Aucune graine ne satisfait le scénario de démo")


def main() -> None:
    off = pd.read_excel(OFFICIAL, sheet_name="Transactions")
    calib = calibrate(off)
    (DATA / "calibration.json").write_text(json.dumps(calib, indent=2, ensure_ascii=False), encoding="utf-8")

    rng = np.random.default_rng(SEED)
    merchants = (off.sort_values("transaction_date").groupby("merchant_id")
                 .agg(category=("merchant_category", mode_first)).reset_index())
    # Le commerçant de démo reçoit le premier nom de sa catégorie, les autres suivent
    queues = {c: list(v) for c, v in NAMES.items()}
    demo_cat = merchants.set_index("merchant_id").category.get(DEMO_MERCHANT)
    names = {DEMO_MERCHANT: queues[demo_cat].pop(0)} if demo_cat else {}
    rows_m, profiles = [], []
    for _, m in merchants.sort_values("merchant_id").iterrows():
        cat = m.category
        name, city = names.get(m.merchant_id) or queues[cat].pop(0)
        size = float(np.exp(rng.normal(0, 0.3)))
        basket = float(np.exp(rng.normal(0, 0.15)))
        p = MerchantProfile(m.merchant_id, cat, size=size, basket=basket)
        if m.merchant_id == DEMO_MERCHANT:
            p.size, p.basket, p.noise_shape, p.sigma_scale = 1.25, 1.1, 30.0, 0.7
            for d in daterange(date(2026, 8, 17), date(2026, 8, 22)):
                p.day_multiplier[d] = 0.0            # fermeture : congé annuel (6 jours)
            for d in daterange(date(2026, 10, 1), date(2026, 10, 31)):
                p.day_multiplier[d] = 1.08           # bon mois d'octobre
            spike = {
                "E-commerce (CIB / Edahabia)": {"Accepted": 0.45, "Declined": 0.50, "Cancelled": 0.04, "Refunded": 0.01},
                "TPE / POS Terminal": {"Accepted": 0.74, "Declined": 0.22, "Cancelled": 0.03, "Refunded": 0.01},
                "Mobile App": {"Accepted": 0.76, "Declined": 0.20, "Cancelled": 0.03, "Refunded": 0.01},
                "Contactless / NFC": {"Accepted": 0.81, "Declined": 0.15, "Cancelled": 0.03, "Refunded": 0.01},
                "Bank Transfer / Virement": {"Accepted": 0.76, "Declined": 0.20, "Cancelled": 0.03, "Refunded": 0.01},
            }
            for d in daterange(date(2026, 11, 16), END):
                p.day_multiplier[d] = 0.80           # baisse de la dernière semaine
                p.status_override[d] = spike         # hausse des rejets
        if m.merchant_id == INACTIVE_MERCHANT:
            for d in daterange(date(2026, 11, 16), END):
                p.day_multiplier[d] = 0.0            # plus aucune vente depuis le 16/11
        profiles.append(p)
        rows_m.append({
            "merchant_id": m.merchant_id, "business_name": name, "category": cat, "city": city,
            "address": f"{int(rng.integers(1, 120))}, rue principale, {city}",
            "phone": f"0{int(rng.choice([5, 6, 7]))}{int(rng.integers(10_000_000, 99_999_999))}",
            "email": f"{m.merchant_id.lower().replace('-', '')}@merchantpay.test",
        })

    enriched = []
    demo_seed = pick_demo_seed(next(p for p in profiles if p.merchant_id == DEMO_MERCHANT),
                               off[off.merchant_id == DEMO_MERCHANT], calib)
    for p in profiles:
        # Générateur dédié au commerçant de démo : ses réglages n'affectent pas les autres
        r = np.random.default_rng(demo_seed) if p.merchant_id == DEMO_MERCHANT else rng
        enriched.extend(generate_history(r, p, START, END, calib))
    # Une commande traiteur exceptionnelle : anomalie positive pour la démo
    enriched.append({
        "transaction_date": datetime(2026, 10, 15, 13, 20), "merchant_id": DEMO_MERCHANT,
        "amount": 185_000.0, "payment_channel": "Bank Transfer / Virement",
        "transaction_status": "Accepted", "merchant_category": "Food & Dining", "source": "enrichi",
    })
    enriched.sort(key=lambda r: r["transaction_date"])
    # Identifiants au format du jeu officiel (TXN- + 8 chiffres), à la suite des 150 transactions officielles
    first_free = int(off.transaction_id.str[4:].astype(int).max()) + 1
    assign_ids(enriched, "TXN-", start_seq=first_free)
    enr = pd.DataFrame(enriched)

    cat_map = dict(zip(merchants.merchant_id, merchants.category))
    official = off.copy()
    official["merchant_category_original"] = official["merchant_category"]
    official["merchant_category"] = official["merchant_id"].map(cat_map)
    official["source"] = "officiel"
    enr["merchant_category_original"] = ""
    cols = ["transaction_id", "merchant_id", "transaction_date", "amount", "payment_channel",
            "transaction_status", "merchant_category", "source", "merchant_category_original"]
    tx = pd.concat([official[cols], enr[cols]], ignore_index=True).sort_values("transaction_date")
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"]).dt.strftime("%Y-%m-%d %H:%M:%S")

    # Objectif mensuel = 105 % de la moyenne encaissée d'août à octobre (arrondi à 10 000 DA)
    acc = tx[tx.transaction_status == "Accepted"].copy()
    acc["month"] = acc.transaction_date.str[:7]
    monthly = acc.groupby(["merchant_id", "month"]).amount.sum().unstack(fill_value=0)
    goals = (monthly[["2026-08", "2026-09", "2026-10"]].mean(axis=1) * 1.05 / 10_000).round() * 10_000
    mdf = pd.DataFrame(rows_m)
    mdf["monthly_goal"] = mdf.merchant_id.map(goals).fillna(100_000)
    if DEMO_MERCHANT in monthly.index:
        oct_total = monthly.loc[DEMO_MERCHANT, "2026-10"]
        mdf.loc[mdf.merchant_id == DEMO_MERCHANT, "monthly_goal"] = float(np.floor(oct_total * 0.93 / 50_000) * 50_000)

    # Caisses : une ou deux caisses de comptoir selon la fréquentation, plus la vente en ligne si besoin
    counts = tx.merchant_id.value_counts().to_dict()
    online_m = set(tx[tx.payment_channel.isin(ONLINE_CHANNELS)].merchant_id)
    plan = plan_for_dataset(list(mdf.merchant_id), counts, online_m)
    cdf = pd.DataFrame(plan)
    by_m = {mid: ([c["caisse_id"] for c in plan if c["merchant_id"] == mid and c["type"] == "comptoir"],
                  next((c["caisse_id"] for c in plan if c["merchant_id"] == mid and c["type"] == "en_ligne"), None))
            for mid in mdf.merchant_id}
    tx["caisse_id"] = [choose(t.transaction_id, t.merchant_id, t.payment_channel, t.transaction_status, t.transaction_date,
                              *by_m[t.merchant_id]) for t in tx.itertuples()]
    cols_out = ["transaction_id", "merchant_id", "transaction_date", "amount", "payment_channel", "transaction_status",
                "merchant_category", "source", "caisse_id", "merchant_category_original"]
    tx = tx[cols_out]

    tx.to_csv(DATA / "merchant_pay_transactions.csv", index=False, encoding="utf-8")
    cdf[["caisse_id", "merchant_id", "nom", "type", "rang"]].to_csv(DATA / "merchant_pay_caisses.csv", index=False, encoding="utf-8")
    mdf.to_csv(DATA / "merchant_pay_merchants.csv", index=False, encoding="utf-8")
    with pd.ExcelWriter(DATA / "merchant_pay_transactions.xlsx") as xw:
        tx.drop(columns=["merchant_category_original"]).to_excel(xw, sheet_name="Transactions", index=False)
        mdf.to_excel(xw, sheet_name="Commerçants", index=False)
        cdf[["caisse_id", "merchant_id", "type", "rang"]].to_excel(xw, sheet_name="Caisses", index=False)
        pd.DataFrame([
            ["source", "officiel = ligne du jeu FINOVIA ; enrichi = historique fictif généré ; simulé = injecté depuis l'application"],
            ["merchant_category", "Catégorie majoritaire du commerçant (le jeu officiel change de catégorie d'une transaction à l'autre)"],
            ["transaction_id", "Format du jeu officiel (TXN- + 8 chiffres) : TXN-20260001 à TXN-20260150 = officiel, la suite = enrichi"],
            ["caisse_id", "Caisse du commerçant : -C1, -C2 = comptoirs équipés d'un TPE ; -WEB = vente en ligne (e-commerce, virement)"],
            ["transaction_status", "Accepted = encaissée ; Declined = rejetée ; Cancelled = annulée avant règlement ; Refunded = acceptée puis remboursée"],
            ["Période", f"{START} → {END}"],
            ["Graine aléatoire", str(SEED)],
        ], columns=["Champ / paramètre", "Description"]).to_excel(xw, sheet_name="Notes", index=False)
    print(f"Transactions : {len(tx):,} (officielles : {len(official)}, enrichies : {len(enr):,})")
    print(f"Commerçants  : {len(mdf)}")


if __name__ == "__main__":
    main()
