"""Projection de fin de mois et probabilité d'atteindre l'objectif (Monte Carlo).

Méthode, volontairement explicable :
1. rythme récent   = encaissé moyen par jour sur les 14 derniers jours ;
2. profil hebdo    = poids de chaque jour de semaine sur les 8 dernières semaines ;
3. projection      = encaissé à date + somme(rythme récent x poids du jour) sur les jours restants ;
4. incertitude     = 2 000 simulations : chaque jour restant est tiré parmi les jours passés
                     du même jour de semaine (bootstrap), ramenés au rythme récent.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .analytics import daily_accepted
from .i18n import month_label, tr

N_SIMS = 2000


def month_end_forecast(df: pd.DataFrame, as_of: pd.Timestamp, goal: float, seed: int = 7, lang: str = "fr",
                       charges: float = 0.0) -> dict:
    today = as_of.normalize()
    m_start = today.replace(day=1)
    m_end = m_start + pd.offsets.MonthEnd(0)
    hist_start = today - pd.Timedelta(days=55)
    daily = daily_accepted(df, min(hist_start, m_start), today)
    mtd = float(daily[m_start:today].sum())
    remaining = pd.date_range(today + pd.Timedelta(days=1), m_end, freq="D")
    hist = daily[hist_start:today]
    level56 = float(hist.mean()) if len(hist) else 0.0
    level14 = float(daily[today - pd.Timedelta(days=13):today].mean())
    scale = level14 / level56 if level56 > 0 else 0.0
    groups = {w: g.to_numpy() for w, g in hist.groupby(hist.index.day_of_week)}
    weights = {w: (v.mean() / level56 if level56 > 0 else 0.0) for w, v in groups.items()}
    expected_days = np.array([level14 * weights.get(d.weekday(), 1.0) for d in remaining])

    rng = np.random.default_rng(seed)
    k = len(remaining)
    sims = np.zeros((N_SIMS, k))
    for j, d in enumerate(remaining):
        pool = groups.get(d.weekday())
        if pool is not None and len(pool):
            sims[:, j] = rng.choice(pool, size=N_SIMS, replace=True) * scale
    cum = mtd + np.cumsum(sims, axis=1) if k else np.full((N_SIMS, 1), mtd)
    totals = cum[:, -1]
    q10, q50, q90 = (float(x) for x in np.percentile(totals, [10, 50, 90]))

    cum_real = daily[m_start:today].cumsum()
    reached = cum_real[cum_real >= goal].index.min() if goal > 0 else None
    serie = [{"date": d.date().isoformat(), "jour": d.day, "reel": round(float(v), 2)} for d, v in cum_real.items()]
    if k:
        exp_cum = mtd + np.cumsum(expected_days)
        lo, hi = np.percentile(cum, 10, axis=0), np.percentile(cum, 90, axis=0)
        if serie:
            serie[-1].update({"prevu": serie[-1]["reel"], "bas": serie[-1]["reel"], "haut": serie[-1]["reel"]})
        for j, d in enumerate(remaining):
            serie.append({"date": d.date().isoformat(), "jour": d.day, "prevu": round(float(exp_cum[j]), 2),
                          "bas": round(float(lo[j]), 2), "haut": round(float(hi[j]), 2)})
    projection = mtd + float(expected_days.sum())
    return {
        "mois": m_start.strftime("%Y-%m"),
        "libelle_mois": month_label(m_start, lang),
        "date_reference": today.date().isoformat(),
        "objectif": round(goal, 2),
        "encaisse_a_date": round(mtd, 2),
        "progression": round(mtd / goal, 4) if goal > 0 else None,
        "atteint_le": reached.date().isoformat() if reached is not None and pd.notna(reached) else None,
        "jours_ecoules": int(today.day),
        "jours_restants": int(k),
        "jours_dans_le_mois": int(m_end.day),
        "rythme_recent_jour": round(level14, 2),
        "rythme_8_semaines_jour": round(level56, 2),
        "necessaire_par_jour": round(max(goal - mtd, 0) / k, 2) if k and goal > 0 else 0.0,
        "projection": round(projection, 2),
        "p10": round(q10, 2), "p50": round(q50, 2), "p90": round(q90, 2),
        "probabilite_objectif": round(float((totals >= goal).mean()), 4) if goal > 0 else None,
        "charges": round(charges, 2),
        "probabilite_charges_non_couvertes": round(float((totals < charges).mean()), 4) if charges > 0 else None,
        "manque_median": round(max(charges - q50, 0.0), 2) if charges > 0 else None,
        "serie": serie,
        "methode": tr(lang, "fc_method"),
    }
