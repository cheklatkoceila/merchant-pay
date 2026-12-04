"""Simulateur commercial (fonctionnalité différenciante) et injection de transactions en direct."""
from __future__ import annotations

import sqlite3
from datetime import timedelta

import numpy as np
import pandas as pd

from . import caisses, config
from .analytics import daily_accepted, in_period, kpis
from .i18n import month_label, tr
from .db import DATE_FMT, ID_LOCK, next_transaction_ids
from .synth import CHANNEL_MIX, CHANNELS, STATUSES, MerchantProfile, generate_history, load_calibration

N_SIMS = 2000
BASELINES = {
    "30_jours": "30 derniers jours (activité actuelle)",
    "dernier_mois": "Dernier mois complet",
    "moyenne_3_mois": "Moyenne des 3 derniers mois complets",
}


def baseline_period(as_of: pd.Timestamp, kind: str, lang: str = "fr") -> tuple[pd.Timestamp, pd.Timestamp, int, str]:
    today = as_of.normalize()
    m_start = today.replace(day=1)
    if kind == "30_jours":
        start, end = today - pd.Timedelta(days=29), today + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
        return start, end, 1, tr(lang, "base_30", debut=f"{start:%d/%m}", fin=f"{today:%d/%m/%Y}")
    if kind == "moyenne_3_mois":
        start = m_start - pd.DateOffset(months=3)
        last = m_start - pd.DateOffset(months=1)
        return start, m_start - pd.Timedelta(seconds=1), 3, tr(lang, "base_3m", m1=month_label(start, lang), m2=month_label(last, lang))
    start = m_start - pd.DateOffset(months=1)
    return start, m_start - pd.Timedelta(seconds=1), 1, month_label(start, lang, capital=True)


def projection_12(as_of: pd.Timestamp, enc: float, enc_sim: float, ramp_months: int, lang: str) -> dict:
    """Évolution mois par mois sur 12 mois : activité actuelle maintenue, et scénario atteint progressivement
    (montée linéaire sur `ramp_months` mois ; 0 = effet immédiat). Gain cumulé = somme des écarts mensuels."""
    first = (as_of.normalize().replace(day=1) + pd.DateOffset(months=1))
    rows, cum = [], 0.0
    for i in range(12):
        month = first + pd.DateOffset(months=i)
        share = 1.0 if ramp_months <= 0 else min(1.0, (i + 1) / ramp_months)
        sim = enc + (enc_sim - enc) * share
        cum += sim - enc
        rows.append({"mois": month.strftime("%Y-%m"), "libelle": month_label(month, lang, capital=True),
                     "actuel": round(enc, 2), "simule": round(sim, 2), "gain_cumule": round(cum, 2)})
    return {"montee_mois": ramp_months, "serie": rows, "gain_cumule": round(cum, 2),
            "total_actuel": round(enc * 12, 2), "total_simule": round(enc * 12 + cum, 2)}


def what_if(df: pd.DataFrame, merchant: dict, as_of: pd.Timestamp, growth_pct: float, basket_pct: float = 0.0,
            rejection_target_pct: float | None = None, baseline: str = "30_jours", seed: int = 11, lang: str = "fr",
            ramp_months: int = 0) -> dict:
    baseline = baseline if baseline in BASELINES else "30_jours"
    start, end, div, label = baseline_period(as_of, baseline, lang)
    base = in_period(df, start, end)
    k = kpis(base)
    n_tot, n_acc, enc = k["nb_transactions"] / div, k["nb_acceptees"] / div, k["montant_encaisse"] / div
    # valeurs non arrondies pour que « +15 % de transactions » donne exactement +15 % d'encaissement
    panier = enc / n_acc if n_acc else 0.0
    ta = n_acc / n_tot if n_tot else 0.0
    tr = (k["nb_rejetees"] / div) / n_tot if n_tot else 0.0
    g, b = growth_pct / 100, basket_pct / 100
    ta_sim, tr_sim = ta, tr
    if rejection_target_pct is not None:
        tr_sim = float(np.clip(rejection_target_pct / 100, 0, 1))
        ta_sim = float(np.clip(ta + (tr - tr_sim), 0, 1))  # les rejets évités deviennent des ventes acceptées
    n_tot_sim = n_tot * (1 + g)
    n_acc_sim = n_tot_sim * ta_sim
    panier_sim = panier * (1 + b)
    enc_sim = n_acc_sim * panier_sim
    factor = enc_sim / enc if enc else 0.0
    goal = float(merchant.get("monthly_goal") or 0)

    actuel = {"nb_transactions": round(n_tot, 1), "nb_acceptees": round(n_acc, 1), "panier_moyen": round(panier, 2),
              "taux_rejet": round(tr, 4), "taux_acceptation": round(ta, 4), "montant_encaisse": round(enc, 2)}
    simule = {"nb_transactions": round(n_tot_sim, 1), "nb_acceptees": round(n_acc_sim, 1),
              "panier_moyen": round(panier_sim, 2), "taux_rejet": round(tr_sim, 4),
              "taux_acceptation": round(ta_sim, 4), "montant_encaisse": round(enc_sim, 2)}

    mc = None
    daily = daily_accepted(base, start, end)
    if enc > 0 and daily.sum() > 0:
        rng = np.random.default_rng(seed)
        days = max(int(round(len(daily) / div)), 1)
        sims_base = rng.choice(daily.to_numpy(), size=(N_SIMS, days), replace=True).sum(axis=1)
        sims_base *= enc / sims_base.mean()
        sims_sim = sims_base * factor
        lo = float(min(sims_base.min(), sims_sim.min()))
        hi = float(max(sims_base.max(), sims_sim.max()))
        edges = np.linspace(lo, hi, 21)
        hb, _ = np.histogram(sims_base, bins=edges)
        hs, _ = np.histogram(sims_sim, bins=edges)
        mc = {
            "nb_simulations": N_SIMS,
            "actuel": {q: round(float(np.percentile(sims_base, p)), 2) for q, p in (("p10", 10), ("p50", 50), ("p90", 90))},
            "simule": {q: round(float(np.percentile(sims_sim, p)), 2) for q, p in (("p10", 10), ("p50", 50), ("p90", 90))},
            "probabilite_objectif_actuel": round(float((sims_base >= goal).mean()), 4) if goal else None,
            "probabilite_objectif_simule": round(float((sims_sim >= goal).mean()), 4) if goal else None,
            "histogramme": [{"de": round(float(edges[i]), 2), "a": round(float(edges[i + 1]), 2),
                             "actuel": int(hb[i]), "simule": int(hs[i])} for i in range(20)],
        }
    acc_factor = (ta_sim / ta) if ta else 1.0
    required = (goal / (enc * (1 + b) * acc_factor) - 1) if (goal and enc) else None
    return {
        "base": baseline, "base_libelle": label, "periode_base": {"debut": start.date().isoformat(), "fin": end.date().isoformat()},
        "hypotheses": {"evolution_transactions_pct": growth_pct, "evolution_panier_pct": basket_pct,
                       "taux_rejet_cible_pct": rejection_target_pct},
        "actuel": actuel, "simule": simule,
        "ecart": {"montant_encaisse": round(enc_sim - enc, 2),
                  "montant_encaisse_pct": round(enc_sim / enc - 1, 4) if enc else None,
                  "nb_transactions": round(n_tot_sim - n_tot, 1),
                  "annuel": round((enc_sim - enc) * 12, 2)},
        "objectif": {"montant": goal, "atteint_actuel": bool(goal and enc >= goal),
                     "atteint_simule": bool(goal and enc_sim >= goal),
                     "ecart_simule": round(enc_sim - goal, 2) if goal else None,
                     "croissance_necessaire_pct": round(required * 100, 1) if required is not None else None},
        "monte_carlo": mc,
        "projection_12_mois": projection_12(as_of, enc, enc_sim, ramp_months, lang),
    }


def goal_gap(df: pd.DataFrame, merchant: dict, as_of: pd.Timestamp, target: float, baseline: str = "30_jours",
             lang: str = "fr") -> dict:
    """Mode inverse : quelle évolution faut-il pour atteindre un montant cible ?"""
    start, end, div, label = baseline_period(as_of, baseline if baseline in BASELINES else "30_jours", lang)
    k = kpis(in_period(df, start, end))
    enc, n_acc = k["montant_encaisse"] / div, k["nb_acceptees"] / div
    if not enc:
        return {"cible": target, "base_libelle": label, "message": tr(lang, "gap_no_data")}
    growth = target / enc - 1
    extra_tx = (target - enc) / k["panier_moyen"] if k["panier_moyen"] else 0
    return {"cible": target, "base_libelle": label, "encaisse_reference": round(enc, 2),
            "croissance_necessaire_pct": round(growth * 100, 1),
            "transactions_acceptees_en_plus_par_mois": round(extra_tx, 1),
            "transactions_acceptees_en_plus_par_jour": round(extra_tx / 30, 1),
            "nb_acceptees_reference": round(n_acc, 1), "panier_moyen": k["panier_moyen"]}


# ----------------------------------------------------------------------------- mécanisme de simulation

def inject(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, scenario: str, count: int) -> list[dict]:
    """Ajoute des transactions « en direct » (source = simulé) juste après la date de référence."""
    calib = load_calibration(config.CALIBRATION_JSON)
    rng = np.random.default_rng()
    cat = merchant["category"] if merchant["category"] in CHANNEL_MIX else "Retail & Apparel"
    amt = calib["amount_lognormal"].get(cat, {"mu": 9.05, "sigma": 0.95})
    # Les transactions restent dans la journée de référence pour ne pas créer une journée presque vide
    day_end = as_of.normalize() + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    room = (day_end - as_of).total_seconds()
    step = min(300.0, room / (count + 1)) if room > count else 1.0
    rows = []
    for i in range(count):
        t = as_of + pd.Timedelta(seconds=step * (i + 1))
        ch = CHANNELS[rng.choice(len(CHANNELS), p=np.array(CHANNEL_MIX[cat]) / sum(CHANNEL_MIX[cat]))]
        if scenario == "rejets":
            status = "Declined"
        else:
            p = calib["status_by_channel"][ch]
            pr = np.array([p[s] for s in STATUSES], dtype=float)
            status = STATUSES[rng.choice(4, p=pr / pr.sum())]
        amount = float(np.clip(np.exp(rng.normal(amt["mu"], amt["sigma"] * 0.8)), 500, 600_000))
        rows.append({"transaction_id": "", "merchant_id": merchant["merchant_id"],
                     "transaction_date": t.strftime(DATE_FMT), "amount": round(amount, 2), "payment_channel": ch,
                     "transaction_status": status, "merchant_category": merchant["category"], "source": "simulé"})
    _insert(conn, rows)
    return rows


def seed_history(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, days: int = 120) -> int:
    """Crée un historique fictif pour un nouveau compte (source = simulé)."""
    calib = load_calibration(config.CALIBRATION_JSON)
    cat = merchant["category"] if merchant["category"] in CHANNEL_MIX else "Retail & Apparel"
    end = as_of.date()
    start = end - timedelta(days=days - 1)
    rows = generate_history(np.random.default_rng(), MerchantProfile(merchant["merchant_id"], cat), start, end,
                            calib, source="simulé")
    for r in rows:
        r["transaction_date"] = r["transaction_date"].strftime(DATE_FMT)
        r["merchant_category"] = merchant["category"]
    _insert(conn, rows)
    if rows and not merchant.get("monthly_goal"):
        acc = sum(r["amount"] for r in rows if r["transaction_status"] == "Accepted")
        goal = round(acc / (days / 30) * 1.05 / 10_000) * 10_000
        conn.execute("UPDATE merchants SET monthly_goal = ? WHERE merchant_id = ?", (goal, merchant["merchant_id"]))
        conn.commit()
    return len(rows)


def reset(conn: sqlite3.Connection, merchant_id: str) -> int:
    cur = conn.execute("DELETE FROM transactions WHERE merchant_id = ? AND source = 'simulé'", (merchant_id,))
    conn.commit()
    return cur.rowcount


def _insert(conn: sqlite3.Connection, rows: list[dict]) -> None:
    """Enregistre des transactions d'un même commerçant : identifiants à la suite des existants, caisse attribuée."""
    if not rows:
        return
    with ID_LOCK:
        for r, tid in zip(rows, next_transaction_ids(conn, len(rows))):
            r["transaction_id"] = tid
        caisses.assign_rows(conn, rows[0]["merchant_id"], rows)
        conn.executemany(
            """INSERT INTO transactions (transaction_id, merchant_id, transaction_date, amount, payment_channel,
                                         transaction_status, merchant_category, source, caisse_id)
               VALUES (:transaction_id, :merchant_id, :transaction_date, :amount, :payment_channel,
                       :transaction_status, :merchant_category, :source, :caisse_id)""", rows)
        conn.commit()
