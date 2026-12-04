"""Score de crédit des commerçants de la base, avec le modèle exporté par train.py.

Le score de confiance (0 à 100) est la probabilité calibrée « crédit accordé » × 100 ; l'avis du modèle est
« favorable » à partir de 50. Des garde-fous s'appliquent après le modèle :
- démarrage à froid : moins de 30 jours d'historique, pas de score ; moins de 90 jours ou moins de 40 transactions,
  score provisoire (fiabilité moyenne) ;
- activité atypique (montants ronds ou paiements de nuit très au-delà de la normale de la catégorie) : avis
  « à vérifier par un conseiller », quel que soit le score ;
- le score ne voit que les paiements électroniques : il éclaire la décision de la banque, il ne la remplace pas.

Explications : pour chaque indicateur, le score obtenu si cet indicateur était au niveau médian des commerçants
« crédit accordé » ; l'écart, en points, dit ce qui freine le score (leviers) et ce qui le soutient (points forts)."""
from __future__ import annotations

import logging
import math
import sqlite3
import threading

import joblib
import numpy as np
import pandas as pd

from .. import config
from ..db import DATE_FMT
from . import features as F

log = logging.getLogger("merchant_pay.credit")
_LOCK = threading.Lock()
_STATE: dict = {"artifact": None, "stats": {}, "cache": {}}

MIN_DAYS, FULL_DAYS, MIN_TX = 30, 90, 40
ROUND_ALERT, NIGHT_ALERT = 0.12, 0.08
NOT_ACTIONABLE = {"anciennete"}
# Sens souhaitable de chaque indicateur (+1 : plus haut est mieux, -1 : plus bas est mieux, 0 : ni l'un ni l'autre).
# Un levier n'est proposé que dans le bon sens (jamais « encaissez moins »), un atout seulement s'il est du bon côté.
DIRECTION = {
    "ca_mensuel_rel": 1, "jours_actifs_rel": 1, "taux_rejet_rel": -1, "taux_remboursement": -1, "taux_annulation": -1,
    "panier_rel": 0, "tendance": 1, "volatilite": -1, "regularite": 1, "inactivite_max": -1, "diversite_canaux": 1,
    "part_digital": 1, "evolution_rejets": -1, "concentration_pic": -1, "ronds_excess": -1, "nuit_excess": -1,
    "tendance_30j": 1, "rejet_30j_rel": -1, "actifs_30j_rel": 1, "anciennete": 1,
}
# Prélèvement indicatif sur les encaissements électroniques pour rembourser un financement
REPAY_SHARE = 0.10
# (indicateur, sens défavorable, écart notable en unité affichée)
VIGILANCE = [("rejet_30j_rel", "haut", 0.02), ("taux_rejet_rel", "haut", 0.02), ("tendance_30j", "bas", 0.10),
             ("actifs_30j_rel", "bas", 3.0), ("jours_actifs_rel", "bas", 3.0), ("inactivite_max", "haut", 4.0)]


# ----------------------------------------------------------------------------- modèle

def artifact() -> dict:
    with _LOCK:
        if _STATE["artifact"] is None:
            _STATE["artifact"] = _load()
        return _STATE["artifact"]


def _load() -> dict:
    import warnings

    import sklearn
    try:
        # Un modèle d'une autre version de scikit-learn est détecté ci-dessous et réentraîné : l'avertissement de
        # scikit-learn au chargement n'apprendrait rien de plus à l'utilisateur.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            a = joblib.load(config.CREDIT_MODEL)
        if a.get("scikit_learn") != sklearn.__version__:
            raise RuntimeError(f"modèle entraîné avec scikit-learn {a.get('scikit_learn')}, installé : {sklearn.__version__}")
        a["model"].predict_proba(pd.DataFrame([a["medianes_accorde"]])[a["features"]])
        return a
    except Exception as exc:  # fichier absent ou version de scikit-learn différente : on réentraîne
        log.info("Modèle de crédit à reconstruire (%s)", exc)
        print(f"Merchant Pay : modèle de crédit reconstruit pour scikit-learn {sklearn.__version__} (une dizaine de secondes)…", flush=True)
        from .train import rebuild
        rebuild()
        return joblib.load(config.CREDIT_MODEL)


def reload() -> None:
    with _LOCK:
        _STATE.update(artifact=None, stats={}, cache={})


def _stats(start: pd.Timestamp, end: pd.Timestamp) -> dict:
    key = (start, end)
    if key not in _STATE["stats"]:
        _STATE["stats"][key] = artifact()["reference"].stats(start, end)
    return _STATE["stats"][key]


def window(as_of: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    end = pd.Timestamp(as_of).normalize()
    return end - pd.Timedelta(days=F.WINDOW_DAYS - 1), end


def _predict(X: pd.DataFrame) -> np.ndarray:
    a = artifact()
    return a["model"].predict_proba(X[a["features"]])[:, 1]


# ----------------------------------------------------------------------------- données

def _load_tx(conn: sqlite3.Connection, start: pd.Timestamp, end: pd.Timestamp, merchant_ids: list[str] | None = None) -> pd.DataFrame:
    q = ("SELECT merchant_id, transaction_date, amount, payment_channel, transaction_status, merchant_category "
         "FROM transactions WHERE transaction_date >= ? AND transaction_date <= ?")
    params: list = [start.strftime(DATE_FMT), (end + pd.Timedelta(hours=23, minutes=59, seconds=59)).strftime(DATE_FMT)]
    if merchant_ids:
        q += f" AND merchant_id IN ({','.join('?' * len(merchant_ids))})"
        params += merchant_ids
    df = pd.read_sql_query(q, conn, params=params)
    return F.prepare(df) if len(df) else df


def _first_seen(conn: sqlite3.Connection, merchant_ids: list[str] | None = None) -> pd.Series:
    q = "SELECT merchant_id, MIN(transaction_date) AS d FROM transactions"
    params: list = []
    if merchant_ids:
        q += f" WHERE merchant_id IN ({','.join('?' * len(merchant_ids))})"
        params = merchant_ids
    rows = conn.execute(q + " GROUP BY merchant_id", params).fetchall()
    return pd.Series({r[0]: pd.Timestamp(r[1]) for r in rows}, dtype="datetime64[ns]")


def _version(conn: sqlite3.Connection, merchant_id: str | None) -> tuple:
    q = "SELECT COUNT(*), MAX(transaction_date) FROM transactions" + (" WHERE merchant_id = ?" if merchant_id else "")
    return tuple(conn.execute(q, (merchant_id,) if merchant_id else ()).fetchone())


def features_for(conn: sqlite3.Connection, as_of: pd.Timestamp, merchant_ids: list[str] | None = None,
                 end: pd.Timestamp | None = None) -> pd.DataFrame:
    """Indicateurs sur la fenêtre d'observation qui se termine à end (par défaut à la date de référence)."""
    start, stop = window(end if end is not None else as_of)
    tx = _load_tx(conn, start, stop, merchant_ids)
    if not len(tx):
        return pd.DataFrame(columns=F.FEATURES)
    return F.compute(tx, start, stop, _stats(start, stop), _first_seen(conn, merchant_ids))


# ----------------------------------------------------------------------------- score

def band(score: int) -> str:
    return "tres_favorable" if score >= 80 else "favorable" if score >= 60 else "a_etudier" if score >= 40 else "defavorable"


def _guards(row: pd.Series) -> dict:
    flags = []
    days, n_tx = int(row["anciennete"]), int(row["_transactions"])
    if days < MIN_DAYS:
        return {"statut": "insuffisant", "fiabilite": "faible", "alertes": ["historique_insuffisant"], "jours_manquants": MIN_DAYS - days}
    statut = "normal"
    if days < FULL_DAYS or n_tx < MIN_TX:
        statut = "provisoire"
        flags.append("historique_court" if days < FULL_DAYS else "peu_de_transactions")
    if row["ronds_excess"] >= ROUND_ALERT:
        flags.append("montants_ronds")
    if row["nuit_excess"] >= NIGHT_ALERT:
        flags.append("activite_nocturne")
    atypical = any(f in flags for f in ("montants_ronds", "activite_nocturne"))
    fiab = "faible" if atypical else "moyenne" if statut == "provisoire" else "elevee"
    return {"statut": statut, "fiabilite": fiab, "alertes": flags, "verification": atypical}


def _display(row: pd.Series, feat: str, value: float) -> float:
    """Valeur lisible d'un indicateur (montant, part, jours…) pour une valeur donnée de l'indicateur du modèle."""
    if feat == "ca_mensuel_rel":
        return float(row["_ref_ca_mensuel"] * math.exp(value))
    if feat == "jours_actifs_rel":
        return float(np.clip(row["_ref_jours_actifs"] + value, 0, 1) * 30)
    if feat == "taux_rejet_rel":
        return float(max(0.0, row["_ref_rejet"] + value))
    if feat == "panier_rel":
        return float(row["_ref_panier"] * math.exp(value))
    if feat == "ronds_excess":
        return float(max(0.0, row["_ref_ronds"] + value))
    if feat == "nuit_excess":
        return float(max(0.0, row["_ref_nuit"] + value))
    if feat == "concentration_pic":
        return float(math.exp(value))
    if feat == "diversite_canaux":
        return float(1 / max(1 - value, 1e-6))
    if feat == "tendance_30j":
        return float(math.expm1(value + row["_ref_ratio30"]))
    if feat == "rejet_30j_rel":
        return float(max(0.0, row["_ref_rejet"] + value))
    if feat == "actifs_30j_rel":
        return float(np.clip(row["_ref_jours_actifs"] + value, 0, 1) * 30)
    return float(value)


def _counterfactual(row: pd.Series, p: float, target: dict, feats: list[str]) -> list[tuple[str, int]]:
    """Points gagnés (ou perdus) si un seul indicateur prenait la valeur cible, les autres restant inchangés."""
    a = artifact()
    X = pd.DataFrame([row[a["features"]].astype(float)] * (len(feats) + 1)).reset_index(drop=True)
    for i, f in enumerate(feats, start=1):
        X.loc[i, f] = target[f]
    return [(f, int(round(100 * d))) for f, d in zip(feats, _predict(X)[1:] - p)]


def _explain(row: pd.Series, p: float) -> dict:
    """Leviers : ce qui ferait monter le score si l'indicateur rejoignait les commerces au score favorable.
    Atouts : ce que le commerçant perdrait si l'indicateur tombait au niveau des commerces au score défavorable."""
    a = artifact()
    good, bad = a["medianes_accorde"], a["medianes_refuse"]
    feats = [f for f in a["features"] if f not in NOT_ACTIONABLE and DIRECTION.get(f)]
    value = {f: float(row[f]) for f in feats}
    # levier : l'indicateur doit progresser dans le bon sens pour rejoindre les commerces favorables
    up = [f for f in feats if DIRECTION[f] * (good[f] - value[f]) > 0]
    levers = sorted(({"indicateur": f, "points": pts, "valeur": _display(row, f, value[f]),
                      "repere": _display(row, f, float(good[f]))}
                     for f, pts in _counterfactual(row, p, good, up) if pts >= 2), key=lambda x: -x["points"])[:4] if up else []
    shown = {x["indicateur"] for x in levers}
    # atout : l'indicateur est meilleur que chez les commerces défavorables, et le perdre coûterait des points
    keep = [f for f in feats if DIRECTION[f] * (value[f] - bad[f]) > 0 and f not in shown]
    strengths = sorted(({"indicateur": f, "points": -pts, "valeur": _display(row, f, value[f]),
                         "repere": _display(row, f, float(bad[f]))}
                        for f, pts in _counterfactual(row, p, bad, keep) if pts <= -2),
                       key=lambda x: -x["points"])[:3] if keep else []
    # Points de vigilance : écarts notables à la normale, même quand ils pèsent peu sur un score déjà élevé
    watch = []
    for f, worse, gap in VIGILANCE:
        v, ref = _display(row, f, float(row[f])), _display(row, f, float(good[f]))
        if f not in shown and (v - ref if worse == "haut" else ref - v) > gap:
            watch.append({"indicateur": f, "valeur": v, "repere": ref})
    return {"leviers": levers, "forces": strengths, "vigilance": watch[:3]}


def _indicators(row: pd.Series) -> list[dict]:
    a = artifact()
    keys = ["ca_mensuel_rel", "jours_actifs_rel", "taux_rejet_rel", "tendance_30j", "rejet_30j_rel", "regularite",
            "part_digital", "taux_remboursement"]
    return [{"indicateur": k, "valeur": _display(row, k, float(row[k])), "repere": _display(row, k, float(a["medianes_accorde"][k]))}
            for k in keys]


# Les 20 indicateurs du modèle, regroupés pour l'affichage « Les données utilisées »
THEMES = {
    "volume": ["ca_mensuel_rel", "jours_actifs_rel", "panier_rel", "anciennete"],
    "qualite": ["taux_rejet_rel", "taux_remboursement", "taux_annulation", "evolution_rejets"],
    "regularite": ["tendance", "volatilite", "regularite", "inactivite_max", "concentration_pic"],
    "recent": ["tendance_30j", "rejet_30j_rel", "actifs_30j_rel"],
    "canaux": ["diversite_canaux", "part_digital"],
    "controle": ["ronds_excess", "nuit_excess"],
}


def _all_indicators(row: pd.Series) -> list[dict]:
    """Chaque indicateur utilisé par le modèle : valeur du commerçant, médiane des commerces « crédit accordé » et
    « crédit refusé », et position entre les deux (0 = profil défavorable médian, 1 = profil favorable médian)."""
    a = artifact()
    good, bad = a["medianes_accorde"], a["medianes_refuse"]
    imp = {d["indicateur"]: d["importance"] for d in a.get("importances", []) if isinstance(d, dict) and "indicateur" in d}
    out = []
    for theme, feats in THEMES.items():
        for f in feats:
            if f not in a["features"]:
                continue
            v, g, b = float(row[f]), float(good[f]), float(bad[f])
            d = DIRECTION.get(f, 0)
            pos, state = None, "neutre"
            if theme == "controle":
                # montants ronds, paiements de nuit : jugés au seuil d'alerte (vérification par un conseiller)
                limit = ROUND_ALERT if f == "ronds_excess" else NIGHT_ALERT
                state = "alerte" if v >= limit else "normal"
            elif d and abs(g - b) > 1e-9 and d * (g - b) > 0:
                pos = float(np.clip((v - b) / (g - b), -0.5, 1.5))
                state = "favorable" if pos >= 0.85 else "defavorable" if pos <= 0.15 else "intermediaire"
            elif d:
                state = "egal" if abs(g - b) <= 1e-9 and abs(v - g) <= 1e-9 else "favorable" if d * (v - g) >= 0 else "defavorable"
            out.append({"indicateur": f, "theme": theme, "valeur": _display(row, f, v), "repere": _display(row, f, g),
                        "repere_refuse": _display(row, f, b), "position": None if pos is None else round(pos, 3), "etat": state,
                        "sens": d, "kmeans": f in F.CORE, "importance": imp.get(f)})
    return out


def _plan(row: pd.Series, p: float, levers: list[dict]) -> dict | None:
    """Score si les principaux leviers (jusqu'à trois) rejoignaient ensemble le profil des commerces favorables."""
    feats = [x["indicateur"] for x in levers[:3]]
    if not feats:
        return None
    a = artifact()
    X = pd.DataFrame([row[a["features"]].astype(float)]).reset_index(drop=True)
    for f in feats:
        X.loc[0, f] = float(a["medianes_accorde"][f])
    q = float(_predict(X)[0])
    return {"indicateurs": feats, "score": int(round(100 * q)), "gain": int(round(100 * q)) - int(round(100 * p))}


# ----------------------------------------------------------------------------- étiquette K-Means (pédagogie)

def segmentation() -> dict:
    """Les 300 commerces de référence placés selon les 3 critères de l'étiquette « crédit accordé » (K-Means), avec
    les centres des deux groupes et ce qu'il faut pour placer un nouveau point (centrage-réduction, seuil de marge)."""
    if "segmentation" in _STATE:
        return _STATE["segmentation"]
    path = config.CREDIT_DATA_DIR / "etiquettes_credit.csv"
    rep = artifact().get("etiquette") or {}
    out: dict = {"disponible": False, "criteres": F.CORE}
    if path.is_file() and rep.get("centre_sain"):
        df = pd.read_csv(path)
        cols = ["ca_accepte_vs_categorie", "jours_actifs_vs_categorie", "taux_rejet_vs_categorie"]
        x = df[cols].to_numpy(dtype=float)
        mean, std = x.mean(0), x.std(0)
        std[std == 0] = 1
        good = np.array([rep["centre_sain"][f] for f in F.CORE])
        bad = np.array([rep["centre_fragile"][f] for f in F.CORE])
        y = df["credit_accorde"].to_numpy(dtype=int)
        margin = df["marge"].to_numpy(dtype=float)
        threshold = float((margin[y == 1].min() + margin[y == 0].max()) / 2) if (y == 1).any() and (y == 0).any() else 0.0
        out = {"disponible": True, "criteres": F.CORE, "commercants": int(len(df)), "part_accorde": float(y.mean()),
               "accord_kmeans": rep.get("accord_kmeans_etiquette"), "centre_sain": rep["centre_sain"], "centre_fragile": rep["centre_fragile"],
               "points": [[round(float(a), 4), round(float(b), 4), round(float(c), 4), int(l)] for (a, b, c), l in zip(x, y)],
               "_mean": mean, "_std": std, "_good": good, "_bad": bad, "_seuil": threshold}
    _STATE["segmentation"] = out
    return out


def place(row: pd.Series) -> dict | None:
    """Position du commerçant (ses 3 critères, mesurés sur ses derniers mois) dans la segmentation K-Means."""
    seg = segmentation()
    if not seg.get("disponible"):
        return None
    v = np.array([float(row[f]) for f in F.CORE])
    z = (v - seg["_mean"]) / seg["_std"]
    zg, zb = (seg["_good"] - seg["_mean"]) / seg["_std"], (seg["_bad"] - seg["_mean"]) / seg["_std"]
    dg, db = float(np.linalg.norm(z - zg)), float(np.linalg.norm(z - zb))
    margin = db - dg
    return {"valeurs": dict(zip(F.CORE, np.round(v, 4).tolist())), "groupe": "sain" if dg <= db else "fragile",
            "marge": round(margin, 3), "etiquette": int(margin >= seg["_seuil"])}


def public_segmentation() -> dict:
    return {k: v for k, v in segmentation().items() if not k.startswith("_")}


# ----------------------------------------------------------------------------- calcul à la demande

def collection(conn: sqlite3.Connection, merchant: dict, c: dict) -> dict:
    """Ce que le calcul a lu dans la base : les transactions de la fenêtre d'observation, par statut et par canal."""
    mid = merchant["merchant_id"]
    a, b = c.get("fenetre") or [None, None]
    if not a:
        start, stop = window(pd.Timestamp(conn.execute("SELECT MAX(transaction_date) FROM transactions").fetchone()[0] or pd.Timestamp.now()))
        a, b = str(start.date()), str(stop.date())
    lo, hi = f"{a} 00:00:00", f"{b} 23:59:59"
    status = {r[0]: {"nb": int(r[1]), "montant": round(float(r[2] or 0), 2)} for r in conn.execute(
        "SELECT transaction_status, COUNT(*), SUM(amount) FROM transactions WHERE merchant_id = ? AND transaction_date BETWEEN ? AND ? "
        "GROUP BY transaction_status", (mid, lo, hi))}
    chans = [{"canal": r[0], "nb": int(r[1])} for r in conn.execute(
        "SELECT payment_channel, COUNT(*) FROM transactions WHERE merchant_id = ? AND transaction_date BETWEEN ? AND ? "
        "GROUP BY payment_channel ORDER BY COUNT(*) DESC", (mid, lo, hi))]
    total = sum(x["nb"] for x in status.values())
    for ch in chans:
        ch["part"] = round(ch["nb"] / total, 4) if total else 0.0
    active = conn.execute("SELECT COUNT(DISTINCT SUBSTR(transaction_date, 1, 10)) FROM transactions WHERE merchant_id = ? "
                          "AND transaction_status = 'Accepted' AND transaction_date BETWEEN ? AND ?", (mid, lo, hi)).fetchone()[0]
    ref = artifact()["reference"]
    days = (pd.Timestamp(b) - pd.Timestamp(a)).days + 1
    return {"debut": a, "fin": b, "jours": int(days), "jours_actifs": int(active), "transactions": int(total),
            "statuts": {k: status.get(k, {"nb": 0, "montant": 0.0}) for k in ("Accepted", "Declined", "Cancelled", "Refunded")},
            "canaux": chans, "indicateurs": len(artifact()["features"]),
            "reference": {"commercants": int(len(ref.merchants)), "categorie": int((np.asarray(ref.cats) == merchant["category"]).sum())}}


def _financing(conn: sqlite3.Connection, merchant_id: str, as_of: pd.Timestamp, score: int) -> dict | None:
    start = pd.Timestamp(as_of).normalize() - pd.Timedelta(days=89)
    row = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE merchant_id = ? AND transaction_status = 'Accepted' "
                       "AND transaction_date >= ?", (merchant_id, start.strftime(DATE_FMT))).fetchone()
    monthly = float(row[0]) / 3
    if monthly <= 0:
        return None
    factor = 0.5 + (score - 50) / 50          # 0,5 mois d'encaissements à 50 points, 1,5 mois à 100
    amount = int(max(0, math.floor(monthly * factor / 10_000) * 10_000))
    if amount < 50_000:
        return None
    months = max(3, math.ceil(amount / (REPAY_SHARE * monthly)))
    return {"montant": amount, "encaisse_mensuel": round(monthly), "part_prelevee": REPAY_SHARE, "duree_mois": months}


def score_merchant(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, details: bool = True) -> dict:
    """Score, avis, fiabilité, explications, indicateurs, historique et financement indicatif d'un commerçant."""
    mid = merchant["merchant_id"]
    key = ("score", mid, pd.Timestamp(as_of), details, _version(conn, mid))
    if key in _STATE["cache"]:
        return _STATE["cache"][key]
    feats = features_for(conn, as_of, [mid])
    if mid not in feats.index:
        out = {"statut": "insuffisant", "fiabilite": "faible", "alertes": ["historique_insuffisant"], "jours_manquants": MIN_DAYS,
               "score": None}
        return out
    row = feats.loc[mid]
    guard = _guards(row)
    # Fenêtre réellement observée : un commerçant récent n'a de paiements que depuis sa première transaction
    start, stop = window(as_of)
    seen = stop.normalize() - pd.Timedelta(days=max(1, int(row["_jours"])) - 1)
    out = {**guard, "fenetre": [str(max(start.normalize(), seen).date()), str(stop.date())], "score": None}
    if guard["statut"] != "insuffisant":
        p = float(_predict(feats.loc[[mid]])[0])
        score = int(round(100 * p))
        favorable = score >= 50
        out.update(score=score, probabilite=round(p, 4), credit_accorde=int(favorable), tranche=band(score),
                   avis="verification" if guard.get("verification") else ("favorable" if favorable else "defavorable"))
        if details:
            out["explications"] = _explain(row, p)
            out["indicateurs"] = _indicators(row)
            out["donnees"] = _all_indicators(row)
            out["plan"] = _plan(row, p, out["explications"]["leviers"])
            out["segmentation"] = place(row)
            out["historique"] = history(conn, merchant, as_of)
            out["financement"] = _financing(conn, mid, as_of, score) if favorable and out["avis"] == "favorable" else None
    if details:
        out["resume"] = {"ca_mensuel": round(float(row["_ca_mensuel"])), "jours_actifs": int(row["_jours_actifs_n"]),
                         "jours": int(row["_jours"]), "transactions": int(row["_transactions"]),
                         "taux_rejet": round(float(row["_taux_rejet"]), 4)}
    if len(_STATE["cache"]) > 500:
        _STATE["cache"].clear()
    _STATE["cache"][key] = out
    return out


def history(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, points: int = 6) -> list[dict]:
    """Score à la fin de chaque mois (et à la date de référence), du plus ancien au plus récent."""
    mid = merchant["merchant_id"]
    end = pd.Timestamp(as_of).normalize()
    dates = [end]
    d = end.replace(day=1) - pd.Timedelta(days=1)
    while len(dates) < points:
        dates.append(d)
        d = d.replace(day=1) - pd.Timedelta(days=1)
    first = _first_seen(conn, [mid]).get(mid)
    out = []
    for e in sorted(dates):
        if first is None or (e - first.normalize()).days + 1 < MIN_DAYS:
            continue
        f = features_for(conn, as_of, [mid], end=e)
        if mid not in f.index:
            continue
        p = float(_predict(f.loc[[mid]])[0])
        out.append({"date": str(e.date()), "score": int(round(100 * p)), "provisoire": bool(f.loc[mid, "anciennete"] < FULL_DAYS)})
    return out


def simulate(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, taux_rejet: float | None,
             jours_actifs_mois: float | None, hausse_ca_pct: float | None) -> dict:
    """Score si le commerçant améliorait ses rejets, ses jours d'activité ou ses encaissements."""
    mid = merchant["merchant_id"]
    feats = features_for(conn, as_of, [mid])
    if mid not in feats.index:
        return {"score": None}
    row = feats.loc[mid].copy()
    base = float(_predict(feats.loc[[mid]])[0])
    a = artifact()
    lo, hi = a["bornes"], a["bornes"]
    if taux_rejet is not None:
        new = float(np.clip(taux_rejet, 0, 0.6))
        cur = float(row["_taux_rejet"])
        row["taux_rejet_rel"] = new - row["_ref_rejet"]
        row["rejet_30j_rel"] = new - row["_ref_rejet"]
        if cur > 0 and row["evolution_rejets"] > 0:
            row["evolution_rejets"] = row["evolution_rejets"] * min(1.0, new / cur)
    if jours_actifs_mois is not None:
        ratio = float(np.clip(jours_actifs_mois / 30, 0, 1))
        cur = float(row["_jours_actifs"])
        row["jours_actifs_rel"] = ratio - row["_ref_jours_actifs"]
        row["actifs_30j_rel"] = ratio - row["_ref_jours_actifs"]
        if cur < 1:
            row["inactivite_max"] = float(max(0.0, row["inactivite_max"] * (1 - ratio) / (1 - cur)))
        row["regularite"] = float(np.clip(row["regularite"] + (ratio - cur), 0, 1))
    if hausse_ca_pct is not None:
        growth = math.log(max(0.05, 1 + hausse_ca_pct / 100))
        row["ca_mensuel_rel"] = float(row["ca_mensuel_rel"] + growth)
        row["tendance_30j"] = float(np.clip(row["tendance_30j"] + growth, -3, 2))
    for f in ("taux_rejet_rel", "jours_actifs_rel", "ca_mensuel_rel", "rejet_30j_rel", "actifs_30j_rel", "tendance_30j"):
        row[f] = float(np.clip(row[f], lo[f][0] - 0.5, hi[f][1] + 0.5))
    p = float(_predict(pd.DataFrame([row]))[0])
    return {"score": int(round(100 * p)), "score_actuel": int(round(100 * base)), "ecart": int(round(100 * p)) - int(round(100 * base)),
            "tranche": band(int(round(100 * p))), "credit_accorde": int(p >= 0.5)}


def portfolio(conn: sqlite3.Connection, as_of: pd.Timestamp) -> list[dict]:
    """Score de tous les commerçants validés (espace administrateur), sans le détail des explications."""
    key = ("portfolio", pd.Timestamp(as_of), _version(conn, None))
    if key in _STATE["cache"]:
        return _STATE["cache"][key]
    merchants = [dict(r) for r in conn.execute(
        "SELECT merchant_id, business_name, category, city FROM merchants WHERE approval_status = 'approved' ORDER BY business_name")]
    feats = features_for(conn, as_of, [m["merchant_id"] for m in merchants])
    probs = dict(zip(feats.index, _predict(feats))) if len(feats) else {}
    out = []
    for m in merchants:
        mid = m["merchant_id"]
        if mid not in feats.index:
            out.append({**m, "score": None, "statut": "insuffisant", "fiabilite": "faible", "alertes": ["historique_insuffisant"]})
            continue
        row = feats.loc[mid]
        g = _guards(row)
        item = {**m, **{k: g[k] for k in ("statut", "fiabilite", "alertes")}, "score": None,
                "ca_mensuel": round(float(row["_ca_mensuel"])), "taux_rejet": round(float(row["_taux_rejet"]), 4)}
        if g["statut"] != "insuffisant":
            s = int(round(100 * float(probs[mid])))
            item.update(score=s, tranche=band(s), credit_accorde=int(s >= 50),
                        avis="verification" if g.get("verification") else ("favorable" if s >= 50 else "defavorable"))
        out.append(item)
    _STATE["cache"][key] = out
    return out


def model_card() -> dict:
    """Ce qu'il faut savoir du modèle (affiché au commerçant et à l'administrateur)."""
    a = artifact()
    return {k: a[k] for k in ("version", "entraine_le", "modele", "modele_nom", "calibration", "jeu", "etiquette", "comparaison",
                              "test", "importances", "controle", "seuils") if k in a}
