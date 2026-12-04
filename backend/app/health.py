"""Score de santé du commerce (0 à 100) et vue portefeuille de l'administrateur.

Le score résume cinq facteurs calculés sur les 30 derniers jours, chacun noté de 0 à 100 :
  dynamique   (30 %) : évolution de l'encaissé, moyenne de la tendance sur 7 jours et sur 30 jours
  qualité     (25 %) : taux de transactions rejetées (moyenne des 7 et des 30 derniers jours)
  régularité  (20 %) : part des jours avec au moins une vente, et absence d'interruption
  objectif    (15 %) : avance ou retard sur l'objectif mensuel (facteur ignoré sans objectif)
  canaux      (10 %) : diversité des canaux de paiement (dépendance à un seul canal)
Chaque facteur est expliqué et accompagné d'un conseil quand il est faible. Aucune « boîte noire ».
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from .analytics import CHANNELS
from .db import DATE_FMT
from .i18n import CHANNEL, da, label, month_label, pct, tr

WEIGHTS = {"dynamique": 30, "qualite": 25, "regularite": 20, "objectif": 15, "canaux": 10}
BANDS = [(75, "excellent"), (60, "bon"), (45, "surveiller"), (0, "fragile")]


def _clamp(x: float) -> float:
    return float(max(0.0, min(100.0, x)))


def metrics(df: pd.DataFrame, as_of: pd.Timestamp, goal: float = 0.0) -> dict:
    """Mesures brutes d'un commerçant (df : ses transactions, au moins les 60 derniers jours)."""
    day = as_of.normalize()
    s30, s60 = day - pd.Timedelta(days=29), day - pd.Timedelta(days=59)
    s7, s14 = day - pd.Timedelta(days=6), day - pd.Timedelta(days=13)
    d = df[df.transaction_date <= as_of]
    acc = d[d.transaction_status == "Accepted"]
    w30 = d[d.transaction_date >= s30]
    acc30 = acc[acc.transaction_date >= s30]
    enc30 = float(acc30.amount.sum())
    enc30p = float(acc[(acc.transaction_date >= s60) & (acc.transaction_date < s30)].amount.sum())
    enc7 = float(acc[acc.transaction_date >= s7].amount.sum())
    enc7p = float(acc[(acc.transaction_date >= s14) & (acc.transaction_date < s7)].amount.sum())
    n30 = len(w30)
    rej30 = float((w30.transaction_status == "Declined").mean()) if n30 else 0.0
    w7 = d[d.transaction_date >= s7]
    rej7 = float((w7.transaction_status == "Declined").mean()) if len(w7) else 0.0
    active_days = int(acc30.transaction_date.dt.normalize().nunique())
    last = acc.transaction_date.max() if len(acc) else None
    idle = int((day - last.normalize()).days) if last is not None else None
    month_start = day.replace(day=1)
    mtd = float(acc[acc.transaction_date >= month_start].amount.sum())
    days_in_month = month_start.days_in_month
    elapsed = (day - month_start).days + 1
    expected = goal * elapsed / days_in_month if goal else 0.0
    shares = w30.payment_channel.value_counts(normalize=True) if n30 else pd.Series(dtype=float)
    hhi = float((shares ** 2).sum()) if n30 else 1.0
    k = len(CHANNELS)
    diversity = (1 - hhi) / (1 - 1 / k) if n30 else 0.0
    return {
        "enc30": enc30, "enc30p": enc30p, "croissance_30j": (enc30 / enc30p - 1) if enc30p else None,
        "enc7": enc7, "enc7p": enc7p, "variation_7j": (enc7 / enc7p - 1) if enc7p else None,
        "nb30": n30, "taux_rejet_30j": rej30, "taux_rejet_7j": rej7, "jours_actifs_30j": active_days,
        "jours_sans_vente": idle, "derniere_vente": last.strftime(DATE_FMT) if last is not None else None,
        "encaisse_mois": mtd, "attendu_mois": expected, "objectif": goal, "diversite_canaux": diversity,
        "canal_principal": shares.index[0] if n30 else None, "part_canal_principal": float(shares.iloc[0]) if n30 else 0.0,
    }


def score(m: dict, lang: str = "fr") -> dict:
    """Score global et détail des facteurs, avec valeurs lisibles et conseils traduits."""
    if not m["nb30"]:
        return {"score": None, "niveau": "sans_donnees", "libelle": tr(lang, "hs_band_none"),
                "resume": tr(lang, "hs_summary_none"), "facteurs": []}
    f = {}

    def signed(x):
        return "—" if x is None else ("+" if x >= 0 else "−") + pct(abs(x), lang)

    # Dynamique : moyenne de la tendance courte (7 jours) et de fond (30 jours), pour réagir vite sans sur-réagir
    trends = [x for x in (m["variation_7j"], m["croissance_30j"]) if x is not None]
    g = sum(trends) / len(trends) if trends else None
    f["dynamique"] = (50.0 if g is None else _clamp(50 + g * 125),
                      tr(lang, "hs_val_growth", v7=signed(m["variation_7j"]), v30=signed(m["croissance_30j"])))
    rej = 0.5 * m["taux_rejet_7j"] + 0.5 * m["taux_rejet_30j"]
    f["qualite"] = (_clamp(100 - max(0.0, rej - 0.04) * 500),
                    tr(lang, "hs_val_rej", v7=pct(m["taux_rejet_7j"], lang), v30=pct(m["taux_rejet_30j"], lang)))
    reg = _clamp((m["jours_actifs_30j"] / 30 - 0.4) / 0.5 * 100)
    if m["jours_sans_vente"] is not None and m["jours_sans_vente"] >= 5:
        reg = min(reg, 20.0)
    f["regularite"] = (reg, tr(lang, "hs_val_days", n=m["jours_actifs_30j"]))
    if m["objectif"]:
        ratio = m["encaisse_mois"] / m["attendu_mois"] if m["attendu_mois"] else 0.0
        f["objectif"] = (_clamp(ratio * 100), tr(lang, "hs_val_goal", v=pct(ratio, lang)))
    f["canaux"] = (_clamp(m["diversite_canaux"] * 100),
                   tr(lang, "hs_val_chan", canal=label(CHANNEL, lang, m["canal_principal"]) if m["canal_principal"] else "—",
                      v=pct(m["part_canal_principal"], lang)))
    total_w = sum(WEIGHTS[k] for k in f)
    value = round(sum(WEIGHTS[k] * f[k][0] for k in f) / total_w)
    band = next(b for limit, b in BANDS if value >= limit)
    factors = [{"cle": k, "nom": tr(lang, f"hs_{k}"), "score": round(f[k][0]), "poids": WEIGHTS[k], "valeur": f[k][1],
                "conseil": tr(lang, f"hs_tip_{k}") if f[k][0] < 60 else None}
               for k in WEIGHTS if k in f]
    weakest = min(factors, key=lambda x: x["score"]) if factors else None
    return {"score": int(value), "niveau": band, "libelle": tr(lang, f"hs_band_{band}"),
            "resume": tr(lang, "hs_summary", facteur=weakest["nom"].lower()) if weakest and weakest["score"] < 60 else tr(lang, "hs_summary_ok"),
            "facteurs": factors}


def merchant_health(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, lang: str = "fr") -> dict:
    from .analytics import load_tx
    df = load_tx(conn, merchant["merchant_id"], as_of.normalize() - pd.Timedelta(days=62), as_of)
    m = metrics(df, as_of, float(merchant["monthly_goal"] or 0))
    return {**score(m, lang), "mesures": {k: v for k, v in m.items() if k != "objectif"}}


# ----------------------------------------------------------------------------- portefeuille (administrateur)
def portfolio(conn: sqlite3.Connection, as_of: pd.Timestamp, lang: str = "fr") -> list[dict]:
    """Mesures et score de chaque commerçant validé, en une seule lecture des 62 derniers jours."""
    start = (as_of.normalize() - pd.Timedelta(days=62)).strftime(DATE_FMT)
    tx = pd.read_sql_query(
        "SELECT merchant_id, transaction_date, amount, payment_channel, transaction_status FROM transactions "
        "WHERE transaction_date >= ? AND transaction_date <= ?", conn, params=[start, as_of.strftime(DATE_FMT)])
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"])
    groups = dict(tuple(tx.groupby("merchant_id")))
    empty = tx.iloc[0:0]
    rows = []
    for r in conn.execute("SELECT * FROM merchants WHERE approval_status = 'approved' ORDER BY business_name").fetchall():
        m = metrics(groups.get(r["merchant_id"], empty), as_of, float(r["monthly_goal"] or 0))
        s = score(m, lang)
        flags = []
        if m["variation_7j"] is not None and m["variation_7j"] <= -float(r["drop_threshold_pct"]) / 100:
            flags.append("baisse")
        if m["jours_sans_vente"] is None or m["jours_sans_vente"] >= int(r["inactivity_days"]):
            flags.append("inactif")
        if m["taux_rejet_7j"] - m["taux_rejet_30j"] >= float(r["rejection_increase_pts"]) / 100 * 0.6 and m["taux_rejet_7j"] >= 0.12:
            flags.append("rejets")
        rows.append({"merchant": dict(r), "mesures": m, "score": s["score"], "niveau": s["niveau"], "libelle": s["libelle"],
                     "signaux": flags})
    return rows


def adoption_by_month(conn: sqlite3.Connection, as_of: pd.Timestamp, months: int = 6, lang: str = "fr") -> list[dict]:
    """Part de chaque canal dans les transactions acceptées, mois par mois : suivi de l'adoption du paiement électronique."""
    start = (as_of.normalize().replace(day=1) - pd.DateOffset(months=months - 1)).strftime(DATE_FMT)
    tx = pd.read_sql_query(
        "SELECT substr(transaction_date, 1, 7) AS mois, payment_channel, COUNT(*) AS n FROM transactions "
        "WHERE transaction_status = 'Accepted' AND transaction_date >= ? AND transaction_date <= ? "
        "GROUP BY mois, payment_channel", conn, params=[start, as_of.strftime(DATE_FMT)])
    out = []
    for mois, g in tx.groupby("mois"):
        total = g.n.sum()
        out.append({"mois": mois, "libelle": month_label(pd.Timestamp(f"{mois}-01"), lang, capital=True), "total": int(total),
                    "parts": {c: round(float(g[g.payment_channel == c].n.sum() / total), 4) for c in CHANNELS}})
    return out


def money(x: float, lang: str) -> str:
    return da(x, lang)


__all__ = ["metrics", "score", "merchant_health", "portfolio", "adoption_by_month", "WEIGHTS", "np"]
