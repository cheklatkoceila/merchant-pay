"""Étiquette « crédit accordé » sans historique de remboursement : apprentissage non supervisé (K-Means).

Pour chaque commerçant, trois indicateurs de santé sont mesurés sur la fenêtre de performance (1er octobre - 22 novembre),
c'est-à-dire APRÈS la fenêtre d'observation que verra le modèle :
- l'encaissé accepté par mois, comparé à la médiane de sa catégorie (logarithme) ;
- la part des jours avec au moins une vente acceptée ;
- le taux de transactions rejetées.

Les indicateurs sont centrés-réduits, puis K-Means (k = 2) sépare deux groupes. Le groupe « sain » est celui dont le
centre a le meilleur bilan (plus d'encaissé, plus de jours actifs, moins de rejets). Pour obtenir exactement 50 % de 1
et 50 % de 0 au niveau des commerçants, chacun reçoit une marge = distance au centre fragile - distance au centre sain,
et la moitié aux marges les plus élevées reçoit credit_accorde = 1. Une seule étiquette par merchant_id, reportée
telle quelle sur toutes ses transactions."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from . import features as F

SEED = 42


def label(core: pd.DataFrame, seed: int = SEED) -> tuple[pd.DataFrame, dict]:
    """core : indicateurs F.CORE par commerçant (fenêtre de performance). Renvoie (étiquettes, résumé de la méthode)."""
    x = core[F.CORE].to_numpy(dtype=float)
    scaler = StandardScaler().fit(x)
    z = scaler.transform(x)
    km = KMeans(n_clusters=2, n_init=25, random_state=seed).fit(z)
    centers = km.cluster_centers_
    # Bilan de santé d'un centre : + encaissé, + jours actifs, - rejets
    health = centers[:, 0] + centers[:, 1] - centers[:, 2]
    good = int(np.argmax(health))
    d_good = np.linalg.norm(z - centers[good], axis=1)
    d_bad = np.linalg.norm(z - centers[1 - good], axis=1)
    margin = d_bad - d_good
    order = np.argsort(-margin, kind="mergesort")
    y = np.zeros(len(core), dtype=int)
    y[order[: len(core) // 2]] = 1
    raw = (km.labels_ == good).astype(int)
    out = core[F.CORE].copy()
    out["cluster_kmeans"] = raw
    out["marge"] = margin
    out["credit_accorde"] = y
    centers_raw = scaler.inverse_transform(centers)
    summary = {
        "methode": "K-Means (k = 2) sur indicateurs centrés-réduits, puis partage à la médiane de la marge",
        "indicateurs": F.CORE,
        "centre_sain": dict(zip(F.CORE, np.round(centers_raw[good], 4).tolist())),
        "centre_fragile": dict(zip(F.CORE, np.round(centers_raw[1 - good], 4).tolist())),
        "taille_groupe_sain_kmeans": int(raw.sum()),
        "accord_kmeans_etiquette": float((raw == y).mean()),
        "part_credit_accorde": float(y.mean()),
        "commercants": int(len(y)),
    }
    return out, summary
