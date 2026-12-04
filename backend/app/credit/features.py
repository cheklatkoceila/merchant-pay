"""Indicateurs de crédit d'un commerçant, calculés sur une fenêtre de dates à partir de ses transactions.

Le même code sert à l'entraînement (jeu synthétique) et dans l'application (commerçants de la base) : le modèle voit
en production exactement les indicateurs qu'il a appris. Les montants sont comparés à ceux des commerçants de la même
catégorie (population de référence) et les séries hebdomadaires sont corrigées de la saisonnalité de la catégorie :
un petit commerce n'est pas pénalisé parce qu'il est petit, ni une agence de voyage parce que novembre est calme."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

DIGITAL = ("Mobile App", "Contactless / NFC", "E-commerce (CIB / Edahabia)")
WINDOW_DAYS = 153          # fenêtre d'observation : environ 5 mois
WEEK = 7
ROUND_STEP = 500.0         # montant « rond » : multiple exact de 500 DA

# Indicateurs donnés au modèle (dans cet ordre)
FEATURES = [
    "ca_mensuel_rel",      # encaissé accepté par mois, comparé à la médiane de la catégorie (logarithme)
    "jours_actifs_rel",    # part des jours avec au moins une vente acceptée, moins la normale de la catégorie
    "taux_rejet_rel",      # transactions rejetées / toutes les transactions, moins la normale de la catégorie
    "taux_remboursement",  # remboursées / toutes
    "taux_annulation",     # annulées / toutes
    "panier_rel",          # panier moyen comparé à la catégorie (logarithme)
    "tendance",            # évolution hebdomadaire de l'encaissé, saisonnalité retirée (en part par semaine)
    "volatilite",          # coefficient de variation de l'encaissé hebdomadaire désaisonnalisé
    "regularite",          # part des semaines au moins à la moitié d'une semaine normale
    "inactivite_max",      # plus longue période sans vente acceptée (jours)
    "diversite_canaux",    # 1 - indice de Herfindahl des canaux de paiement
    "part_digital",        # part des ventes par mobile, sans contact ou en ligne
    "evolution_rejets",    # taux de rejet du dernier tiers moins celui du premier tiers
    "concentration_pic",   # meilleure journée / journée médiane (logarithme) : pics suspects
    "ronds_excess",        # part de montants ronds au-delà de la normale de la catégorie
    "nuit_excess",         # part de transactions entre 0 h et 6 h au-delà de la normale de la catégorie
    "tendance_30j",        # encaissé des 30 derniers jours / 60 jours précédents, comparé à la catégorie (logarithme)
    "rejet_30j_rel",       # taux de rejet des 30 derniers jours, moins la normale de la catégorie
    "actifs_30j_rel",      # part de jours actifs des 30 derniers jours, moins la normale de la catégorie
    "anciennete",          # jours d'historique dans la fenêtre (démarrage à froid)
]
RECENT, PREVIOUS = 30, 60  # derniers jours de la fenêtre, et période de comparaison juste avant
# Indicateurs qui définissent l'étiquette (K-Means, fenêtre de performance) : chiffre d'affaires accepté, jours actifs
# et taux de rejet, chacun comparé à la normale de la catégorie (une agence de voyage a naturellement moins de jours
# de vente qu'une épicerie, un service en ligne plus de rejets qu'une pharmacie)
CORE = ["ca_mensuel_rel", "jours_actifs_rel", "taux_rejet_rel"]


def prepare(tx: pd.DataFrame) -> pd.DataFrame:
    """Colonnes de travail ajoutées aux 7 colonnes du cahier des charges."""
    df = tx.copy()
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    df["day"] = df["transaction_date"].dt.normalize()
    df["acc"] = df["transaction_status"].eq("Accepted")
    q = df["amount"] / ROUND_STEP
    df["round"] = (np.abs(q - np.round(q)) < 1e-6) & df["acc"]
    df["night"] = df["transaction_date"].dt.hour < 6
    return df


def _blocks(start: pd.Timestamp, end: pd.Timestamp) -> list[tuple[int, int]]:
    """Semaines complètes de la fenêtre, comptées depuis la fin : (indice du premier jour, du dernier jour)."""
    n = (end - start).days + 1
    out = []
    last = n - 1
    while last - WEEK + 1 >= 0:
        out.append((last - WEEK + 1, last))
        last -= WEEK
    return out[::-1]


def _matrices(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, merchants: list[str]) -> dict:
    """Tableaux commerçant × jour de la fenêtre : encaissé accepté, nombre de ventes acceptées."""
    n_days = (end - start).days + 1
    pos = {m: i for i, m in enumerate(merchants)}
    w = df[(df["day"] >= start) & (df["day"] <= end)]
    ca = np.zeros((len(merchants), n_days), dtype=np.float64)
    nacc = np.zeros((len(merchants), n_days), dtype=np.int32)
    a = w[w["acc"]]
    if len(a):
        g = a.groupby(["merchant_id", "day"]).amount.agg(["sum", "size"]).reset_index()
        r = g["merchant_id"].map(pos).to_numpy()
        c = (g["day"] - start).dt.days.to_numpy()
        ca[r, c] = g["sum"].to_numpy()
        nacc[r, c] = g["size"].to_numpy()
    return {"ca": ca, "nacc": nacc, "window": w}


@dataclass
class Reference:
    """Population de référence (jeu synthétique) : sert à comparer un commerçant à sa catégorie sur la même période."""
    start: pd.Timestamp
    end: pd.Timestamp
    merchants: list
    cats: np.ndarray
    first_seen: np.ndarray      # indice du premier jour d'activité
    ca: np.ndarray              # encaissé accepté par jour (float32)
    nacc: np.ndarray            # ventes acceptées par jour
    nround: np.ndarray          # ventes acceptées à montant rond
    nnight: np.ndarray          # transactions de nuit (tous statuts)
    ntot: np.ndarray            # transactions (tous statuts)
    ndec: np.ndarray            # transactions rejetées

    @classmethod
    def build(cls, tx: pd.DataFrame) -> "Reference":
        df = prepare(tx)
        start, end = df["day"].min(), df["day"].max()
        merchants = sorted(df["merchant_id"].unique())
        pos = {m: i for i, m in enumerate(merchants)}
        n_days = (end - start).days + 1
        shape = (len(merchants), n_days)
        mats = {k: np.zeros(shape, dtype=np.float32 if k == "ca" else np.int32) for k in ("ca", "nacc", "nround", "nnight", "ntot", "ndec")}
        df["dec"] = df["transaction_status"].eq("Declined")
        g = df.groupby(["merchant_id", "day"]).agg(ntot=("amount", "size"), nnight=("night", "sum"), ndec=("dec", "sum")).reset_index()
        r, c = g["merchant_id"].map(pos).to_numpy(), (g["day"] - start).dt.days.to_numpy()
        mats["ntot"][r, c], mats["nnight"][r, c], mats["ndec"][r, c] = g["ntot"], g["nnight"], g["ndec"]
        a = df[df["acc"]].groupby(["merchant_id", "day"]).agg(ca=("amount", "sum"), nacc=("amount", "size"), nround=("round", "sum")).reset_index()
        r, c = a["merchant_id"].map(pos).to_numpy(), (a["day"] - start).dt.days.to_numpy()
        mats["ca"][r, c], mats["nacc"][r, c], mats["nround"][r, c] = a["ca"], a["nacc"], a["nround"]
        cats = df.groupby("merchant_id")["merchant_category"].first().reindex(merchants).to_numpy()
        first = (df.groupby("merchant_id")["day"].min().reindex(merchants) - start).dt.days.to_numpy()
        return cls(start, end, merchants, cats, first, **mats)

    def clamp(self, start: pd.Timestamp, end: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
        """Fenêtre ramenée dans la période couverte par la référence (même durée)."""
        n = (end - start).days
        if end > self.end:
            end = self.end
            start = end - pd.Timedelta(days=n)
        if start < self.start:
            start = self.start
            end = min(self.end, start + pd.Timedelta(days=n))
        return start, end

    def stats(self, start: pd.Timestamp, end: pd.Timestamp) -> dict:
        """Normes de chaque catégorie sur la fenêtre : encaissé mensuel, panier, montants ronds, nuit, saisonnalité."""
        start, end = self.clamp(start, end)
        a, b = (start - self.start).days, (end - self.start).days
        ca, nacc = self.ca[:, a:b + 1].astype(np.float64), self.nacc[:, a:b + 1]
        days = np.maximum(1, (b - np.maximum(self.first_seen, a)) + 1)
        out = {"start": start, "end": end, "cats": {}}
        blocks = _blocks(start, end)
        for cat in sorted(set(self.cats)):
            idx = np.where((self.cats == cat) & (self.first_seen <= b))[0]
            if not len(idx):
                continue
            tot_ca, tot_n = ca[idx].sum(1), nacc[idx].sum(1)
            monthly = tot_ca / days[idx] * 30
            ticket = np.where(tot_n > 0, tot_ca / np.maximum(tot_n, 1), np.nan)
            rnd = self.nround[idx, a:b + 1].sum(1) / np.maximum(tot_n, 1)
            n_all = np.maximum(self.ntot[idx, a:b + 1].sum(1), 1)
            night = self.nnight[idx, a:b + 1].sum(1) / n_all
            reject = self.ndec[idx, a:b + 1].sum(1) / n_all
            active = (nacc[idx] > 0).sum(1) / days[idx]
            n_win = ca.shape[1]
            last = ca[idx, max(0, n_win - RECENT):].sum(1) / RECENT
            prev = ca[idx, max(0, n_win - RECENT - PREVIOUS):max(0, n_win - RECENT)].sum(1) / PREVIOUS
            ok_ratio = (prev > 0) & (last > 0)
            ratio = float(np.median(np.log(last[ok_ratio] / prev[ok_ratio]))) if ok_ratio.any() else 0.0
            weekly = np.array([[ca[i, s:e + 1].sum() for s, e in blocks] for i in idx])
            mean = weekly.mean(1, keepdims=True)
            ok = mean[:, 0] > 0
            season = np.median(weekly[ok] / mean[ok], axis=0) if ok.any() else np.ones(len(blocks))
            season = np.clip(season / max(season.mean(), 1e-9), 0.5, 1.8)
            out["cats"][cat] = {
                "ca_mensuel": float(max(np.median(monthly), 1.0)),
                "panier": float(np.nanmedian(ticket)) if np.isfinite(ticket).any() else 1.0,
                "ronds": float(np.median(rnd)),
                "nuit": float(np.median(night)),
                "jours_actifs": float(np.median(np.clip(active, 0, 1))),
                "rejet": float(np.median(reject)),
                "ratio_30j": ratio,
                "saison": season.tolist(),
            }
        allc = list(out["cats"].values())
        out["default"] = {k: float(np.median([c[k] for c in allc])) for k in ("ca_mensuel", "panier", "ronds", "nuit", "jours_actifs", "rejet", "ratio_30j")}
        out["default"]["saison"] = [1.0] * len(blocks)
        return out


def _longest_zero_run(row: np.ndarray) -> int:
    best = cur = 0
    for v in row:
        cur = cur + 1 if v == 0 else 0
        best = max(best, cur)
    return best


def compute(tx: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, stats: dict,
            first_seen: pd.Series | None = None) -> pd.DataFrame:
    """Indicateurs de chaque commerçant sur [start, end]. first_seen : date de la toute première transaction
    (sinon la première de la fenêtre) ; elle distingue un commerçant récent d'un commerçant inactif."""
    df = prepare(tx) if "acc" not in tx.columns else tx
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    merchants = sorted(df.loc[(df["day"] >= start) & (df["day"] <= end), "merchant_id"].unique())
    if not merchants:
        return pd.DataFrame(columns=FEATURES)
    mats = _matrices(df, start, end, merchants)
    w = mats["window"]
    n_days = (end - start).days + 1
    first = w.groupby("merchant_id")["day"].min()
    if first_seen is not None:
        first = pd.concat([first, pd.to_datetime(first_seen).dt.normalize()], axis=1).min(axis=1).reindex(merchants)
    blocks = _blocks(start, end)
    rows = []
    groups = dict(tuple(w.groupby("merchant_id", sort=True)))
    for i, m in enumerate(merchants):
        sub = groups[m]
        cat = sub["merchant_category"].iloc[0]
        ref = stats["cats"].get(cat, stats["default"])
        eff = max(0, (first.get(m, start) - start).days)
        de = n_days - eff
        ca, nacc = mats["ca"][i, eff:], mats["nacc"][i, eff:]
        n_all = len(sub)
        status = sub["transaction_status"].value_counts()
        acc = sub[sub["acc"]]
        n_acc = len(acc)
        total = float(ca.sum())
        monthly = total / de * 30
        active = int((nacc > 0).sum())
        # Semaines complètes après le début de l'historique, corrigées de la saisonnalité de la catégorie
        season = ref.get("saison") or [1.0] * len(blocks)
        kept = [(k, s, e) for k, (s, e) in enumerate(blocks) if s >= eff]
        weekly = np.array([mats["ca"][i, s:e + 1].sum() / max(season[k] if k < len(season) else 1.0, 1e-9) for k, s, e in kept])
        if len(weekly) >= 3 and weekly.mean() > 0:
            slope = np.polyfit(np.arange(len(weekly)), np.log1p(weekly), 1)[0]
            tendance = float(np.clip(np.expm1(slope), -0.3, 0.3))
            volatilite = float(np.clip(weekly.std() / weekly.mean(), 0, 3))
            med = np.median(weekly)
            regularite = float((weekly >= 0.5 * med).mean()) if med > 0 else 0.0
        else:
            tendance, volatilite, regularite = 0.0, 0.0, active / max(de, 1)
        # Taux de rejet du premier et du dernier tiers de l'historique
        cut1 = start + pd.Timedelta(days=eff + de // 3)
        cut2 = start + pd.Timedelta(days=eff + 2 * de // 3)
        early, late = sub[sub["day"] < cut1], sub[sub["day"] >= cut2]
        evol = 0.0
        if len(early) >= 10 and len(late) >= 10:
            evol = float(late["transaction_status"].eq("Declined").mean() - early["transaction_status"].eq("Declined").mean())
        # Signaux récents : 30 derniers jours, comparés aux 60 jours précédents et à la catégorie
        rec_start = max(eff, n_days - RECENT)
        prev_start = max(eff, n_days - RECENT - PREVIOUS)
        ca_rec = mats["ca"][i, rec_start:].sum() / max(n_days - rec_start, 1)
        ca_prev = mats["ca"][i, prev_start:rec_start].sum() / max(rec_start - prev_start, 1) if rec_start > prev_start else 0.0
        raw_ratio = float(np.log(max(ca_rec, 1.0) / ca_prev)) if ca_prev > 0 else 0.0
        tendance_30j = float(np.clip(raw_ratio - ref.get("ratio_30j", 0.0), -3, 2)) if ca_prev > 0 else 0.0
        recent = sub[sub["day"] >= start + pd.Timedelta(days=rec_start)]
        rej_rec = recent["transaction_status"].eq("Declined").mean() if len(recent) >= 10 else status.get("Declined", 0) / max(n_all, 1)
        act_rec = float((mats["nacc"][i, rec_start:] > 0).sum() / max(n_days - rec_start, 1))
        daily_active = ca[nacc > 0]
        pic = float(np.log(daily_active.max() / max(np.median(daily_active), 1.0))) if len(daily_active) >= 5 else 0.0
        shares = acc["payment_channel"].value_counts(normalize=True)
        rows.append({
            "merchant_id": m,
            "categorie": cat,
            "ca_mensuel_rel": float(np.clip(np.log(max(monthly, 1.0) / ref["ca_mensuel"]), -5, 3)),
            "jours_actifs_rel": active / max(de, 1) - ref["jours_actifs"],
            "taux_rejet_rel": status.get("Declined", 0) / max(n_all, 1) - ref["rejet"],
            "taux_remboursement": status.get("Refunded", 0) / max(n_all, 1),
            "taux_annulation": status.get("Cancelled", 0) / max(n_all, 1),
            "panier_rel": float(np.clip(np.log((total / n_acc) / ref["panier"]), -2, 2)) if n_acc else 0.0,
            "tendance": tendance,
            "volatilite": volatilite,
            "regularite": regularite,
            "inactivite_max": float(min(_longest_zero_run(nacc), 60)),
            "diversite_canaux": float(1 - (shares ** 2).sum()) if n_acc else 0.0,
            "part_digital": float(acc["payment_channel"].isin(DIGITAL).mean()) if n_acc else 0.0,
            "evolution_rejets": evol,
            "concentration_pic": float(np.clip(pic, 0, 4)),
            "ronds_excess": float(np.clip(acc["round"].mean() - ref["ronds"], -0.5, 1)) if n_acc else 0.0,
            "nuit_excess": float(np.clip(sub["night"].mean() - ref["nuit"], -0.5, 1)) if n_all else 0.0,
            "tendance_30j": tendance_30j,
            "rejet_30j_rel": float(rej_rec - ref["rejet"]),
            "actifs_30j_rel": float(act_rec - ref["jours_actifs"]),
            "anciennete": float(de),
            # Informations affichées (pas données au modèle)
            "_ca_mensuel": monthly,
            "_jours_actifs_n": active,
            "_jours_actifs": active / max(de, 1),
            "_taux_rejet": status.get("Declined", 0) / max(n_all, 1),
            "_ref_jours_actifs": ref["jours_actifs"],
            "_ref_rejet": ref["rejet"],
            "_ref_panier": ref["panier"],
            "_ref_ronds": ref["ronds"],
            "_ref_nuit": ref["nuit"],
            "_ref_ratio30": ref.get("ratio_30j", 0.0),
            "_evolution_30j": float(np.expm1(raw_ratio)) if ca_prev > 0 else 0.0,
            "_rejet_30j": float(rej_rec),
            "_actifs_30j": act_rec,
            "_jours": de,
            "_transactions": n_all,
            "_panier": (total / n_acc) if n_acc else 0.0,
            "_ref_ca_mensuel": ref["ca_mensuel"],
        })
    return pd.DataFrame(rows).set_index("merchant_id")
