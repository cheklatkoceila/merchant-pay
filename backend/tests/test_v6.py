"""Version 6 : alertes par e-mail envoyées tout de suite à l'adresse choisie, connexion de l'administration
inscrite au journal, prix public de l'option Crédit, compteur des demandes de financement, fenêtre de calcul réelle."""
import time

from app import config, mailer

from .conftest import admin_login, login


def _capture(monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "smtp_configured", lambda: True)
    monkeypatch.setattr(mailer, "_send", lambda to, subject, text, body: sent.append({"to": to, "subject": subject, "text": text, "html": body}))
    monkeypatch.setattr(config, "NOTIF_MINUTES", 2)  # active l'envoi immédiat en arrière-plan
    return sent


def _wait(sent, n=1, timeout=10.0):
    end = time.time() + timeout
    while len(sent) < n and time.time() < end:
        time.sleep(0.1)
    return sent


def test_alert_email_sent_at_once_to_chosen_address(client, monkeypatch):
    sent = _capture(monkeypatch)
    h = login(client, "MER-7302")
    r = client.put("/api/commercant/moi", json={"notif_email": True, "alert_email": "Gerant.Bazar@Gmail.com"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["alert_email"] == "gerant.bazar@gmail.com"
    _wait(sent)
    assert sent, "les alertes en cours doivent partir dès l'activation"
    mail = sent[0]
    assert mail["to"] == "gerant.bazar@gmail.com"
    assert mail["subject"].startswith("Merchant Pay")
    assert f"{config.APP_URL}/alertes" in mail["html"] and f"{config.APP_URL}/alertes" in mail["text"]
    me = client.get("/api/commercant/moi", headers=h).json()["alertes_email"]
    assert me["adresse"] == "gerant.bazar@gmail.com" and me["livrable"] and me["serveur"]

    # chaque alerte n'est envoyée qu'une fois : une nouvelle vérification n'envoie rien
    from app import notifications
    from app.db import connect
    conn = connect()
    try:
        row = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = 'MER-7302'").fetchone())
        assert notifications.check_merchant(conn, row) == 0
    finally:
        conn.close()

    # l'e-mail de test part à la même adresse
    r = client.post("/api/commercant/notifications/test", headers=h)
    assert r.status_code == 200 and r.json()["envoi"] == "email"
    assert "gerant.bazar@gmail.com" in r.json()["message"]

    # adresse invalide refusée ; adresse vide : retour à l'adresse du compte (de démonstration)
    assert client.put("/api/commercant/moi", json={"alert_email": "pas-une-adresse"}, headers=h).status_code == 422
    r = client.put("/api/commercant/moi", json={"alert_email": ""}, headers=h)
    assert r.status_code == 200
    me = client.get("/api/commercant/moi", headers=h).json()["alertes_email"]
    assert me["adresse"] == "mer7302@merchantpay.test" and not me["livrable"]
    r = client.post("/api/commercant/notifications/test", headers=h)
    assert r.json()["envoi"] == "demo"
    client.put("/api/commercant/moi", json={"notif_email": False}, headers=h)


def test_alert_email_one_alert_subject():
    subject, text, body = mailer.render_alerts("fr", "Bazar", [{"id": "x", "titre": "Rejets en hausse", "message": "m", "niveau": "critique"}])
    assert subject == "Merchant Pay : Rejets en hausse (Bazar)"
    assert "Critique" in body and "Voir mes alertes" in body
    subject, _, _ = mailer.render_alerts("en", "Bazar", [{"id": "a", "titre": "A", "message": "m"}, {"id": "b", "titre": "B", "message": "m"}])
    assert subject == "Merchant Pay: 2 new alerts for Bazar"


def test_admin_login_is_audited(client):
    h = admin_login(client)
    items = client.get("/api/admin/journal", params={"limit": 20}, headers=h).json()["items"]
    assert any(x["action"] == "connexion" for x in items)


def test_public_offer_and_counters(client, admin):
    r = client.get("/api/offre")
    assert r.status_code == 200 and r.json()["prix"] == config.CREDIT_PRICE_DA and r.json()["essai_jours"] == config.CREDIT_TRIAL_DAYS
    r = client.get("/api/admin/credit/compteurs", headers=admin)
    assert r.status_code == 200 and isinstance(r.json()["demandes_en_attente"], int)
    assert client.get("/api/admin/credit/compteurs").status_code == 401


def test_credit_window_starts_at_first_payment(client):
    h = login(client, "MER-7303")
    client.post("/api/abonnement/essai", headers=h)
    c = client.post("/api/credit/calcul", headers=h).json()["credit"]
    first = client.get("/api/commercant/moi", headers=h).json()["statistiques"]["premiere"][:10]
    assert c["fenetre"][0] == first
    assert c["statut"] == "provisoire"
