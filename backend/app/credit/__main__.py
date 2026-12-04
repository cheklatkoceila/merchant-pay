"""Commandes du module de crédit, depuis le dossier backend :

  python -m app.credit build     jeu de données synthétique + étiquettes K-Means + entraînement + export du modèle
  python -m app.credit train     réentraîne le modèle sur le jeu existant (data/credit/transactions_credit.csv)
  python -m app.credit joindre   écrit les transactions avec l'étiquette credit_accorde (jointure par merchant_id)
  python -m app.credit rapport   affiche les performances du modèle exporté
"""
from __future__ import annotations

import json
import sys

import pandas as pd

from .. import config


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "build"
    if cmd == "build":
        from .generate import generate, write
        from .train import run
        from .demo import DEMO_IDS
        app_ids = set(pd.read_csv(config.MERCHANTS_CSV)["merchant_id"]) if config.MERCHANTS_CSV.exists() else set()
        tx, meta = generate(exclude_ids=app_ids | DEMO_IDS)
        write(tx, meta)
        print(f"Jeu synthétique : {len(tx)} transactions, {tx['merchant_id'].nunique()} commerçants, "
              f"{tx['transaction_date'].min():%d/%m/%Y} → {tx['transaction_date'].max():%d/%m/%Y}")
        run(tx)
    elif cmd == "train":
        from .generate import load_transactions
        from .train import run
        run(load_transactions())
    elif cmd == "joindre":
        from .generate import load_transactions
        tx = load_transactions()
        labels = pd.read_csv(config.CREDIT_DATA_DIR / "etiquettes_credit.csv", usecols=["merchant_id", "credit_accorde"])
        out = tx.merge(labels, on="merchant_id", how="left", validate="many_to_one")
        out["transaction_date"] = out["transaction_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
        path = config.CREDIT_DATA_DIR / "transactions_credit_etiquetees.csv"
        out.to_csv(path, index=False, float_format="%.2f")
        print(f"{path} : {len(out)} lignes, {out.groupby('merchant_id')['credit_accorde'].nunique().max()} étiquette par commerçant")
    elif cmd == "rapport":
        print(json.dumps(json.loads(config.CREDIT_REPORT.read_text(encoding="utf-8")), ensure_ascii=False, indent=2))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
