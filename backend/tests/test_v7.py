"""Version 7 : calcul de la probabilité d'obtenir un crédit à la demande (données lues, conseils, étiquette K-Means),
activités multiples avec vue globale, résumé en un clic (fr, en, ar), alertes par e-mail envoyées et suivies."""
import pytest

from app import config, mailer

from .conftest import admin_login, login


def _capture(monkeypatch, sender="alertes.merchantpay@gmail.com"):
    sent = []
    monkeypatch.setattr(mailer, "smtp_configured", lambda: True)
    monkeypatch.setattr(mailer, "_send", lambda to, subject, text, body: sent.append({"to": to, "subject": subject, "text": text, "html": body}))
    monkeypatch.setattr(config, "SMTP_FROM", sender)
    monkeypatch.setattr(config, "SMTP_USER", sender)
    return sent


# ----------------------------------------------------------------------------- crédit : calcul à la demande

def test_credit_calculation_on_demand(client):
    h = login(client, "MER-7304")
    assert client.post("/api/credit/calcul", headers=h).status_code == 402  # réservé aux abonnés
    assert client.post("/api/abonnement/essai", headers=h).status_code == 200
    before = client.get("/api/credit", headers=h).json()
    assert before["abonnement"]["acces"] and before["credit"] is None and before["dernier_calcul"] is None  # rien sans clic

    r = client.post("/api/credit/calcul", headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    col, c = j["collecte"], j["credit"]
    # les données lues : transactions de la fenêtre d'observation, par statut et par canal
    assert col["transactions"] > 0 and col["transactions"] == sum(v["nb"] for v in col["statuts"].values())
    assert col["debut"] == c["fenetre"][0] and col["fin"] == c["fenetre"][1]
    assert col["indicateurs"] == 20 and col["reference"]["commercants"] == 300 and col["reference"]["categorie"] > 0
    assert all(ch["libelle"] for ch in col["canaux"]) and abs(sum(ch["part"] for ch in col["canaux"]) - 1) < 0.01
    # le résultat : probabilité, étiquette, les 20 indicateurs comparés aux deux profils, la place K-Means
    assert 0 <= c["probabilite"] <= 1 and c["score"] == round(100 * c["probabilite"]) and c["credit_accorde"] in (0, 1)
    assert len(c["donnees"]) == 20 and {d["theme"] for d in c["donnees"]} == {"volume", "qualite", "regularite", "recent", "canaux", "controle"}
    assert sum(d["kmeans"] for d in c["donnees"]) == 3
    assert all(d["etat"] in ("favorable", "intermediaire", "defavorable", "neutre", "egal", "alerte", "normal") for d in c["donnees"])
    assert c["segmentation"]["groupe"] in ("sain", "fragile") and set(c["segmentation"]["valeurs"]) == {"ca_mensuel_rel", "jours_actifs_rel", "taux_rejet_rel"}
    assert j["calcul"]["score"] == c["score"] and j["calculs"][0]["id"] == j["calcul"]["id"]

    after = client.get("/api/credit", headers=h).json()
    assert after["dernier_calcul"]["id"] == j["calcul"]["id"] and after["credit"]["score"] == c["score"]
    assert after["nouvelles_transactions"] == 0 and after["collecte"]["transactions"] == col["transactions"]
    client.post("/api/credit/calcul", headers=h)
    assert len(client.get("/api/credit", headers=h).json()["calculs"]) == 2  # historique des calculs


def test_credit_plan_for_low_score(client):
    """Commerce en déclin : score faible, un plan chiffré sur les leviers prioritaires."""
    h = login(client, "MER-7302")
    client.post("/api/abonnement/essai", headers=h)
    c = client.post("/api/credit/calcul", headers=h).json()["credit"]
    assert c["score"] < 50 and c["credit_accorde"] == 0 and c["explications"]["leviers"]
    plan = c["plan"]
    assert plan and 1 <= len(plan["indicateurs"]) <= 3 and plan["score"] > c["score"] and plan["gain"] == plan["score"] - c["score"]


def test_kmeans_segmentation_view(client):
    h = login(client, "MER-7304")
    s = client.get("/api/credit/segmentation", headers=h).json()
    assert s["disponible"] and s["commercants"] == 300 and len(s["points"]) == 300
    assert abs(s["part_accorde"] - 0.5) < 0.01 and 0.8 < s["accord_kmeans"] <= 1
    assert set(s["centre_sain"]) == set(s["criteres"]) and not any(k.startswith("_") for k in s)


def test_print_dossier_needs_a_calculation(client):
    h = login(client, "MER-2424")
    client.post("/api/abonnement/essai", headers=h)
    assert client.get("/api/credit", headers=h).json()["credit"] is None


# ----------------------------------------------------------------------------- activités multiples

@pytest.fixture(scope="module")
def owner(client):
    return login(client, "MER-1520")


def _add(client, h, **kw):
    body = {"nom": "Café des Arts", "categorie": "Food & Dining", "ville": "Alger", "historique_demo": True, "accepte_prix": True, **kw}
    return client.post("/api/activites", json=body, headers=h)


def test_add_activity_and_switch(client, owner):
    r = _add(client, owner, accepte_prix=False)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "prix_non_accepte"
    r = _add(client, owner)
    assert r.status_code == 201, r.text
    j = r.json()
    aid = j["activite"]["merchant_id"]
    assert j["transactions"] > 100 and [a["principal"] for a in j["activites"]] == [True, False]
    act = j["activites"][1]
    assert act["formule"]["statut"] == "actif" and act["formule"]["prix"] == config.ACTIVITY_PRICE_DA and act["accessible"]
    assert _add(client, owner).status_code == 409  # même nom
    pays = client.get("/api/activites", headers=owner).json()["paiements"]
    assert pays and pays[0]["amount_da"] == config.ACTIVITY_PRICE_DA and pays[0]["activity_id"] == aid

    # la même session affiche l'activité choisie (en-tête X-Activite) : ses données, pas celles du commerce principal
    h2 = {**owner, "X-Activite": aid}
    me = client.get("/api/commercant/moi", headers=h2).json()
    assert me["merchant_id"] == aid and me["activite"] and me["compte"]["merchant_id"] == "MER-1520"
    assert me["email"] == client.get("/api/commercant/moi", headers=owner).json()["email"]  # réglages du compte
    d1 = client.get("/api/tableau-de-bord", headers=owner).json()["indicateurs"]["montant_encaisse"]
    d2 = client.get("/api/tableau-de-bord", headers=h2).json()["indicateurs"]["montant_encaisse"]
    assert d1 != d2 and d2 > 0
    # une activité n'ouvre jamais de session à elle seule
    assert client.post("/api/auth/connexion", json={"identifiant": aid, "mot_de_passe": "demo1234"}).status_code == 401


def test_activity_of_another_account_is_ignored(client, owner):
    aid = client.get("/api/activites", headers=owner).json()["activites"][1]["merchant_id"]
    other = login(client, "MER-2424")
    me = client.get("/api/commercant/moi", headers={**other, "X-Activite": aid}).json()
    assert me["merchant_id"] == "MER-2424" and not me["activite"]
    assert client.post(f"/api/activites/{aid}/resilier", headers=other).status_code == 404


def test_account_settings_shared_by_activities(client, owner, monkeypatch):
    sent = _capture(monkeypatch)
    aid = client.get("/api/activites", headers=owner).json()["activites"][1]["merchant_id"]
    h2 = {**owner, "X-Activite": aid}
    # réglages d'alerte faits depuis l'activité : enregistrés sur le compte, valables pour toutes les activités
    r = client.put("/api/commercant/moi", json={"notif_email": True, "alert_email": "rihla.gerant@gmail.com"}, headers=h2)
    assert r.status_code == 200, r.text
    assert client.get("/api/commercant/moi", headers=owner).json()["alert_email"] == "rihla.gerant@gmail.com"
    envoi = r.json()["envoi_alertes"]
    assert envoi["resultat"] == "email" and envoi["adresse"] == "rihla.gerant@gmail.com" and envoi["message"]
    assert sent and all(m["to"] == "rihla.gerant@gmail.com" for m in sent)
    # l'objet nomme le commerce concerné : on sait de quelle activité parle l'alerte
    names = {"Agence Rihla Tours", "Café des Arts"}
    assert all(any(n in m["subject"] for n in names) for m in sent)
    # les champs du commerce, eux, restent propres à l'activité
    client.put("/api/commercant/moi", json={"city": "Oran"}, headers=h2)
    assert client.get("/api/commercant/moi", headers=h2).json()["city"] == "Oran"
    assert client.get("/api/commercant/moi", headers=owner).json()["city"] != "Oran"


def test_credit_subscription_covers_activities(client, owner):
    aid = client.get("/api/activites", headers=owner).json()["activites"][1]["merchant_id"]
    h2 = {**owner, "X-Activite": aid}
    assert not client.get("/api/credit", headers=h2).json()["abonnement"]["acces"]
    client.post("/api/abonnement/essai", headers=owner)
    assert client.get("/api/credit", headers=h2).json()["abonnement"]["acces"]  # l'abonnement du titulaire
    c = client.post("/api/credit/calcul", headers=h2).json()
    assert c["collecte"]["transactions"] > 0  # calculé sur les transactions de l'activité
    over = client.get("/api/activites/synthese", headers=owner).json()
    act = next(a for a in over["activites"] if a["merchant_id"] == aid)
    assert act["credit"]["score"] == c["credit"]["score"]


def test_global_overview_adds_up(client, owner):
    s = client.get("/api/activites/synthese", headers=owner).json()
    items, tot = s["activites"], s["total"]
    assert len(items) == 2
    assert abs(tot["montant_encaisse"] - sum(a["indicateurs"]["montant_encaisse"] for a in items)) < 1
    assert tot["nb_transactions"] == sum(a["indicateurs"]["nb_transactions"] for a in items)
    assert abs(sum(a["part"] for a in items) - 1) < 0.01 and s["meilleure"] in {a["merchant_id"] for a in items}
    assert s["mensuel"] and all(set(m["valeurs"]) <= {a["merchant_id"] for a in items} for m in s["mensuel"])


@pytest.mark.parametrize("lang,word", [("fr", "activités"), ("en", "businesses"), ("ar", "أنشطتك")])
def test_summaries_in_three_languages(client, owner, lang, word):
    g = client.get("/api/resume?contexte=global", headers={**owner, "X-Lang": lang}).json()
    assert word in g["titre"] and len(g["paragraphes"]) >= 2 and len(g["points"]) == 2
    d = client.get("/api/resume?contexte=tableau", headers={**owner, "X-Lang": lang}).json()
    assert d["contexte"] == "tableau" and d["paragraphes"] and d["points"]
    assert "(s)" not in " ".join(g["paragraphes"])  # pluriels accordés


def test_cancel_and_resume_activity(client, owner):
    aid = client.get("/api/activites", headers=owner).json()["activites"][1]["merchant_id"]
    r = client.post(f"/api/activites/{aid}/resilier", headers=owner).json()
    act = next(a for a in r["activites"] if a["merchant_id"] == aid)
    assert act["formule"]["statut"] == "resilie" and act["accessible"]  # ouverte jusqu'à la fin du mois payé
    r = client.post(f"/api/activites/{aid}/reprendre", headers=owner).json()
    assert next(a for a in r["activites"] if a["merchant_id"] == aid)["formule"]["statut"] == "actif"


def test_activity_limit(client, monkeypatch):
    monkeypatch.setattr(config, "ACTIVITY_MAX", 1)
    h = login(client, "MER-1488")
    assert _add(client, h, nom="Annexe 1", historique_demo=False).status_code == 201
    r = _add(client, h, nom="Annexe 2", historique_demo=False)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "activites_max"


def test_admin_sees_activity_owner_and_revenue(client, owner):
    a = admin_login(client)
    aid = client.get("/api/activites", headers=owner).json()["activites"][1]["merchant_id"]
    items = client.get("/api/admin/commercants?statut=approved", headers=a).json()["items"]
    row = next((m for m in items if m["merchant_id"] == aid), None)
    assert row and row["owner_id"] == "MER-1520"
    act = client.get("/api/admin/credit", headers=a).json()["activites"]
    assert act["actives"] >= 1 and act["revenu_mensuel"] >= config.ACTIVITY_PRICE_DA and act["encaisse"] >= config.ACTIVITY_PRICE_DA


# ----------------------------------------------------------------------------- alertes par e-mail

def test_alerts_sent_when_enabled_and_status_kept(client, monkeypatch):
    sent = _capture(monkeypatch)
    h = login(client, "MER-1409")
    r = client.put("/api/commercant/moi", json={"notif_email": True, "alert_email": "horizon.evasion@gmail.com"}, headers=h).json()
    assert r["envoi_alertes"]["resultat"] in ("email", "rien")
    info = client.get("/api/commercant/moi", headers=h).json()["alertes_email"]
    if r["envoi_alertes"]["resultat"] == "email":
        assert sent and info["dernier"]["resultat"] == "email" and info["dernier"]["adresse"] == "horizon.evasion@gmail.com"
    # envoi de test : toujours un e-mail, et l'état du dernier envoi suit
    t = client.post("/api/commercant/notifications/test", headers=h).json()
    assert t["envoi"] == "email" and t["alertes_email"]["dernier"]["resultat"] == "email"
    assert not info["meme_expediteur"]


def test_demo_address_and_same_sender_are_flagged(client, monkeypatch):
    _capture(monkeypatch, sender="moi.merchantpay@gmail.com")
    h = login(client, "MER-1434")
    r = client.put("/api/commercant/moi", json={"notif_email": True}, headers=h).json()
    assert r["envoi_alertes"]["resultat"] in ("demo", "rien")  # adresse de démonstration : rien ne peut arriver
    assert not r["alertes_email"]["livrable"]
    r = client.put("/api/commercant/moi", json={"alert_email": "Moi.MerchantPay@gmail.com"}, headers=h).json()
    assert r["alertes_email"]["livrable"] and r["alertes_email"]["meme_expediteur"]  # Gmail : boîte « Messages envoyés »
