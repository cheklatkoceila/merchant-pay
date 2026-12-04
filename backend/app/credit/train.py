"""Entraînement et export du modèle de score de crédit.

1. Les transactions sont regroupées par merchant_id : un profil par commerçant, calculé sur la fenêtre d'observation
   (1er mai - 30 septembre 2026) avec les 20 indicateurs de features.py.
2. L'étiquette credit_accorde vient de label.py (K-Means sur la fenêtre de performance, 1er octobre - 22 novembre) :
   le modèle apprend donc à prévoir la santé FUTURE d'un commerçant à partir de son passé, sans voir l'avenir.
3. Quatre modèles sont comparés en validation croisée stratifiée à 5 plis sur 75 % des commerçants : régression
   logistique, forêt aléatoire, gradient boosting, extra trees. Le meilleur (AUC) est calibré (méthode sigmoïde) pour
   que la probabilité soit fiable : score de confiance sur 100 = 100 × P(crédit accordé).
4. Évaluation sur les 25 % de commerçants jamais vus (exactitude, précision, rappel, F1, AUC, Brier, matrice de
   confusion), puis réentraînement sur tous les commerçants et export (.pkl) avec ses métadonnées.

Depuis le dossier backend : python -m app.credit train   (ou build pour régénérer aussi le jeu de données)"""
from __future__ import annotations

import json
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, brier_score_loss, confusion_matrix, f1_score, precision_score, recall_score,
                             roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, cross_validate, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .. import config
from . import features as F
from .generate import END, OBS_END, PERF_START, START
from .label import label

SEED = 42
VERSION = "credit-1.0.0"

CANDIDATES = {
    "regression_logistique": make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=5000)),
    "foret_aleatoire": RandomForestClassifier(n_estimators=400, min_samples_leaf=2, max_features="sqrt", random_state=SEED, n_jobs=1),
    "gradient_boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.06, max_iter=300, l2_regularization=1.0, random_state=SEED),
    "extra_trees": ExtraTreesClassifier(n_estimators=500, min_samples_leaf=2, random_state=SEED, n_jobs=1),
}
NAMES = {"regression_logistique": "Régression logistique", "foret_aleatoire": "Forêt aléatoire (Random Forest)",
         "gradient_boosting": "Gradient boosting (HistGradientBoosting)", "extra_trees": "Extra Trees"}


def build_dataset(tx: pd.DataFrame) -> dict:
    """Profils par commerçant (fenêtre d'observation) et étiquette K-Means (fenêtre de performance)."""
    df = F.prepare(tx)
    ref = F.Reference.build(tx)
    first_seen = df.groupby("merchant_id")["transaction_date"].min()
    obs_start, obs_end = pd.Timestamp(START), pd.Timestamp(OBS_END)
    perf_start, perf_end = pd.Timestamp(PERF_START), pd.Timestamp(END)
    feats = F.compute(df, obs_start, obs_end, ref.stats(obs_start, obs_end), first_seen)
    core = F.compute(df, perf_start, perf_end, ref.stats(perf_start, perf_end), first_seen)[F.CORE].reindex(feats.index)
    # Aucun paiement pendant la fenêtre de performance : le pire cas sur les trois indicateurs
    core = core.fillna({"ca_mensuel_rel": -5.0, "jours_actifs_rel": -1.0, "taux_rejet_rel": float(core["taux_rejet_rel"].max())})
    labels, summary = label(core)
    return {"ref": ref, "features": feats, "core": core, "labels": labels, "label_summary": summary}


def _metrics(y: np.ndarray, p: np.ndarray) -> dict:
    pred = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "exactitude": round(float(accuracy_score(y, pred)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "rappel": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y, pred, zero_division=0)), 4),
        "auc": round(float(roc_auc_score(y, p)), 4),
        "brier": round(float(brier_score_loss(y, p)), 4),
        "matrice_confusion": {"vrais_refus": int(tn), "faux_accords": int(fp), "faux_refus": int(fn), "vrais_accords": int(tp)},
    }


def train(data: dict, verbose: bool = True, only: str | None = None) -> dict:
    X = data["features"][F.FEATURES]
    y = data["labels"]["credit_accorde"].reindex(X.index).to_numpy()
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, stratify=y, random_state=SEED)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    table = {}
    previous = json.loads(config.CREDIT_REPORT.read_text(encoding="utf-8")) if only and config.CREDIT_REPORT.exists() else {}
    if only:  # reconstruction rapide : la comparaison du dernier entraînement complet est conservée
        table = previous.get("comparaison") or {only: {"nom": NAMES[only]}}
    for key, est in CANDIDATES.items():
        if only:
            continue
        r = cross_validate(clone(est), X_tr, y_tr, cv=cv, scoring=["roc_auc", "accuracy", "f1", "neg_brier_score"])
        table[key] = {
            "nom": NAMES[key],
            "auc": round(float(r["test_roc_auc"].mean()), 4), "auc_ecart_type": round(float(r["test_roc_auc"].std()), 4),
            "exactitude": round(float(r["test_accuracy"].mean()), 4), "f1": round(float(r["test_f1"].mean()), 4),
            "brier": round(float(-r["test_neg_brier_score"].mean()), 4),
        }
        if verbose:
            print(f"  {NAMES[key]:45s} AUC {table[key]['auc']:.3f} ± {table[key]['auc_ecart_type']:.3f}   "
                  f"exactitude {table[key]['exactitude']:.3f}   F1 {table[key]['f1']:.3f}   Brier {table[key]['brier']:.3f}")
    best = only or max(table, key=lambda k: (table[k]["auc"], -table[k]["brier"]))
    calibrated = CalibratedClassifierCV(clone(CANDIDATES[best]), method="sigmoid", cv=5).fit(X_tr, y_tr)
    p_te = calibrated.predict_proba(X_te)[:, 1]
    test = _metrics(y_te, p_te)
    if only and previous.get("importances"):
        importances = previous["importances"]
    else:
        imp = permutation_importance(calibrated, X_te, y_te, scoring="roc_auc", n_repeats=20, random_state=SEED)
        importances = sorted(({"indicateur": f, "importance": round(float(m), 4), "ecart_type": round(float(s), 4)}
                              for f, m, s in zip(F.FEATURES, imp.importances_mean, imp.importances_std)),
                             key=lambda d: -d["importance"])
    # Prédictions hors échantillon de chaque commerçant (5 plis) : contrôle par profil de génération et des garde-fous
    oof = None if only else cross_val_predict(CalibratedClassifierCV(clone(CANDIDATES[best]), method="sigmoid", cv=5), X, y, cv=cv,
                                              method="predict_proba")[:, 1]
    # Modèle déployé : même choix, calibré et réentraîné sur tous les commerçants
    final = CalibratedClassifierCV(clone(CANDIDATES[best]), method="sigmoid", cv=5).fit(X, y)
    good, bad = X[y == 1], X[y == 0]
    return {
        "model": final,
        "best": best,
        "cv": table,
        "test": test,
        "test_size": int(len(y_te)),
        "train_size": int(len(y_tr)),
        "importances": importances,
        "medianes_accorde": {f: float(good[f].median()) for f in F.FEATURES},
        "medianes_refuse": {f: float(bad[f].median()) for f in F.FEATURES},
        "bornes": {f: [float(X[f].quantile(0.01)), float(X[f].quantile(0.99))] for f in F.FEATURES},
        "oof": None if oof is None else pd.Series(oof, index=X.index),
    }


def audit(data: dict, oof: pd.Series) -> dict:
    """Résultats hors échantillon par profil de génération, et efficacité des garde-fous contre les auto-transactions."""
    from .service import NIGHT_ALERT, ROUND_ALERT
    path = config.CREDIT_DATA_DIR / "profils_generation.csv"
    if oof is None:  # reconstruction rapide : on garde le contrôle du dernier entraînement complet
        if config.CREDIT_REPORT.exists():
            return json.loads(config.CREDIT_REPORT.read_text(encoding="utf-8")).get("controle", {})
        return {}
    if not path.exists():
        return {}
    meta = pd.read_csv(path).set_index("merchant_id").reindex(oof.index)
    f = data["features"].reindex(oof.index)
    y = data["labels"]["credit_accorde"].reindex(oof.index)
    flagged = (f["ronds_excess"] >= ROUND_ALERT) | (f["nuit_excess"] >= NIGHT_ALERT)
    rows = []
    for prof, idx in meta.groupby("profil").groups.items():
        rows.append({"profil": prof, "famille": meta.loc[idx, "famille"].iloc[0], "commercants": int(len(idx)),
                     "part_accordes": round(float(y[idx].mean()), 3), "score_moyen": round(float(100 * oof[idx].mean()), 1),
                     "exactitude": round(float(((oof[idx] >= 0.5).astype(int) == y[idx]).mean()), 3),
                     "signales_atypiques": int(flagged[idx].sum())})
    fraud = meta["profil"].eq("gonflement")
    return {
        "par_profil": sorted(rows, key=lambda r: (r["famille"], -r["part_accordes"])),
        "gonflements": {"commercants": int(fraud.sum()), "scores_defavorables": int(((oof < 0.5) & fraud).sum()),
                        "signales_par_les_garde_fous": int((flagged & fraud).sum()),
                        "fausses_alertes_autres_profils": int((flagged & ~fraud).sum())},
        "exactitude_hors_echantillon": round(float(((oof >= 0.5).astype(int) == y).mean()), 4),
        "auc_hors_echantillon": round(float(roc_auc_score(y, oof)), 4),
    }


def export(tx: pd.DataFrame, data: dict, result: dict) -> dict:
    """Écrit le modèle (.pkl), le rapport (JSON), les étiquettes et les profils d'entraînement (CSV)."""
    config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    config.CREDIT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    labels = data["labels"].copy()
    labels.insert(0, "merchant_category", data["features"]["categorie"].reindex(labels.index))
    labels = labels.rename(columns={"ca_mensuel_rel": "ca_accepte_vs_categorie", "jours_actifs_rel": "jours_actifs_vs_categorie",
                                    "taux_rejet_rel": "taux_rejet_vs_categorie"})
    labels.round(4).to_csv(config.CREDIT_DATA_DIR / "etiquettes_credit.csv", index_label="merchant_id")
    profiles = data["features"][["categorie", *F.FEATURES]].copy()
    profiles["credit_accorde"] = data["labels"]["credit_accorde"]
    profiles.round(4).to_csv(config.CREDIT_DATA_DIR / "profils_credit.csv", index_label="merchant_id")
    report = {
        "version": VERSION,
        "entraine_le": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "scikit_learn": sklearn.__version__,
        "modele": result["best"],
        "modele_nom": NAMES[result["best"]],
        "calibration": "sigmoïde (Platt), validation croisée à 5 plis",
        "jeu": {
            "transactions": int(len(tx)), "commercants": int(tx["merchant_id"].nunique()),
            "periode": [str(START), str(END)], "observation": [str(START), str(OBS_END)], "performance": [str(PERF_START), str(END)],
            "entrainement": result["train_size"], "test": result["test_size"],
        },
        "etiquette": data["label_summary"],
        "comparaison": result["cv"],
        "test": result["test"],
        "importances": result["importances"],
        "controle": audit(data, result["oof"]),
        "indicateurs": F.FEATURES,
        "seuils": {"decision": 50, "tranches": [40, 60, 80]},
    }
    artifact = {**report, "model": result["model"], "features": F.FEATURES, "reference": data["ref"],
                "medianes_accorde": result["medianes_accorde"], "medianes_refuse": result["medianes_refuse"],
                "bornes": result["bornes"]}
    joblib.dump(artifact, config.CREDIT_MODEL, compress=3)
    config.CREDIT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def run(tx: pd.DataFrame, verbose: bool = True, only: str | None = None) -> dict:
    data = build_dataset(tx)
    if verbose:
        s = data["label_summary"]
        print(f"Étiquette K-Means : {s['commercants']} commerçants, {s['part_credit_accorde']:.0%} « crédit accordé », "
              f"accord avec les groupes K-Means bruts {s['accord_kmeans_etiquette']:.1%}")
        print("Validation croisée (5 plis, 75 % des commerçants) :")
    result = train(data, verbose, only)
    report = export(tx, data, result)
    if verbose:
        t = report["test"]
        print(f"Retenu : {report['modele_nom']}, calibré. Test sur {report['jeu']['test']} commerçants jamais vus : "
              f"exactitude {t['exactitude']:.1%}, précision {t['precision']:.1%}, rappel {t['rappel']:.1%}, "
              f"F1 {t['f1']:.3f}, AUC {t['auc']:.3f}, Brier {t['brier']:.3f}")
        print(f"Modèle : {config.CREDIT_MODEL}")
    return report


def rebuild() -> dict:
    """Modèle reconstruit au démarrage si le fichier .pkl manque ou vient d'une autre version de scikit-learn :
    même jeu de données, même type de modèle que le dernier rapport, sans refaire toute la comparaison."""
    from .generate import generate, load_transactions, write
    if (config.CREDIT_DATA_DIR / "transactions_credit.csv").exists():
        tx = load_transactions()
    else:
        from .demo import DEMO_IDS
        ids = set(pd.read_csv(config.MERCHANTS_CSV)["merchant_id"]) if config.MERCHANTS_CSV.exists() else set()
        tx, meta = generate(exclude_ids=ids | DEMO_IDS)
        write(tx, meta)
    best = "foret_aleatoire"
    if config.CREDIT_REPORT.exists():
        best = json.loads(config.CREDIT_REPORT.read_text(encoding="utf-8")).get("modele", best)
    return run(tx, verbose=False, only=best if best in CANDIDATES else "foret_aleatoire")
