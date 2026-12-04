"""Credit scoring Merchant Pay, de bout en bout : du CSV aux 7 colonnes du cahier des charges jusqu'au modèle .pkl.

Depuis le dossier backend :

    python scripts/credit_scoring.py              tout refaire : jeu augmenté, étiquette K-Means, entraînement, export
    python scripts/credit_scoring.py --existant   réutiliser data/credit/transactions_credit.csv

Étapes (le détail de chaque étape est dans app/credit/) :

  1. Jeu de données augmenté (generate.py) : CSV aux 7 colonnes exactes (transaction_id, merchant_id, transaction_date,
     amount, payment_channel, transaction_status, merchant_category), trié chronologiquement, 300 commerçants
     équilibrés entre profils réguliers (150) et fragiles (150), calibré sur le jeu officiel du challenge.
  2. Regroupement par merchant_id (features.py) : 20 indicateurs par commerçant, chacun comparé à sa catégorie
     (équité entre secteurs) et corrigé de la saison (Aïd, été, rentrée).
  3. Variable résultat sans historique de remboursement (label.py) : K-Means (k = 2) sur le chiffre d'affaires accepté,
     les jours actifs et le taux de rejet, mesurés APRÈS la période d'observation ; une seule étiquette credit_accorde
     par merchant_id, 50 % de 1 et 50 % de 0.
  4. Entraînement (train.py) : régression logistique, forêt aléatoire, gradient boosting et extra trees comparés en
     validation croisée à 5 plis ; le meilleur (AUC) est calibré : score de confiance sur 100 = 100 × probabilité.
  5. Évaluation sur 25 % des commerçants jamais vus : exactitude, précision, rappel, F1, AUC, Brier, matrice de confusion.
  6. Export : models/credit_model.pkl et models/credit_report.json, chargés par le backend (app/credit/service.py).
  7. Exemple : score de quelques commerçants avec le modèle exporté, rechargé comme le fait le serveur.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402

from app import config  # noqa: E402
from app.credit import features as F  # noqa: E402
from app.credit.demo import DEMO_IDS  # noqa: E402
from app.credit.generate import COLUMNS, END, START, generate, load_transactions, write  # noqa: E402
from app.credit.train import run  # noqa: E402


def title(n: int, text: str) -> None:
    print(f"\n{n}. {text}")


def main(argv: list[str]) -> int:
    title(1, "Jeu de données augmenté")
    if "--existant" in argv and (config.CREDIT_DATA_DIR / "transactions_credit.csv").exists():
        tx = load_transactions()
        print(f"   Réutilisé : {config.CREDIT_DATA_DIR / 'transactions_credit.csv'}")
    else:
        app_ids = set(pd.read_csv(config.MERCHANTS_CSV)["merchant_id"]) if config.MERCHANTS_CSV.exists() else set()
        tx, meta = generate(exclude_ids=app_ids | DEMO_IDS)
        write(tx, meta)
        familles = meta.groupby("famille").size().to_dict()
        print(f"   {len(tx):,} transactions, {tx['merchant_id'].nunique()} commerçants "
              f"({familles.get('regulier', 0)} réguliers, {familles.get('fragile', 0)} fragiles), "
              f"du {pd.Timestamp(START):%d/%m/%Y} au {pd.Timestamp(END):%d/%m/%Y}".replace(",", " "))
    assert list(tx.columns) == COLUMNS, "les 7 colonnes du cahier des charges, dans l'ordre"
    assert tx["transaction_date"].is_monotonic_increasing, "trié chronologiquement"
    print(f"   Colonnes : {', '.join(COLUMNS)}")
    print(f"   Statuts : {', '.join(f'{k} {v:.0%}' for k, v in tx['transaction_status'].value_counts(normalize=True).items())}")

    title(2, "Regroupement par merchant_id, étiquette K-Means, entraînement et évaluation")
    report = run(tx, verbose=True)

    title(3, "Indicateurs les plus utiles au modèle (baisse d'AUC par permutation)")
    for x in report["importances"][:6]:
        print(f"   {x['indicateur']:<22} {100 * x['importance']:.1f} pt")

    title(4, "Le modèle exporté, rechargé comme par le backend")
    art = joblib.load(config.CREDIT_MODEL)
    profils = pd.read_csv(config.CREDIT_DATA_DIR / "profils_credit.csv").set_index("merchant_id")
    labels = pd.read_csv(config.CREDIT_DATA_DIR / "etiquettes_credit.csv").set_index("merchant_id")["credit_accorde"]
    sample = pd.concat([profils[labels.reindex(profils.index) == 1].head(3), profils[labels.reindex(profils.index) == 0].head(3)])
    proba = art["model"].predict_proba(sample[art["features"]])[:, 1]
    for mid, p in zip(sample.index, proba):
        print(f"   {mid} : score de confiance {round(100 * p):>3}/100 → prédit credit_accorde = {int(p >= 0.5)} "
              f"(étiquette K-Means : {int(labels[mid])})")
    print(f"\n   Fichiers : {config.CREDIT_MODEL}, {config.CREDIT_REPORT}")
    print(f"   Données : {config.CREDIT_DATA_DIR}/transactions_credit.csv, etiquettes_credit.csv, profils_credit.csv")
    print(f"   Indicateurs utilisés par le modèle : {len(art['features'])} ({', '.join(F.CORE)} servent aussi à l'étiquette)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
