"""Calcul des indicateurs : encaissements, évolution, canaux, pics d'activité, comparaison, benchmark.

Définitions (voir docs/DOCUMENTATION_TECHNIQUE.md) :
- montant encaissé   = somme des transactions « Accepted »
- montant rejeté     = somme des « Declined » ; annulé = « Cancelled » ; remboursé = « Refunded »
- ventes brutes      = encaissé + remboursé (montant autorisé avant remboursements)
- panier moyen       = montant encaissé / nombre de transactions acceptées
- taux de rejet      = nombre de rejetées / nombre total de transactions
- taux de rembourst. = remboursées / (acceptées + remboursées)
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from .db import DATE_FMT
from .i18n import CATEGORY, CHANNEL, MONTHS_SHORT, STATUS, WEEKDAY, label, tr

STATUSES = ["Accepted", "Declined", "Cancelled", "Refunded"]
CHANNELS = list(CHANNEL["fr"])
CATEGORIES = list(CATEGORY["fr"])
# Ordre algérien de la semaine : dimanche -> samedi (pandas : lundi=0 ... dimanche=6)
WEEK_ORDER = [6, 0, 1, 2, 3, 4, 5]


def wd_name(w: int, lang: str) -> str:
    return WEEKDAY.get(lang, WEEKDAY["fr"])[w]


# ----------------------------------------------------------------------------- chargement

def load_tx(conn: sqlite3.Connection, merchant_id: str, start: pd.Timestamp | None = None,
            end: pd.Timestamp | None = None) -> pd.DataFrame:
    q = ("SELECT transaction_id, transaction_date, amount, payment_channel, transaction_status, source, caisse_id "
         "FROM transactions WHERE merchant_id = ?")
    params: list = [merchant_id]
    if start is not None:
        q += " AND transaction_date >= ?"
        params.append(start.strftime(DATE_FMT))
    if end is not None:
        q += " AND transaction_date <= ?"
        params.append(end.strftime(DATE_FMT))
    df = pd.read_sql_query(q + " ORDER BY transaction_date", conn, params=params)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    return df


def period_bounds(as_of: pd.Timestamp, date_from: str | None, date_to: str | None,
                  default_days: int = 30) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Période inclusive [début 00:00, fin 23:59:59]. Par défaut : les 30 derniers jours."""
    end_day = pd.Timestamp(date_to).normalize() if date_to else as_of.normalize()
    end = end_day + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    start = pd.Timestamp(date_from).normalize() if date_from else end_day - pd.Timedelta(days=default_days - 1)
    if start > end:
        start, end = end.normalize(), start + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    return start, end


def previous_period(start: pd.Timestamp, end: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    length = (end.normalize() - start.normalize()).days + 1
    p_end = start - pd.Timedelta(seconds=1)
    return p_end.normalize() - pd.Timedelta(days=length - 1), p_end


def in_period(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    return df[(df.transaction_date >= start) & (df.transaction_date <= end)]


def period_info(start: pd.Timestamp, end: pd.Timestamp) -> dict:
    return {"debut": start.date().isoformat(), "fin": end.date().isoformat(),
            "jours": (end.normalize() - start.normalize()).days + 1}


# ----------------------------------------------------------------------------- indicateurs

def kpis(df: pd.DataFrame) -> dict:
    n = int(len(df))
    g = df.groupby("transaction_status").amount.agg(["count", "sum"]) if n else pd.DataFrame(columns=["count", "sum"])

    def c(s):
        return int(g["count"].get(s, 0))

    def m(s):
        return float(g["sum"].get(s, 0.0))

    acc_n, dec_n, can_n, ref_n = c("Accepted"), c("Declined"), c("Cancelled"), c("Refunded")
    enc, rej, ann, rem = m("Accepted"), m("Declined"), m("Cancelled"), m("Refunded")
    return {
        "nb_transactions": n,
        "nb_acceptees": acc_n,
        "nb_rejetees": dec_n,
        "nb_annulees": can_n,
        "nb_remboursees": ref_n,
        "montant_encaisse": round(enc, 2),
        "montant_rejete": round(rej, 2),
        "montant_annule": round(ann, 2),
        "montant_rembourse": round(rem, 2),
        "ventes_brutes": round(enc + rem, 2),
        "montant_total": round(enc + rej + ann + rem, 2),
        "panier_moyen": round(enc / acc_n, 2) if acc_n else 0.0,
        "taux_acceptation": round(acc_n / n, 4) if n else 0.0,
        "taux_rejet": round(dec_n / n, 4) if n else 0.0,
        "taux_annulation": round(can_n / n, 4) if n else 0.0,
        "taux_remboursement": round(ref_n / (acc_n + ref_n), 4) if (acc_n + ref_n) else 0.0,
    }


RATE_KEYS = {"taux_acceptation", "taux_rejet", "taux_annulation", "taux_remboursement"}


def variations(cur: dict, prev: dict) -> dict:
    """Écart et variation relative pour chaque indicateur (les taux varient en points)."""
    out = {}
    for k, v in cur.items():
        p = prev.get(k, 0)
        out[k] = {
            "actuel": v,
            "precedent": p,
            "ecart": round(v - p, 4),
            "variation_pct": None if k in RATE_KEYS or not p else round((v - p) / p, 4),
        }
    return out


def status_breakdown(df: pd.DataFrame, lang: str = "fr") -> list[dict]:
    n = len(df)
    out = []
    for s in STATUSES:
        sub = df[df.transaction_status == s]
        out.append({"statut": s, "libelle": label(STATUS, lang, s), "nb": int(len(sub)),
                    "montant": round(float(sub.amount.sum()), 2),
                    "part_nb": round(len(sub) / n, 4) if n else 0.0})
    return out


def _bucket(ts: pd.Series, granularity: str) -> pd.Series:
    d = ts.dt.normalize()
    if granularity == "semaine":  # semaine algérienne : du dimanche au samedi
        return d - pd.to_timedelta((d.dt.day_of_week + 1) % 7, unit="D")
    if granularity == "mois":
        return d.dt.to_period("M").dt.to_timestamp()
    return d


def _label(b: pd.Timestamp, granularity: str, lang: str = "fr") -> str:
    if granularity == "mois":
        return f"{MONTHS_SHORT.get(lang, MONTHS_SHORT['fr'])[b.month - 1]} {b.year}"
    if granularity == "semaine":
        return tr(lang, "week", d=f"{b:%d/%m}")
    return f"{b:%d/%m}"


def series(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, granularity: str = "jour",
           lang: str = "fr") -> list[dict]:
    granularity = granularity if granularity in {"jour", "semaine", "mois"} else "jour"
    full = pd.Series(pd.date_range(start.normalize(), end.normalize(), freq="D"))
    buckets = pd.Index(_bucket(full, granularity).unique())
    if len(df):
        d = df.assign(b=_bucket(df.transaction_date, granularity))
        amt = d.pivot_table(index="b", columns="transaction_status", values="amount", aggfunc="sum", fill_value=0)
        cnt = d.pivot_table(index="b", columns="transaction_status", values="amount", aggfunc="count", fill_value=0)
        amt, cnt = amt.reindex(buckets, fill_value=0), cnt.reindex(buckets, fill_value=0)
    else:
        amt = cnt = pd.DataFrame(index=buckets)
    out = []
    for b in buckets:
        def a(s):
            return float(amt.at[b, s]) if s in amt.columns else 0.0

        def n(s):
            return int(cnt.at[b, s]) if s in cnt.columns else 0

        tot = sum(n(s) for s in STATUSES)
        if granularity == "semaine":
            b_end = b + pd.Timedelta(days=6)
        elif granularity == "mois":
            b_end = b + pd.offsets.MonthEnd(0)
        else:
            b_end = b
        out.append({
            "periode": b.date().isoformat(), "label": _label(b, granularity, lang),
            "partiel": bool(b < start.normalize() or b_end > end.normalize()),
            "encaisse": round(a("Accepted"), 2), "rejete": round(a("Declined"), 2),
            "annule": round(a("Cancelled"), 2), "rembourse": round(a("Refunded"), 2),
            "nb_transactions": tot, "nb_acceptees": n("Accepted"), "nb_rejetees": n("Declined"),
            "nb_annulees": n("Cancelled"), "nb_remboursees": n("Refunded"),
            "taux_rejet": round(n("Declined") / tot, 4) if tot else 0.0,
        })
    return out


def channels(df: pd.DataFrame, lang: str = "fr") -> list[dict]:
    n = len(df)
    acc = df[df.transaction_status == "Accepted"]
    total_enc = float(acc.amount.sum())
    out = []
    for ch in CHANNELS:
        sub = df[df.payment_channel == ch]
        enc = float(acc[acc.payment_channel == ch].amount.sum())
        out.append({
            "canal": ch, "libelle": label(CHANNEL, lang, ch), "nb": int(len(sub)),
            "encaisse": round(enc, 2),
            "part_nb": round(len(sub) / n, 4) if n else 0.0,
            "part_encaisse": round(enc / total_enc, 4) if total_enc else 0.0,
            "taux_rejet": round(float((sub.transaction_status == "Declined").mean()), 4) if len(sub) else 0.0,
        })
    return sorted(out, key=lambda r: r["encaisse"], reverse=True)


def daily_accepted(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """Encaissé par jour sur toute la période, jours sans vente inclus (0)."""
    days = pd.date_range(start.normalize(), end.normalize(), freq="D")
    acc = df[df.transaction_status == "Accepted"]
    s = acc.groupby(acc.transaction_date.dt.normalize()).amount.sum() if len(acc) else pd.Series(dtype=float)
    return s.reindex(days, fill_value=0.0)


def heatmap(df: pd.DataFrame, lang: str = "fr") -> dict:
    """Nombre de transactions par jour de semaine (dimanche -> samedi) et par heure."""
    grid = np.zeros((7, 24), dtype=int)
    if len(df):
        wd = df.transaction_date.dt.day_of_week.map({v: i for i, v in enumerate(WEEK_ORDER)}).to_numpy()
        hr = df.transaction_date.dt.hour.to_numpy()
        np.add.at(grid, (wd, hr), 1)
    return {"jours": [wd_name(d, lang) for d in WEEK_ORDER], "heures": list(range(24)),
            "valeurs": grid.tolist(), "max": int(grid.max()) if grid.size else 0}


def peaks(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, lang: str = "fr") -> dict:
    daily = daily_accepted(df, start, end)
    counts = df.groupby(df.transaction_date.dt.normalize()).size().reindex(daily.index, fill_value=0)

    def day(d):
        return {"date": d.date().isoformat(), "jour": wd_name(d.weekday(), lang),
                "encaisse": round(float(daily[d]), 2), "nb": int(counts[d])}

    best = [day(d) for d in daily.sort_values(ascending=False).index[:3]]
    low = [day(d) for d in daily.sort_values(ascending=True).index[:3]]
    by_wd = daily.groupby(daily.index.day_of_week).mean()
    weekdays = [{"jour": wd_name(w, lang), "encaisse_moyen": round(float(by_wd.get(w, 0.0)), 2)} for w in WEEK_ORDER]
    hours = df.groupby(df.transaction_date.dt.hour).size().reindex(range(24), fill_value=0)
    window = hours + hours.shift(-1, fill_value=0)
    h = int(window.idxmax()) if hours.sum() else 0
    share = float(window.max() / hours.sum()) if hours.sum() else 0.0
    active = by_wd[by_wd > 0]
    return {
        "meilleurs_jours": best,
        "jours_faibles": low,
        "moyenne_par_jour_semaine": weekdays,
        "meilleur_jour_semaine": wd_name(int(by_wd.idxmax()), lang) if len(active) else None,
        "jour_semaine_le_plus_faible": wd_name(int(by_wd.idxmin()), lang) if len(active) else None,
        "transactions_par_heure": [int(v) for v in hours],
        "creneau_de_pointe": {"debut": h, "fin": (h + 2) % 24, "part_transactions": round(share, 4)},
        "jours_sans_vente": int((daily == 0).sum()),
    }


# ----------------------------------------------------------------------------- benchmark

BENCH_INDICATORS = [
    ("encaisse_mensuel", "haut"),
    ("panier_moyen", "haut"),
    ("taux_rejet", "bas"),
    ("part_mobile_sans_contact", "haut"),
]


def benchmark(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, days: int = 90, lang: str = "fr") -> dict:
    start = (as_of.normalize() - pd.Timedelta(days=days - 1)).strftime(DATE_FMT)
    rows = conn.execute(
        """SELECT t.merchant_id,
                  COUNT(*) AS n,
                  SUM(CASE WHEN transaction_status = 'Accepted' THEN 1 ELSE 0 END) AS n_acc,
                  SUM(CASE WHEN transaction_status = 'Accepted' THEN amount ELSE 0 END) AS enc,
                  SUM(CASE WHEN transaction_status = 'Declined' THEN 1 ELSE 0 END) AS n_dec,
                  SUM(CASE WHEN payment_channel IN ('Mobile App', 'Contactless / NFC') THEN 1 ELSE 0 END) AS n_mob
           FROM transactions t JOIN merchants m ON m.merchant_id = t.merchant_id
           WHERE m.category = ? AND t.transaction_date >= ?
           GROUP BY t.merchant_id""",
        (merchant["category"], start),
    ).fetchall()
    data = {}
    for r in rows:
        if not r["n"]:
            continue
        data[r["merchant_id"]] = {
            "encaisse_mensuel": r["enc"] / (days / 30),
            "panier_moyen": r["enc"] / r["n_acc"] if r["n_acc"] else 0.0,
            "taux_rejet": r["n_dec"] / r["n"],
            "part_mobile_sans_contact": r["n_mob"] / r["n"],
        }
    me = data.get(merchant["merchant_id"])
    peers = {k: v for k, v in data.items() if k != merchant["merchant_id"]}
    result = {"categorie": merchant["category"], "categorie_libelle": label(CATEGORY, lang, merchant["category"]),
              "nb_pairs": len(peers), "periode_jours": days, "indicateurs": []}
    if not me or len(peers) < 2:
        result["message"] = tr(lang, "bench_few")
        return result
    for key, better in BENCH_INDICATORS:
        vals = np.array([p[key] for p in peers.values()])
        mine = me[key]
        below = float((vals < mine).mean()) if better == "haut" else float((vals > mine).mean())
        result["indicateurs"].append({
            "cle": key, "libelle": tr(lang, f"bench_{key}"), "valeur": round(mine, 4), "mediane_pairs": round(float(np.median(vals)), 4),
            "meilleur_si": better, "position": round(below, 4),  # part des pairs que vous dépassez
        })
    return result


# ----------------------------------------------------------------------------- indicateurs de gestion

def weekly_metrics(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Indicateurs semaine par semaine (dimanche -> samedi) pour les courbes de tendance."""
    full = pd.Series(pd.date_range(start.normalize(), end.normalize(), freq="D"))
    buckets = pd.Index(_bucket(full, "semaine").unique())
    days_per = _bucket(full, "semaine").value_counts().reindex(buckets).fillna(0)
    out = pd.DataFrame(index=buckets)
    if len(df):
        d = df.assign(b=_bucket(df.transaction_date, "semaine"))
        g = d.groupby("b")
        acc = d[d.transaction_status == "Accepted"].groupby("b").amount
        out["n"] = g.size()
        out["enc"] = acc.sum()
        out["acc"] = acc.size()
        out["dec"] = d[d.transaction_status == "Declined"].groupby("b").size()
        out["ref"] = d[d.transaction_status == "Refunded"].groupby("b").size()
        out["can"] = d[d.transaction_status == "Cancelled"].groupby("b").size()
        out["rej_amt"] = d[d.transaction_status == "Declined"].groupby("b").amount.sum()
        out["ref_amt"] = d[d.transaction_status == "Refunded"].groupby("b").amount.sum()
        out["mob"] = d[d.payment_channel.isin(["Mobile App", "Contactless / NFC"])].groupby("b").size()
        out["ecom"] = d[d.payment_channel == "E-commerce (CIB / Edahabia)"].groupby("b").size()
    out = out.reindex(columns=["n", "enc", "acc", "dec", "ref", "can", "rej_amt", "ref_amt", "mob", "ecom"]).fillna(0)
    out["jours"] = days_per
    return out
