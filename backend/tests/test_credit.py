"""Module complémentaire Merchant Pay Crédit : jeu de données, étiquette K-Means, modèle, abonnement, API et garde-fous."""
import json
import re

import pandas as pd
import pytest

from app import config
from app.credit import features as F
from app.credit import service
from app.credit.generate import COLUMNS, END, OBS_END, START

from .conftest import admin_login, login

ID = re.compile(r"^TXN-\d{8}$")


@pytest.fixture(scope="module")
def dataset():
    return pd.read_csv(config.CREDIT_DATA_DIR / "transactions_credit.csv", parse_dates=["transaction_date"])


@pytest.fixture(scope="module")
def labels():
    return pd.read_csv(config.CREDIT_DATA_DIR / "etiquettes_credit.csv")


# --------------------------------------------------------------------------- jeu de données
def test_dataset_has_exactly_the_seven_columns_sorted(dataset):
    assert list(dataset.columns) == COLUMNS == ["transaction_id", "merchant_id", "transaction_date", "amount", "payment_channel",
                                                "transaction_status", "merchant_category"]
    assert dataset["transaction_date"].is_monotonic_increasing
    assert dataset["transaction_id"].is_unique and dataset["transaction_id"].str.match(ID.pattern).all()
    assert dataset["transaction_date"].min().date() == START and dataset["transaction_date"].max().date() == END
    assert set(dataset["transaction_status"]) == {"Accepted", "Declined", "Cancelled", "Refunded"}
    assert dataset["merchant_id"].nunique() == 300 and (dataset["amount"] > 0).all()
    # aucun commerçant de l'application dans le jeu d'entraînement
    app_ids = set(pd.read_csv(config.MERCHANTS_CSV)["merchant_id"])
    assert not app_ids & set(dataset["merchant_id"])


def test_profiles_are_balanced():
    meta = pd.read_csv(config.CREDIT_DATA_DIR / "profils_generation.csv")
    assert meta["famille"].value_counts().to_dict() == {"regulier": 150, "fragile": 150}


# --------------------------------------------------------------------------- étiquette
def test_label_is_balanced_and_one_per_merchant(dataset, labels):
    assert len(labels) == 300 and labels["merchant_id"].is_unique
    assert labels["credit_accorde"].value_counts().to_dict() == {0: 150, 1: 150}
    joined = dataset.merge(labels[["merchant_id", "credit_accorde"]], on="merchant_id", how="left", validate="many_to_one")
    assert joined["credit_accorde"].notna().all()
    assert (joined.groupby("merchant_id")["credit_accorde"].nunique() == 1).all()
    # le groupe « crédit accordé » est en meilleure santé sur les trois indicateurs de l'étiquette
    good, bad = labels[labels.credit_accorde == 1], labels[labels.credit_accorde == 0]
    assert good["ca_accepte_vs_categorie"].median() > bad["ca_accepte_vs_categorie"].median()
    assert good["jours_actifs_vs_categorie"].median() > bad["jours_actifs_vs_categorie"].median()
    assert good["taux_rejet_vs_categorie"].median() < bad["taux_rejet_vs_categorie"].median()


# --------------------------------------------------------------------------- modèle
def test_model_report_and_artifact():
    report = json.loads(config.CREDIT_REPORT.read_text(encoding="utf-8"))
    assert set(report["comparaison"]) == {"regression_logistique", "foret_aleatoire", "gradient_boosting", "extra_trees"}
    assert report["test"]["auc"] > 0.85 and report["test"]["exactitude"] > 0.8
    assert report["etiquette"]["part_credit_accorde"] == 0.5
    assert report["controle"]["gonflements"]["signales_par_les_garde_fous"] >= 0.8 * report["controle"]["gonflements"]["commercants"]
    a = service.artifact()
    assert a["features"] == F.FEATURES and 0 <= a["model"].predict_proba(pd.DataFrame([a["medianes_accorde"]]))[0, 1] <= 1


def test_same_features_in_training_and_in_the_app(dataset):
    """Les indicateurs recalculés par le code de l'application sont ceux sur lesquels le modèle a été entraîné."""
    profiles = pd.read_csv(config.CREDIT_DATA_DIR / "profils_credit.csv").set_index("merchant_id")
    ref = service.artifact()["reference"]
    start, end = pd.Timestamp(START), pd.Timestamp(OBS_END)
    sample = dataset[dataset["merchant_id"].isin(profiles.index[:5])]
    first = dataset.groupby("merchant_id")["transaction_date"].min()
    again = F.compute(sample, start, end, ref.stats(start, end), first)
    for mid in again.index:
        for f in F.FEATURES:
            assert again.loc[mid, f] == pytest.approx(profiles.loc[mid, f], abs=1e-3), (mid, f)


# --------------------------------------------------------------------------- abonnement et score du commerçant
def test_subscription_trial_score_and_simulation(client):
    h = login(client, "MER-2535")
    r = client.get("/api/credit", headers=h).json()
    assert r["abonnement"]["acces"] is False and "credit" not in r and r["offre"]["prix"] == config.CREDIT_PRICE_DA
    assert client.post("/api/credit/simulation", headers=h, json={"taux_rejet": 0.05}).status_code == 402
    s = client.post("/api/abonnement/essai", headers=h).json()
    assert s["statut"] == "essai" and s["acces"] and s["jours_restants"] == config.CREDIT_TRIAL_DAYS
    assert client.post("/api/abonnement/essai", headers=h).status_code == 409   # un seul essai par commerce
    c = client.post("/api/credit/calcul", headers=h).json()["credit"]  # calcul à la demande (bouton)
    assert 0 <= c["score"] <= 100 and c["avis"] == "favorable" and c["credit_accorde"] == 1 and c["fiabilite"] == "elevee"
    assert c["historique"] and c["historique"][-1]["score"] == c["score"] and c["financement"]["montant"] > 0
    assert {"leviers", "forces", "vigilance"} <= set(c["explications"])
    sim = client.post("/api/credit/simulation", headers=h, json={"taux_rejet": 0.40, "jours_actifs_mois": 12}).json()
    assert sim["score"] < c["score"] and sim["ecart"] < 0
    # résiliation pendant l'essai : l'accès reste ouvert jusqu'à la fin de l'essai ; puis abonnement
    s = client.post("/api/abonnement/resilier", headers=h).json()
    assert s["statut"] == "resilie" and s["acces"] and s["fin_acces"] == s["fin_essai"]
    s = client.post("/api/abonnement/souscrire", headers=h).json()
    assert s["statut"] == "actif" and s["prochain_prelevement"] == s["fin_essai"] and s["paiements"] == []


def test_subscription_without_trial_records_a_simulated_payment(client):
    h = login(client, "MER-5012")
    s = client.post("/api/abonnement/souscrire", headers=h).json()
    assert s["statut"] == "actif" and s["acces"] and len(s["paiements"]) == 1
    assert s["paiements"][0]["amount_da"] == config.CREDIT_PRICE_DA and s["paiements"][0]["method"] == "simulation"
    assert client.post("/api/abonnement/essai", headers=h).status_code == 409


def test_guardrails_on_demo_merchants(client):
    fraud = login(client, "MER-7301")
    client.post("/api/abonnement/essai", headers=fraud)
    c = client.post("/api/credit/calcul", headers=fraud).json()["credit"]
    assert c["avis"] == "verification" and c["fiabilite"] == "faible" and "montants_ronds" in c["alertes"]
    assert c["financement"] is None
    new = login(client, "MER-7303")
    client.post("/api/abonnement/essai", headers=new)
    c = client.post("/api/credit/calcul", headers=new).json()["credit"]
    assert c["statut"] == "provisoire" and c["fiabilite"] == "moyenne" and "historique_court" in c["alertes"]
    weak = login(client, "MER-7302")
    client.post("/api/abonnement/essai", headers=weak)
    c = client.post("/api/credit/calcul", headers=weak).json()["credit"]
    assert c["avis"] == "defavorable" and c["score"] < 50 and c["explications"]["leviers"]


def test_financing_request_and_bank_decision(client, admin):
    h = login(client, "MER-2535")
    r = client.post("/api/credit/demandes", headers=h, json={"montant": 1_500_000, "duree_mois": 12, "objet": "Nouveau four"})
    assert r.status_code == 201 and r.json()["demandes"][0]["status"] == "en_attente"
    assert client.post("/api/credit/demandes", headers=h, json={"montant": 900_000, "duree_mois": 6}).status_code == 409
    req = r.json()["demandes"][0]
    assert req["score"] is not None and req["model_decision"] == 1
    p = client.get("/api/admin/credit", headers=admin).json()
    rows = {x["merchant_id"]: x for x in p["portefeuille"]}
    assert rows["MER-7301"]["avis"] == "verification" and rows["MER-7303"]["statut"] == "provisoire"
    assert p["synthese"]["notes"] >= 34 and p["abonnements"]["actifs"] >= 1 and p["modele"]["test"]["auc"] > 0.85
    assert any(d["id"] == req["id"] and d["status"] == "en_attente" for d in p["demandes"])
    assert client.post(f"/api/admin/credit/demandes/{req['id']}/decision", headers=admin,
                       json={"decision": "refusee", "note": ""}).status_code == 422
    d = client.post(f"/api/admin/credit/demandes/{req['id']}/decision", headers=admin,
                    json={"decision": "accordee", "note": "Rendez-vous en agence jeudi"})
    assert d.status_code == 200 and d.json()["statut"] == "accordee"
    assert client.post(f"/api/admin/credit/demandes/{req['id']}/decision", headers=admin,
                       json={"decision": "refusee", "note": "x"}).status_code == 409
    mine = client.get("/api/credit", headers=h).json()["demandes"][0]
    assert mine["status"] == "accordee" and mine["admin_note"] == "Rendez-vous en agence jeudi"
    detail = client.get("/api/admin/credit/MER-7302", headers=admin).json()
    assert detail["credit"]["avis"] == "defavorable" and detail["commerce"]["nom"] == "Bazar Les Arcades"


def test_credit_routes_are_protected(client):
    assert client.get("/api/credit").status_code == 401
    assert client.get("/api/admin/credit").status_code == 401
    h = login(client, "MER-1106")
    assert client.get("/api/admin/credit", headers=h).status_code == 401


def test_new_merchant_without_history_has_no_score(client):
    adm = admin_login(client)
    body = {"owner_name": "Test Crédit", "business_name": "Commerce Neuf", "email": "neuf.credit@exemple.dz", "phone": "0550 11 22 33",
            "category": "Retail & Apparel", "city": "Alger", "address": "", "mot_de_passe": "Neuf2026x", "consentement": True}
    r = client.post("/api/admin/commercants", headers=adm, json=body)
    assert r.status_code in (200, 201), r.text
    h = login(client, "neuf.credit@exemple.dz", "Neuf2026x")
    client.post("/api/abonnement/essai", headers=h)
    c = client.post("/api/credit/calcul", headers=h).json()["credit"]  # calcul à la demande (bouton)
    assert c["score"] is None and c["statut"] == "insuffisant"
    assert client.post("/api/credit/demandes", headers=h, json={"montant": 100_000, "duree_mois": 6}).status_code == 409
