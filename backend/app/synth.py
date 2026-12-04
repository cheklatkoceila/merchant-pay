"""Générateur de transactions fictives pour Merchant Pay.

Le jeu officiel FINOVIA ne contient que 150 transactions pour 30 commerçants
(environ 5 par commerçant sur 6 mois). Le cahier des charges autorise à
l'enrichir avec des informations fictives : ce module produit un historique
synthétique au même format, calibré sur le jeu officiel.

- Taux de statut par canal et montants par catégorie : calculés sur le jeu
  officiel, puis lissés vers une moyenne (« shrinkage ») car calculés sur de
  petits effectifs (8 à 49 transactions).
- Volumes, horaires, saisonnalité et mix des canaux : hypothèses de travail
  documentées ci-dessous (le jeu officiel est trop clairsemé pour les estimer).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

CHANNELS = [
    "TPE / POS Terminal",
    "E-commerce (CIB / Edahabia)",
    "Mobile App",
    "Contactless / NFC",
    "Bank Transfer / Virement",
]
STATUSES = ["Accepted", "Declined", "Cancelled", "Refunded"]
CATEGORIES = [
    "Food & Dining",
    "Retail & Apparel",
    "Groceries & Supermarkets",
    "Healthcare & Pharmacy",
    "Travel & Hospitality",
    "Digital Services & Telecom",
    "Electronics & Tech",
]

# --- Hypothèses de volume (transactions par jour pour un commerçant « moyen ») ---
BASE_DAILY = {
    "Groceries & Supermarkets": 18.0,
    "Food & Dining": 10.0,
    "Healthcare & Pharmacy": 10.0,
    "Retail & Apparel": 6.0,
    "Digital Services & Telecom": 7.0,
    "Electronics & Tech": 3.0,
    "Travel & Hospitality": 2.0,
}

# --- Mix des canaux par catégorie (ordre de CHANNELS) ---
CHANNEL_MIX = {
    "Groceries & Supermarkets": [0.55, 0.10, 0.18, 0.15, 0.02],
    "Food & Dining": [0.50, 0.13, 0.20, 0.15, 0.02],
    "Healthcare & Pharmacy": [0.60, 0.08, 0.15, 0.15, 0.02],
    "Retail & Apparel": [0.45, 0.25, 0.15, 0.12, 0.03],
    "Electronics & Tech": [0.35, 0.40, 0.10, 0.05, 0.10],
    "Travel & Hospitality": [0.20, 0.52, 0.15, 0.03, 0.10],
    "Digital Services & Telecom": [0.08, 0.50, 0.35, 0.02, 0.05],
}

# --- Jour de semaine (lundi=0 ... dimanche=6). Week-end algérien : vendredi + samedi ---
WEEKDAY_DEFAULT = [0.95, 0.95, 1.00, 1.20, 0.60, 0.90, 1.00]
WEEKDAY = {
    "Food & Dining": [0.90, 0.90, 1.00, 1.30, 0.80, 1.10, 0.95],
    "Travel & Hospitality": [1.05, 1.05, 1.05, 1.10, 0.70, 0.85, 1.10],
    "Digital Services & Telecom": [1.00, 1.00, 1.00, 1.10, 0.85, 0.95, 1.00],
}

# --- Saisonnalité mensuelle (mai=5 ... novembre=11) ---
MONTHLY_DEFAULT = {5: 1.0, 6: 1.0, 7: 1.0, 8: 1.0, 9: 1.0, 10: 1.0, 11: 1.0, 12: 1.0}
MONTHLY = {
    "Travel & Hospitality": {5: 0.9, 6: 1.1, 7: 1.5, 8: 1.6, 9: 1.0, 10: 0.8, 11: 0.7, 12: 0.9},
    "Retail & Apparel": {5: 1.15, 6: 0.9, 7: 0.9, 8: 1.0, 9: 1.3, 10: 1.0, 11: 1.0, 12: 1.1},
    "Electronics & Tech": {5: 1.0, 6: 0.95, 7: 0.95, 8: 1.0, 9: 1.3, 10: 1.0, 11: 1.1, 12: 1.1},
    "Groceries & Supermarkets": {5: 1.1, 6: 1.0, 7: 1.0, 8: 0.95, 9: 1.0, 10: 1.0, 11: 1.0, 12: 1.0},
    "Food & Dining": {5: 1.0, 6: 1.0, 7: 1.1, 8: 1.15, 9: 1.0, 10: 1.0, 11: 1.0, 12: 1.0},
    "Healthcare & Pharmacy": {5: 1.0, 6: 0.95, 7: 0.95, 8: 0.95, 9: 1.0, 10: 1.05, 11: 1.1, 12: 1.15},
}

# --- Jours fériés 2026 (dates approximatives pour les fêtes religieuses) ---
HOLIDAYS = {
    date(2026, 5, 27): 0.35,  # Aïd el-Adha
    date(2026, 5, 28): 0.50,
    date(2026, 6, 16): 0.70,  # Awal Moharram
    date(2026, 7, 5): 0.50,   # Fête de l'Indépendance
    date(2026, 8, 26): 0.70,  # Mawlid Ennabaoui
    date(2026, 11, 1): 0.50,  # Anniversaire de la Révolution
}
PRE_EID = (date(2026, 5, 20), date(2026, 5, 26))
PRE_EID_BOOST = {"Groceries & Supermarkets": 1.4, "Retail & Apparel": 1.3, "Food & Dining": 1.1}

MONTHLY_TREND = 0.02  # +2 % par mois : adoption progressive du paiement électronique


def _profile(open_h: int, close_h: int, peaks: dict[int, float], night: float = 0.02) -> np.ndarray:
    w = np.full(24, night)
    w[open_h:close_h] = 1.0
    for h, v in peaks.items():
        w[h] += v
    return w / w.sum()


HOURLY = {
    "Groceries & Supermarkets": _profile(8, 22, {11: 0.5, 17: 0.8, 18: 1.0, 19: 0.8}),
    "Food & Dining": _profile(7, 23, {8: 0.5, 12: 1.6, 13: 1.4, 19: 1.2, 20: 1.5, 21: 1.0}),
    "Healthcare & Pharmacy": _profile(8, 22, {10: 0.5, 11: 0.5, 17: 0.6, 18: 0.6}, night=0.05),
    "Retail & Apparel": _profile(9, 20, {11: 0.4, 15: 0.8, 16: 1.0, 17: 1.0, 18: 0.7}),
    "Electronics & Tech": _profile(9, 19, {11: 0.4, 16: 0.6, 17: 0.6}),
    "Travel & Hospitality": _profile(8, 22, {10: 0.6, 11: 0.6, 14: 0.4, 20: 0.3}, night=0.08),
    "Digital Services & Telecom": _profile(8, 24, {20: 0.8, 21: 1.0, 22: 0.6}, night=0.25),
}

PRIOR_STATUS = {"Accepted": 0.88, "Declined": 0.06, "Cancelled": 0.04, "Refunded": 0.02}
SHRINK_STATUS = 50.0
SHRINK_AMOUNT = 15.0
MIN_AMOUNT, MAX_AMOUNT = 500.0, 600_000.0


def calibrate(official: pd.DataFrame) -> dict:
    """Calcule les taux de statut par canal et les paramètres de montant par catégorie."""
    status = {}
    for ch in CHANNELS:
        sub = official[official.payment_channel == ch]
        n = len(sub)
        counts = sub.transaction_status.value_counts()
        status[ch] = {
            s: round((counts.get(s, 0) + SHRINK_STATUS * PRIOR_STATUS[s]) / (n + SHRINK_STATUS), 4)
            for s in STATUSES
        }
        status[ch]["_n"] = int(n)
    logs = np.log(official.amount.clip(lower=1))
    g_mu, g_var = float(logs.mean()), float(logs.var())
    amounts = {}
    for cat in CATEGORIES:
        sub = np.log(official.loc[official.merchant_category == cat, "amount"])
        n = len(sub)
        mu = (n * (sub.mean() if n else 0) + SHRINK_AMOUNT * g_mu) / (n + SHRINK_AMOUNT)
        var = (n * (sub.var() if n > 1 else 0) + SHRINK_AMOUNT * g_var) / (n + SHRINK_AMOUNT)
        amounts[cat] = {"mu": round(float(mu), 4), "sigma": round(math.sqrt(var), 4), "_n": int(n)}
    return {"status_by_channel": status, "amount_lognormal": amounts,
            "prior_status": PRIOR_STATUS, "shrinkage": {"status": SHRINK_STATUS, "amount": SHRINK_AMOUNT}}


def load_calibration(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    # Valeurs par défaut (si le fichier de calibration est absent)
    return {
        "status_by_channel": {ch: dict(PRIOR_STATUS) for ch in CHANNELS},
        "amount_lognormal": {c: {"mu": 9.05, "sigma": 0.95} for c in CATEGORIES},
    }


@dataclass
class MerchantProfile:
    merchant_id: str
    category: str
    size: float = 1.0           # multiplicateur de volume
    basket: float = 1.0         # multiplicateur de panier moyen
    noise_shape: float = 8.0    # variabilité journalière (plus grand = plus régulier)
    sigma_scale: float = 1.0    # dispersion des montants (1 = celle du jeu officiel)
    day_multiplier: dict = field(default_factory=dict)        # date -> multiplicateur de volume
    status_override: dict = field(default_factory=dict)       # date -> {canal: {statut: proba}}


def _channel_probs(category: str, months_elapsed: float) -> np.ndarray:
    mix = np.array(CHANNEL_MIX[category], dtype=float)
    shift = min(months_elapsed, 12)
    mix[2] += 0.006 * shift   # Mobile App
    mix[3] += 0.003 * shift   # Contactless / NFC
    mix[0] = max(mix[0] - 0.009 * shift, 0.05)
    return mix / mix.sum()


def generate_history(
    rng: np.random.Generator,
    profile: MerchantProfile,
    start: date,
    end: date,
    calib: dict,
    id_prefix: str = "TXN-",
    source: str = "enrichi",
) -> list[dict]:
    """Génère les transactions d'un commerçant entre start et end (inclus)."""
    cat = profile.category
    weekday = WEEKDAY.get(cat, WEEKDAY_DEFAULT)
    monthly = MONTHLY.get(cat, MONTHLY_DEFAULT)
    hourly = HOURLY[cat]
    hourly_friday = hourly.copy()
    hourly_friday[12:14] *= 0.2  # prière du vendredi
    hourly_friday /= hourly_friday.sum()
    amt = calib["amount_lognormal"][cat]
    rows: list[dict] = []
    d = start
    while d <= end:
        months_elapsed = (d - date(2026, 5, 1)).days / 30.4
        lam = BASE_DAILY[cat] * profile.size
        lam *= weekday[d.weekday()] * monthly.get(d.month, 1.0)
        lam *= HOLIDAYS.get(d, 1.0)
        if PRE_EID[0] <= d <= PRE_EID[1]:
            lam *= PRE_EID_BOOST.get(cat, 1.0)
        lam *= (1 + MONTHLY_TREND) ** months_elapsed
        lam *= profile.day_multiplier.get(d, 1.0)
        lam *= rng.gamma(profile.noise_shape, 1 / profile.noise_shape)  # variabilité d'un jour à l'autre
        n = rng.poisson(lam) if lam > 0 else 0
        if n:
            ch_p = _channel_probs(cat, months_elapsed)
            hp = hourly_friday if d.weekday() == 4 else hourly
            hours = rng.choice(24, size=n, p=hp)
            minutes = rng.integers(0, 60, size=n)
            channels = rng.choice(len(CHANNELS), size=n, p=ch_p)
            amounts = np.exp(rng.normal(amt["mu"], amt["sigma"] * profile.sigma_scale, size=n)) * profile.basket
            amounts = np.clip(amounts, MIN_AMOUNT, MAX_AMOUNT)
            override = profile.status_override.get(d, {})
            for i in range(n):
                ch = CHANNELS[channels[i]]
                probs = override.get(ch) or calib["status_by_channel"][ch]
                p = np.array([probs[s] for s in STATUSES], dtype=float)
                status = STATUSES[rng.choice(4, p=p / p.sum())]
                ts = datetime(d.year, d.month, d.day, int(hours[i]), int(minutes[i]))
                rows.append({
                    "transaction_date": ts,
                    "merchant_id": profile.merchant_id,
                    "amount": round(float(amounts[i]), 2),
                    "payment_channel": ch,
                    "transaction_status": status,
                    "merchant_category": cat,
                    "source": source,
                })
        d += timedelta(days=1)
    rows.sort(key=lambda r: r["transaction_date"])
    return rows


def assign_ids(rows: list[dict], prefix: str, start_seq: int = 1) -> None:
    for i, r in enumerate(rows, start=start_seq):
        r["transaction_id"] = f"{prefix}{i:08d}"
