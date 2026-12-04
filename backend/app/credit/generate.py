"""Jeu de transactions synthétique pour entraîner le score de crédit : exactement les 7 colonnes du cahier des charges
(transaction_id, merchant_id, transaction_date, amount, payment_channel, transaction_status, merchant_category),
triées par date.

300 commerçants fictifs du 1er mai au 22 novembre 2026 (la période du jeu officiel), moitié profils réguliers,
moitié profils fragiles. Les montants, les statuts par canal, le mix des canaux, les horaires et le calendrier
algérien (Aïd el-Adha, rentrée, jours fériés, week-end vendredi-samedi) reprennent le générateur calibré sur le jeu
officiel FINOVIA (synth.py). Chaque profil a sa propre trajectoire :

- réguliers : stable, en croissance, saisonnier mais sain, nouveau commerçant qui démarre bien ;
- fragiles : en déclin, irrégulier (fermetures, trous de plusieurs jours), trop de rejets, nouveau qui peine,
  et « gonflement » : des auto-transactions à montants ronds, souvent la nuit, juste avant la date d'analyse,
  puis effondrement de l'activité (la fraude que le score doit déjouer).

Pour que le problème reste réaliste, le profil de départ ne donne pas mécaniquement l'étiquette : 15 % des réguliers
subissent un choc en octobre (travaux, panne, concurrent), 20 % des commerçants en déclin ou irréguliers se redressent,
30 % des commerçants à rejets règlent leur problème de terminal, et 20 % des réguliers ont un peu plus de rejets."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from .. import config
from ..synth import (BASE_DAILY, CHANNEL_MIX, CHANNELS, HOLIDAYS, HOURLY, MAX_AMOUNT, MIN_AMOUNT, MONTHLY,
                     MONTHLY_DEFAULT, MONTHLY_TREND, PRE_EID, PRE_EID_BOOST, STATUSES, WEEKDAY, WEEKDAY_DEFAULT,
                     load_calibration)

COLUMNS = ["transaction_id", "merchant_id", "transaction_date", "amount", "payment_channel", "transaction_status",
           "merchant_category"]
START, END = date(2026, 5, 1), date(2026, 11, 22)
OBS_END = date(2026, 9, 30)      # fin de la fenêtre d'observation (indicateurs du modèle)
PERF_START = date(2026, 10, 1)   # début de la fenêtre de performance (étiquette)
N_MERCHANTS = 300
SEED = 2026

CATEGORY_WEIGHTS = {
    "Food & Dining": 0.25, "Retail & Apparel": 0.20, "Groceries & Supermarkets": 0.18, "Healthcare & Pharmacy": 0.11,
    "Digital Services & Telecom": 0.10, "Travel & Hospitality": 0.09, "Electronics & Tech": 0.07,
}
REGULAR = [("stable", 0.55), ("croissance", 0.25), ("saisonnier", 0.10), ("nouveau_sain", 0.10)]
FRAGILE = [("declin", 0.35), ("irregulier", 0.25), ("rejets", 0.15), ("nouveau_fragile", 0.10), ("gonflement", 0.15)]
BASE_REJECT = 0.075  # taux de rejet moyen du jeu officiel, tous canaux confondus
RECHARGES = np.array([500, 1000, 1500, 2000, 2500, 3000, 5000], dtype=float)
DEPOSITS = np.array([5000, 10000, 15000, 20000, 30000, 50000], dtype=float)
ROUND_PRICES = np.array([1000, 1500, 2000, 2500, 3000, 5000], dtype=float)
FRAUD_AMOUNTS = np.array([5000, 10000, 15000, 20000, 25000, 30000, 50000], dtype=float)


def _split(n: int, mix: list[tuple[str, float]]) -> list[str]:
    counts = [int(round(n * w)) for _, w in mix]
    counts[0] += n - sum(counts)
    return [name for (name, _), c in zip(mix, counts) for _ in range(c)]


def _trajectory(rng: np.random.Generator, profile: str, n_days: int, perf_k: int) -> dict:
    """Multiplicateur de volume, probabilité de fermeture et taux de rejet visé, jour par jour."""
    t = np.linspace(0, 1, n_days)
    k = np.arange(n_days)
    m = np.ones(n_days)
    closed = np.full(n_days, rng.uniform(0.005, 0.03))
    reject = np.full(n_days, rng.uniform(0.05, 0.09))
    start_k, noise, refund, cancel, burst = 0, 8.0, rng.uniform(0.75, 1.1), rng.uniform(0.8, 1.15), False
    if profile == "croissance":
        m = 1 + rng.uniform(0.25, 0.7) * t
        reject[:] = rng.uniform(0.04, 0.08)
    elif profile == "saisonnier":
        m = 1 + rng.uniform(0.25, 0.4) * np.sin(2 * np.pi * (t * rng.uniform(0.8, 1.4) + rng.uniform(0, 1)))
    elif profile == "nouveau_sain":
        start_k = int(rng.integers(61, 112))            # premier jour entre début juillet et fin août
        m = np.where(k >= start_k, np.interp(k, [start_k, n_days - 1], [0.6, 1.15]), 0)
    elif profile == "declin":
        m = 1 - rng.uniform(0.5, 0.85) * t ** 1.3
        closed = np.interp(t, [0, 1], [0.02, rng.uniform(0.12, 0.25)])
        reject = np.interp(t, [0, 1], [rng.uniform(0.07, 0.10), rng.uniform(0.16, 0.28)])
        noise, cancel = 4.0, cancel * 1.2
    elif profile == "irregulier":
        walk = np.exp(np.cumsum(rng.normal(0, 0.05, n_days)))
        m = rng.uniform(0.5, 0.85) * walk / walk.mean()
        closed[:] = rng.uniform(0.25, 0.45)
        for _ in range(int(rng.integers(2, 5))):        # trous de 5 à 14 jours
            a = int(rng.integers(0, n_days - 15))
            closed[a:a + int(rng.integers(5, 15))] = 1.0
        reject[:] = rng.uniform(0.08, 0.16)
        noise = 2.0
    elif profile == "rejets":
        m = np.full(n_days, rng.uniform(0.7, 1.0))
        closed[:] = rng.uniform(0.02, 0.08)
        reject[:] = rng.uniform(0.18, 0.32)
        refund, noise = refund * 1.5, 5.0
    elif profile == "nouveau_fragile":
        start_k = int(rng.integers(92, 148))            # premier jour entre début août et fin septembre
        m = np.where(k >= start_k, rng.uniform(0.3, 0.6) * np.interp(k, [start_k, n_days - 1], [1.0, rng.uniform(0.5, 1.0)]), 0)
        closed[:] = rng.uniform(0.2, 0.35)
        reject[:] = rng.uniform(0.10, 0.20)
        noise = 3.0
    elif profile == "gonflement":
        m = np.where(k < perf_k, rng.uniform(0.45, 0.7), rng.uniform(0.15, 0.35))
        closed = np.where(k < perf_k, 0.05, 0.30)
        reject = np.where(k < perf_k, rng.uniform(0.07, 0.11), rng.uniform(0.15, 0.25))
        noise, burst = 4.0, True
    return {"m": m, "closed": closed, "reject": reject, "start_k": start_k, "noise": noise, "refund": refund,
            "cancel": cancel, "burst": burst}


def _shock(rng: np.random.Generator, tr: dict, perf_k: int, n_days: int) -> None:
    """Accident d'un commerçant régulier en octobre (travaux, panne, concurrent)."""
    a = int(rng.integers(perf_k, perf_k + 25))
    tr["m"][a:] *= rng.uniform(0.4, 0.65)
    tr["reject"][a:] += rng.uniform(0.04, 0.10)
    tr["closed"][a:] += rng.uniform(0.05, 0.15)


def _fix_declines(rng: np.random.Generator, tr: dict, perf_k: int) -> None:
    """Commerçant qui règle son problème de rejets (terminal changé, plafonds revus) début octobre."""
    a = int(rng.integers(perf_k, perf_k + 12))
    tr["reject"][a:] = rng.uniform(0.05, 0.08)


def _recover(rng: np.random.Generator, tr: dict, perf_k: int) -> None:
    """Commerçant en déclin ou irrégulier qui se redresse à partir d'octobre."""
    level = tr["m"][perf_k - 1]
    tr["m"][perf_k:] = level * rng.uniform(1.4, 1.9)
    tr["reject"][perf_k:] = rng.uniform(0.06, 0.09)
    tr["closed"][perf_k:] = 0.02


def _status_matrix(calib: dict, reject: float, refund: float, cancel: float) -> np.ndarray:
    """Probabilités des 4 statuts pour chaque canal (ordre de CHANNELS) avec le taux de rejet du commerçant."""
    out = []
    for ch in CHANNELS:
        p = calib["status_by_channel"][ch]
        dec = min(p["Declined"] * reject / BASE_REJECT, 0.55)
        can, ref = p["Cancelled"] * cancel, p["Refunded"] * refund
        out.append([max(1 - dec - can - ref, 0.3), dec, can, ref])
    a = np.array(out)
    return a / a.sum(1, keepdims=True)


class _Calendar:
    """Jours de la période et multiplicateurs communs à tous les commerçants."""

    def __init__(self) -> None:
        self.days = [START + timedelta(days=i) for i in range((END - START).days + 1)]
        self.n = len(self.days)
        self.perf_k = (PERF_START - START).days
        self.months = np.array([(d - START).days / 30.4 for d in self.days])
        self.wd = np.array([d.weekday() for d in self.days])


def merchant_transactions(rng: np.random.Generator, mid: str, profile: str, cat: str, calib: dict, cal: _Calendar,
                          realism: bool = True) -> tuple[pd.DataFrame, dict]:
    """Transactions d'un commerçant fictif (7 colonnes, sans identifiant) et sa fiche de génération."""
    family = "regulier" if profile in dict(REGULAR) else "fragile"
    days, n_days, perf_k, months, wd = cal.days, cal.n, cal.perf_k, cal.months, cal.wd
    size = rng.lognormal(0 if family == "regulier" else -0.2, 0.4)
    basket = rng.lognormal(0, 0.15)
    tr = _trajectory(rng, profile, n_days, perf_k)
    event = ""
    draw = rng.random()
    if realism:
        if profile in ("stable", "croissance", "saisonnier") and draw < 0.15:
            _shock(rng, tr, perf_k, n_days)
            event = "choc_octobre"
        elif profile in ("declin", "irregulier") and draw < 0.20:
            _recover(rng, tr, perf_k)
            event = "redressement"
        elif profile == "rejets" and draw < 0.30:
            _fix_declines(rng, tr, perf_k)
            event = "rejets_regles"
        if profile in ("stable", "saisonnier") and rng.random() < 0.20:
            tr["reject"] = tr["reject"] + rng.uniform(0.02, 0.05)   # réguliers un peu plus exposés aux rejets
    friday_closed = rng.random() < 0.25
    weekday = np.array(WEEKDAY.get(cat, WEEKDAY_DEFAULT))[wd]
    if friday_closed:
        weekday = np.where(wd == 4, 0.05, weekday)
    monthly = np.array([MONTHLY.get(cat, MONTHLY_DEFAULT).get(d.month, 1.0) for d in days])
    if profile == "saisonnier":
        monthly = 1 + 2 * (monthly - 1)
    special = np.array([HOLIDAYS.get(d, 1.0) * (PRE_EID_BOOST.get(cat, 1.0) if PRE_EID[0] <= d <= PRE_EID[1] else 1.0) for d in days])
    lam = BASE_DAILY[cat] * size * weekday * monthly * special * (1 + MONTHLY_TREND) ** months * tr["m"]
    lam *= rng.gamma(tr["noise"], 1 / tr["noise"], n_days)
    lam[rng.random(n_days) < tr["closed"]] = 0
    lam[: tr["start_k"]] = 0
    counts = rng.poisson(np.maximum(lam, 0))
    n = int(counts.sum())
    meta = {"merchant_id": mid, "merchant_category": cat, "famille": family, "profil": profile, "evenement": event,
            "premier_jour": str(days[tr["start_k"]]), "ferme_le_vendredi": int(friday_closed)}
    if n == 0:
        return pd.DataFrame(columns=COLUMNS[1:]), meta
    day_idx = np.repeat(np.arange(n_days), counts)
    # Canaux : mix de la catégorie, propre à chaque commerçant, qui glisse vers le mobile et le sans contact
    base_mix = rng.dirichlet(np.array(CHANNEL_MIX[cat]) * 60 + 0.5)
    shift = np.minimum(months[day_idx], 12)[:, None] * np.array([-0.009, 0, 0.006, 0.003, 0])
    mix = np.clip(base_mix + shift, 0.003, None)
    mix /= mix.sum(1, keepdims=True)
    channel = (rng.random(n)[:, None] > np.cumsum(mix, 1)).sum(1).clip(0, len(CHANNELS) - 1)
    # Heures d'ouverture de la catégorie (prière du vendredi à midi)
    hp = HOURLY[cat]
    hp_fri = hp.copy()
    hp_fri[12:14] *= 0.2
    hp_fri /= hp_fri.sum()
    fri = wd[day_idx] == 4
    hours = np.where(fri, rng.choice(24, n, p=hp_fri), rng.choice(24, n, p=hp))
    minutes = rng.integers(0, 60, n)
    # Montants : loi lognormale calibrée par catégorie ; montants ronds normaux (recharges, acomptes, prix ronds)
    amt = calib["amount_lognormal"][cat]
    amounts = np.round(np.clip(np.exp(rng.normal(amt["mu"], amt["sigma"], n)) * basket, MIN_AMOUNT, MAX_AMOUNT), 2)
    if cat == "Digital Services & Telecom":
        sel = rng.random(n) < 0.30
        amounts[sel] = rng.choice(RECHARGES, sel.sum())
    elif cat == "Travel & Hospitality":
        sel = rng.random(n) < 0.12
        amounts[sel] = rng.choice(DEPOSITS, sel.sum())
    sel = rng.random(n) < 0.02
    amounts[sel] = rng.choice(ROUND_PRICES, sel.sum())
    # Statuts : taux de rejet du commerçant au jour près, autres statuts selon le canal
    status = np.empty(n, dtype=object)
    u = rng.random(n)
    reject = np.round(tr["reject"][day_idx], 3)
    for r_bin in np.unique(reject):
        rows = reject == r_bin
        probs = _status_matrix(calib, float(r_bin), tr["refund"], tr["cancel"])[channel[rows]]
        status[rows] = np.array(STATUSES)[(u[rows][:, None] > np.cumsum(probs, 1)).sum(1).clip(0, 3)]
    part = pd.DataFrame({
        "merchant_id": mid,
        "transaction_date": pd.to_datetime([days[i] for i in day_idx]) + pd.to_timedelta(hours, "h") + pd.to_timedelta(minutes, "m"),
        "amount": amounts,
        "payment_channel": np.array(CHANNELS)[channel],
        "transaction_status": status,
        "merchant_category": cat,
    })
    if tr["burst"]:
        # Auto-transactions : montants ronds, tard le soir ou la nuit, en fin de fenêtre d'observation
        b_days = [k for k in range((date(2026, 8, 24) - START).days, perf_k) if rng.random() < 0.45]
        sizes = rng.integers(6, 21, len(b_days))
        nb = int(sizes.sum())
        bd = np.repeat(b_days, sizes)
        bh = rng.choice([21, 22, 23, 0, 1, 2, 3, 4], nb)
        fraud = pd.DataFrame({
            "merchant_id": mid,
            "transaction_date": pd.to_datetime([days[i] for i in bd]) + pd.to_timedelta(bh, "h") + pd.to_timedelta(rng.integers(0, 60, nb), "m"),
            "amount": rng.choice(FRAUD_AMOUNTS, nb),
            "payment_channel": rng.choice(np.array(CHANNELS)[[0, 2]], nb, p=[0.6, 0.4]),
            "transaction_status": rng.choice(STATUSES, nb, p=[0.85, 0.0, 0.05, 0.10]),
            "merchant_category": cat,
        })
        part = pd.concat([part, fraud], ignore_index=True)
    return part, meta


def generate(n_merchants: int = N_MERCHANTS, seed: int = SEED, exclude_ids: set[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Renvoie (transactions à 7 colonnes triées par date, profils de génération pour contrôle)."""
    rng = np.random.default_rng(seed)
    calib = load_calibration(config.CALIBRATION_JSON)
    cal = _Calendar()
    exclude = exclude_ids or set()
    pool = [f"MER-{i:04d}" for i in range(1000, 10000) if f"MER-{i:04d}" not in exclude]
    ids = sorted(rng.choice(pool, size=n_merchants, replace=False))
    half = n_merchants // 2
    profiles = _split(half, REGULAR) + _split(n_merchants - half, FRAGILE)
    rng.shuffle(profiles)
    cats = list(CATEGORY_WEIGHTS)
    weights = np.array(list(CATEGORY_WEIGHTS.values()))
    frames, meta = [], []
    for mid, profile in zip(ids, profiles):
        cat = str(rng.choice(cats, p=weights / weights.sum()))
        part, info = merchant_transactions(rng, mid, profile, cat, calib, cal)
        if len(part):
            frames.append(part)
        meta.append(info)
    tx = pd.concat(frames, ignore_index=True)
    tx = tx.sort_values(["transaction_date", "merchant_id"], kind="mergesort").reset_index(drop=True)
    tx.insert(0, "transaction_id", [f"TXN-{60000001 + i:08d}" for i in range(len(tx))])
    return tx[COLUMNS], pd.DataFrame(meta).sort_values("merchant_id").reset_index(drop=True)


def write(tx: pd.DataFrame, meta: pd.DataFrame) -> None:
    config.CREDIT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    out = tx.copy()
    out["transaction_date"] = out["transaction_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    out.to_csv(config.CREDIT_DATA_DIR / "transactions_credit.csv", index=False, float_format="%.2f")
    meta.to_csv(config.CREDIT_DATA_DIR / "profils_generation.csv", index=False)


def load_transactions() -> pd.DataFrame:
    tx = pd.read_csv(config.CREDIT_DATA_DIR / "transactions_credit.csv", parse_dates=["transaction_date"])
    return tx
