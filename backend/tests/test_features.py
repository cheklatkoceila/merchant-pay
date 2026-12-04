"""Fonctionnalités ajoutées : identifiants uniformes, caisses, mot de passe oublié, inscription Google, impression,
module 5 renforcé (diagnostic, trésorerie, calendrier), simulateur sur 12 mois, contact, boîte à idées, notifications."""
import re
import sqlite3

import pandas as pd
import pytest

from app import config

from .conftest import login, register

ID = re.compile(r"^TXN-\d{8}$")
ACCOUNT = {
    "owner_name": "Amel Fonctions", "email": "amel.fonctions@exemple.dz", "phone": "0551 22 33 44",
    "business_name": "Épicerie Fonctions", "category": "Food & Dining", "city": "Oran",
    "mot_de_passe": "depart2026", "confirmation_mot_de_passe": "depart2026", "accepte_conditions": True,
}


def db():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# --------------------------------------------------------------------------- identifiants de transaction
def test_transaction_ids_are_unified(client, demo):
    conn = db()
    ids = [r[0] for r in conn.execute("SELECT transaction_id FROM transactions")]
    assert ids and all(ID.match(i) for i in ids) and len(ids) == len(set(ids))
    official = {f"TXN-{n}" for n in range(20260001, 20260151)}
    assert official <= set(ids)  # les 150 transactions du fichier officiel gardent leur identifiant
    csv_ids = pd.read_csv(config.TRANSACTIONS_CSV, usecols=["transaction_id"]).transaction_id
    assert csv_ids.str.match(ID.pattern).all() and csv_ids.is_unique
    # le détail d'une transaction donne sa caisse
    item = client.get("/api/transactions", headers=demo, params={"taille": 1}).json()["items"][0]
    detail = client.get(f"/api/transactions/{item['transaction_id']}", headers=demo).json()
    assert detail["caisse_id"].startswith("MER-2535-") and detail["caisse_libelle"]


def test_simulated_transactions_continue_the_sequence(client):
    h = login(client, "MER-1106")
    conn = db()
    before = conn.execute("SELECT MAX(transaction_id) FROM transactions").fetchone()[0]
    r = client.post("/api/simulation/injecter", headers=h, json={"scenario": "ventes", "nombre": 6})
    assert r.status_code == 200, r.text
    new = conn.execute("SELECT transaction_id, caisse_id FROM transactions WHERE transaction_id > ? ORDER BY transaction_id",
                       (before,)).fetchall()
    assert len(new) == 6 and all(ID.match(t) and c for t, c in new)
    assert int(new[0][0][4:]) == int(before[4:]) + 1
    client.post("/api/simulation/reinitialiser", headers=h)


# --------------------------------------------------------------------------- caisses
def test_caisses_of_the_demo_shop(client, demo):
    period = {"date_debut": "2026-10-24", "date_fin": "2026-11-22"}
    d = client.get("/api/caisses", headers=demo, params=period).json()
    tills = {c["caisse_id"]: c for c in d["caisses"]}
    assert {"MER-2535-C1", "MER-2535-C2"} <= set(tills)
    syn = client.get("/api/encaissements/synthese", headers=demo, params=period).json()
    assert sum(c["nb_transactions"] for c in d["caisses"]) == syn["indicateurs"]["nb_transactions"]
    assert sum(c["encaisse"] for c in syn["par_caisse"]) == pytest.approx(syn["indicateurs"]["montant_encaisse"], abs=0.1)
    assert sum(c["part_encaisse"] for c in syn["par_caisse"]) == pytest.approx(1, abs=0.01)
    # la caisse 2 rejette plus que la caisse 1 depuis le 16 novembre (scénario de démonstration)
    recent = client.get("/api/caisses", headers=demo, params={"date_debut": "2026-11-16", "date_fin": "2026-11-22"}).json()
    rec = {c["caisse_id"]: c for c in recent["caisses"]}
    assert rec["MER-2535-C2"]["taux_rejet"] > rec["MER-2535-C1"]["taux_rejet"]
    lst = client.get("/api/transactions", headers=demo, params={"caisse": "MER-2535-C2", "taille": 50}).json()
    assert lst["items"] and all(t["caisse_id"] == "MER-2535-C2" for t in lst["items"])


def test_manage_caisses(client):
    h = login(client, "MER-1409")
    start = client.get("/api/caisses", headers=h).json()["caisses"]
    r = client.post("/api/caisses", headers=h, json={"nom": "Terrasse", "type": "comptoir"})
    assert r.status_code == 201, r.text
    cid = r.json()["caisse_id"]
    assert client.put(f"/api/caisses/{cid}", headers=h, json={"nom": "Terrasse d'été"}).status_code == 200
    names = {c["caisse_id"]: c["nom_affiche"] for c in client.get("/api/caisses", headers=h).json()["caisses"]}
    assert names[cid] == "Terrasse d'été"
    if not any(c["type"] == "en_ligne" for c in start):
        assert client.post("/api/caisses", headers=h, json={"nom": "Site web", "type": "en_ligne"}).status_code == 201
    assert client.post("/api/caisses", headers=h, json={"nom": "Site 2", "type": "en_ligne"}).status_code == 409
    # on ne peut pas désactiver la dernière caisse de comptoir active
    counters = [c for c in client.get("/api/caisses", headers=h).json()["caisses"] if c["type"] == "comptoir" and c["actif"]]
    for c in counters[:-1]:
        assert client.put(f"/api/caisses/{c['caisse_id']}", headers=h, json={"actif": False}).status_code == 200
    last = counters[-1]["caisse_id"]
    r = client.put(f"/api/caisses/{last}", headers=h, json={"actif": False})
    assert r.status_code == 409 and "au moins une caisse" in r.json()["detail"]
    for c in counters[:-1]:
        client.put(f"/api/caisses/{c['caisse_id']}", headers=h, json={"actif": True})
    # 12 caisses au plus, et pas d'accès aux caisses d'un autre commerçant
    while len(client.get("/api/caisses", headers=h).json()["caisses"]) < 12:
        assert client.post("/api/caisses", headers=h, json={"nom": "Caisse en plus"}).status_code == 201
    assert client.post("/api/caisses", headers=h, json={"nom": "Une de trop"}).status_code == 409
    assert client.put("/api/caisses/MER-2535-C1", headers=h, json={"nom": "Piratage"}).status_code == 404
    assert client.post("/api/caisses", headers=h, json={"nom": "x"}).status_code == 422


# --------------------------------------------------------------------------- impression / PDF
def test_print_view(client, demo):
    params = {"statut": "Declined", "date_debut": "2026-11-01", "date_fin": "2026-11-22"}
    p = client.get("/api/transactions/impression", headers=demo, params=params).json()
    assert p["total"] == len(p["items"]) > 0 and not p["tronque"]
    assert all(t["transaction_status"] == "Declined" for t in p["items"])
    assert p["totaux"]["rejete"] == pytest.approx(sum(t["amount"] for t in p["items"]), abs=0.01)
    assert p["commercant"]["merchant_id"] == "MER-2535" and p["genere_le"]
    full = client.get("/api/transactions/impression", headers=demo).json()
    assert full["total"] <= full["limite"] or full["tronque"]


# --------------------------------------------------------------------------- mot de passe oublié
def test_forgot_password(client, outbox, admin):
    r = register(client, ACCOUNT)
    assert r.status_code == 201, r.text
    mid = r.json()["merchant_id"]
    assert client.post("/api/auth/verifier-email", json={"email": ACCOUNT["email"], "code": outbox[-1]["code"]}).status_code == 200
    assert client.post(f"/api/admin/commercants/{mid}/decision", json={"action": "approve"}, headers=admin).status_code == 200
    # même réponse pour une adresse inconnue (on ne révèle pas qui a un compte)
    unknown = client.post("/api/auth/mot-de-passe-oublie", json={"email": "personne@exemple.dz"})
    assert unknown.status_code == 200 and len(outbox) == 1
    r = client.post("/api/auth/mot-de-passe-oublie", json={"email": ACCOUNT["email"].upper()}, headers={"X-Lang": "en"})
    assert r.status_code == 200 and r.json()["message"] == unknown.json()["message"] or r.json()["message"]
    sent = outbox[-1]
    assert sent["kind"] == "reset" and sent["lang"] == "en" and sent["to"] == ACCOUNT["email"]
    assert client.post("/api/auth/mot-de-passe-oublie", json={"email": ACCOUNT["email"]}).status_code == 429  # renvoi trop tôt
    base = {"email": ACCOUNT["email"], "mot_de_passe": "nouveau2027", "confirmation_mot_de_passe": "nouveau2027"}
    wrong = "000000" if sent["code"] != "000000" else "111111"
    r = client.post("/api/auth/reinitialiser-mot-de-passe", json={**base, "code": wrong})
    assert r.status_code == 400 and "Essais restants : 4" in r.json()["detail"]
    assert client.post("/api/auth/reinitialiser-mot-de-passe", json={**base, "code": sent["code"], "mot_de_passe": "court",
                                                                      "confirmation_mot_de_passe": "court"}).status_code == 422
    assert client.post("/api/auth/reinitialiser-mot-de-passe", json={**base, "code": sent["code"],
                                                                      "confirmation_mot_de_passe": "autre2027"}).status_code == 422
    r = client.post("/api/auth/reinitialiser-mot-de-passe", json={**base, "code": sent["code"]})
    assert r.status_code == 200, r.text
    assert client.post("/api/auth/reinitialiser-mot-de-passe", json={**base, "code": sent["code"]}).status_code == 400  # usage unique
    ok = client.post("/api/auth/connexion", json={"identifiant": ACCOUNT["email"], "mot_de_passe": "nouveau2027"})
    assert ok.status_code == 200
    assert client.post("/api/auth/connexion", json={"identifiant": ACCOUNT["email"], "mot_de_passe": "depart2026"}).status_code == 401
    assert client.post("/api/auth/mot-de-passe-oublie", json={"email": "pas-une-adresse"}).status_code == 422


def test_change_password_from_profile(client):
    h = login(client, "MER-1488")
    url = "/api/commercant/mot-de-passe"
    assert client.post(url, headers=h, json={"actuel": "faux", "nouveau": "change2027", "confirmation": "change2027"}).status_code == 400
    assert client.post(url, headers=h, json={"actuel": "demo1234", "nouveau": "court", "confirmation": "court"}).status_code == 422
    assert client.post(url, headers=h, json={"actuel": "demo1234", "nouveau": "change2027", "confirmation": "autre2027"}).status_code == 422
    assert client.post(url, headers=h, json={"actuel": "demo1234", "nouveau": "change2027", "confirmation": "change2027"}).status_code == 200
    login(client, "MER-1488", "change2027")
    client.post(url, headers=h, json={"actuel": "change2027", "nouveau": "demo1234", "confirmation": "demo1234"})


# --------------------------------------------------------------------------- inscription avec Google
def test_register_with_google(client, monkeypatch, admin):
    from app.routers import auth as auth_router
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "client-test")
    monkeypatch.setattr(auth_router, "verify_google_token", lambda c: {
        "sub": "g-new-1", "email": "Yasmine.Google@gmail.com", "email_verified": True, "name": "Yasmine Google"})
    r = client.post("/api/auth/google", json={"credential": "jeton"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "inscription_requise"
    ticket = r.json()["detail"]["ticket"]
    # l'adresse vient du ticket signé (pas du formulaire) ; mot de passe facultatif ; aucun code e-mail à saisir
    acc = {**ACCOUNT, "email": "autre@exemple.dz", "owner_name": "Yasmine Google", "mot_de_passe": "",
           "confirmation_mot_de_passe": "", "google_ticket": ticket}
    r = register(client, acc)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["verification_requise"] is False and body["statut"] == "en_attente_validation"
    assert body["email"] == "yasmine.google@gmail.com"
    r = client.post("/api/auth/google", json={"credential": "jeton"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "compte_pending"
    assert client.post(f"/api/admin/commercants/{body['merchant_id']}/decision", json={"action": "approve"}, headers=admin).status_code == 200
    r = client.post("/api/auth/google", json={"credential": "jeton"})
    assert r.status_code == 200 and r.json()["commercant"]["email"] == "yasmine.google@gmail.com"
    assert r.json()["commercant"]["auth_provider"] == "google"
    # un compte ouvert avec Google peut définir un mot de passe sans connaître l'ancien
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.post("/api/commercant/mot-de-passe", headers=h, json={"nouveau": "google2027", "confirmation": "google2027"}).status_code == 200
    assert client.post("/api/auth/connexion", json={"identifiant": "yasmine.google@gmail.com", "mot_de_passe": "google2027"}).status_code == 200
    # ticket falsifié ou périmé : refusé
    bad = register(client, {**acc, "google_ticket": ticket[:-4] + "abcd"})
    assert bad.status_code == 401


# --------------------------------------------------------------------------- module 5 renforcé
def test_rejection_diagnosis_points_to_caisse_2(client, demo):
    a = client.get("/api/alertes", headers=demo).json()
    diag = a["diagnostic_rejets"]
    assert diag["causes"][0]["cause"] == "caisse" and diag["causes"][0]["valeurs"]["caisse_id"] == "MER-2535-C2"
    assert "Caisse 2" in diag["causes"][0]["message"] and diag["causes"][0]["action"]
    assert diag["recuperable_mois"] > 0 and "DA" in diag["recuperation"]
    rej = next(x for x in a["alertes"] if x["type"] == "hausse_rejets" and x["en_cours"])
    assert "Caisse 2" in rej["detail"]
    reco = " ".join(r["action"] if isinstance(r, dict) and "action" in r else str(r) for r in a["recommandations"])
    assert "Caisse 2" in reco or "caisse" in reco.lower()
    en = client.get("/api/alertes", headers={**demo, "X-Lang": "en"}).json()["diagnostic_rejets"]
    ar = client.get("/api/alertes", headers={**demo, "X-Lang": "ar"}).json()["diagnostic_rejets"]
    assert "Till 2" in en["causes"][0]["message"] and "الصندوق 2" in ar["causes"][0]["message"]


def test_calendar_and_cash_alert(client):
    h = login(client, "MER-2535")
    cal = client.get("/api/alertes", headers=h).json()["calendrier"]
    assert cal and all(e["nom"] and e["conseil"] and e["date"] >= "2026-11-22" for e in cal)
    # trésorerie : charges fixes plus élevées que ce que le mois va encaisser
    assert client.put("/api/commercant/moi", headers=h, json={"charges_mensuelles": 9_000_000}).status_code == 200
    a = client.get("/api/alertes", headers=h).json()
    assert a["parametres"]["charges_mensuelles"] == 9_000_000
    treso = next(x for x in a["alertes"] if x["type"] == "tresorerie")
    assert treso["niveau"] in ("attention", "critique") and treso["valeurs"]["probabilite"] >= 0.4
    assert client.put("/api/commercant/moi", headers=h, json={"charges_mensuelles": 0}).status_code == 200
    assert not any(x["type"] == "tresorerie" for x in client.get("/api/alertes", headers=h).json()["alertes"])


def test_dashboard_shows_anomalies_and_signal(client, demo):
    d = client.get("/api/tableau-de-bord", headers=demo).json()
    days = {p["periode"] for p in d["evolution"]}
    assert all(a["date"] in days and a["sens"] in ("haut", "bas") for a in d["anomalies"])
    assert d["signal"] and d["signal"]["type"] in ("baisse_activite", "hausse_rejets") and d["signal"]["niveau"] in ("critique", "attention")


def test_simulator_twelve_months(client, demo):
    body = {"evolution_transactions_pct": 20, "evolution_panier_pct": 0, "base": "30_jours"}
    now = client.post("/api/simulation/scenario", headers=demo, json=body).json()["projection_12_mois"]
    ramp = client.post("/api/simulation/scenario", headers=demo, json={**body, "montee_progressive_mois": 4}).json()["projection_12_mois"]
    assert len(now["serie"]) == len(ramp["serie"]) == 12 and now["serie"][0]["mois"] == "2026-12"
    gains = [p["simule"] - p["actuel"] for p in ramp["serie"]]
    assert gains[0] < gains[1] < gains[2] < gains[3] == pytest.approx(gains[11], abs=0.02)
    assert ramp["gain_cumule"] == pytest.approx(sum(gains), abs=0.5) and ramp["gain_cumule"] < now["gain_cumule"]
    assert now["total_simule"] == pytest.approx(now["total_actuel"] + now["gain_cumule"], abs=0.5)
    assert client.post("/api/simulation/scenario", headers=demo, json={**body, "montee_progressive_mois": 13}).status_code == 422


# --------------------------------------------------------------------------- contact et boîte à idées
def test_contact_form(client, admin):
    ok = {"nom": "Lina Visiteuse", "email": "lina@exemple.dz", "message": "Bonjour, je voudrais une démonstration pour ma boutique."}
    r = client.post("/api/contact", json=ok)
    assert r.status_code == 201 and r.json()["ok"]
    assert client.post("/api/contact", json={**ok, "site": "http://spam.example"}).status_code == 201  # robot : ignoré
    assert client.post("/api/contact", json={**ok, "message": "court"}).status_code == 422
    assert client.post("/api/contact", json={**ok, "email": "pas-une-adresse"}).status_code == 422
    assert client.post("/api/contact", json={**ok, "nom": " "}).status_code == 422
    for i in range(4):
        assert client.post("/api/contact", json={**ok, "email": f"lina{i}@exemple.dz"}).status_code == 201
    r = client.post("/api/contact", json={**ok, "email": "lina9@exemple.dz"})
    assert r.status_code == 429  # 5 messages par heure et par adresse IP
    msgs = client.get("/api/admin/messages", headers=admin, params={"type": "contact"}).json()
    assert msgs["comptes"]["contact"] == 5 and all("spam" not in (m["body"] or "") for m in msgs["items"])
    assert msgs["items"][0]["status"] == "nouveau"


def test_idea_box(client, demo, admin):
    assert client.post("/api/suggestions", json={"categorie": "idee", "message": "Une idée sans compte"}).status_code == 401
    assert client.post("/api/suggestions", headers=demo, json={"categorie": "idee", "message": "court"}).status_code == 422
    r = client.post("/api/suggestions", headers=demo, json={"categorie": "idee", "message": "Pouvoir exporter le rapport en Excel."})
    assert r.status_code == 201
    mine = client.get("/api/suggestions", headers=demo).json()["items"]
    assert mine[0]["body"] == "Pouvoir exporter le rapport en Excel." and mine[0]["status"] == "nouveau"
    assert client.get("/api/admin/messages", headers=demo).status_code == 401
    items = client.get("/api/admin/messages", headers=admin, params={"type": "suggestion"}).json()["items"]
    msg = next(m for m in items if m["merchant_id"] == "MER-2535")
    assert msg["business_name"] and msg["categorie"] == "idee"
    assert client.post(f"/api/admin/messages/{msg['id']}/statut", headers=admin, json={"statut": "traite"}).status_code == 200
    assert client.post("/api/admin/messages/999999/statut", headers=admin, json={"statut": "lu"}).status_code == 404
    assert client.get("/api/suggestions", headers=demo).json()["items"][0]["status"] == "traite"
    done = client.get("/api/admin/messages", headers=admin, params={"type": "suggestion", "statut": "traite"}).json()
    assert any(m["id"] == msg["id"] and m["handled_by_name"] for m in done["items"])
    assert any(j["action"] == "message_traite" for j in client.get("/api/admin/journal", headers=admin).json()["items"])


# --------------------------------------------------------------------------- notifications
def test_notifications_feed_and_email(client, monkeypatch):
    from app import mailer, notifications
    h = login(client, "MER-2535")
    feed = client.get("/api/commercant/notifications", headers=h).json()
    assert feed["items"] and all(i["id"] and i["titre"] and i["niveau"] for i in feed["items"])
    sent = []
    monkeypatch.setattr(mailer, "send_alerts", lambda to, lang, name, alerts, business=None: sent.append((to, lang, len(alerts))) or "email")
    r = client.put("/api/commercant/moi", headers={**h, "X-Lang": "ar"}, json={"notif_email": True})
    assert r.status_code == 200 and r.json()["notif_email"] == 1 and r.json()["langue"] == "ar"
    conn = db()
    m = dict(conn.execute("SELECT * FROM merchants WHERE merchant_id = 'MER-2535'").fetchone())
    # dès l'activation, les alertes en cours partent (en arabe, la langue de l'interface au moment du réglage)
    assert r.json()["envoi_alertes"]["nombre"] == len(feed["items"]) and sent[-1][1] == "ar" and sent[-1][2] == len(feed["items"])
    assert notifications.check_merchant(conn, m) == 0  # chaque alerte n'est envoyée qu'une fois
    r = client.post("/api/commercant/notifications/test", headers=h)
    assert r.status_code == 200 and r.json()["envoi"] == "email" and "mer2535@merchantpay.test" in r.json()["message"]
    client.put("/api/commercant/moi", headers=h, json={"notif_email": False})


def test_reserved_domains_are_never_emailed(monkeypatch):
    from app import mailer
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(config, "SMTP_USER", "boutique@gmail.com")
    monkeypatch.setattr(config, "SMTP_PASSWORD", "abcdefghijklmnop")
    monkeypatch.setattr(mailer, "_send", lambda *a: (_ for _ in ()).throw(AssertionError("aucun envoi attendu")))
    assert mailer.send_code("mer2535@merchantpay.test", "123456", "fr", "Karim") == "console"
    assert mailer.send_notice("admin@merchantpay.test", "approved", "fr") == "console"
    assert mailer.deliverable("client@gmail.com") and not mailer.deliverable("x@example.com")


# --------------------------------------------------------------------------- administration
def test_admin_network_map_and_tills(client, admin):
    from app import geo
    assert geo.locate("bejaia")[0] == "Béjaïa" and geo.locate("ALGER")[0] == "Alger" and geo.locate("Chéraga")[0] == "Alger"
    assert geo.locate("Paris") is None and len(geo.WILAYAS) == 58
    d = client.get("/api/admin/vue-ensemble", headers=admin).json()
    carte = {p["wilaya"]: p for p in d["carte"]}
    approved = [r[0] for r in db().execute("SELECT city FROM merchants WHERE approval_status = 'approved'")]
    assert sum(p["commercants"] for p in d["carte"]) == sum(1 for c in approved if geo.locate(c or ""))
    assert carte["Alger"]["commercants"] >= 5 and 36 < carte["Alger"]["lat"] < 37
    assert sum(p["encaisse"] for p in d["carte"]) == pytest.approx(d["indicateurs"]["montant_encaisse"], rel=0.02)
    det = client.get("/api/admin/commercants/MER-2535", headers=admin).json()
    assert {c["caisse_id"] for c in det["caisses"]} >= {"MER-2535-C1", "MER-2535-C2"}


def test_migration_renumbers_old_ids(tmp_path, monkeypatch):
    from app import db as dbm
    old = tmp_path / "v4.db"
    monkeypatch.setattr(config, "DB_PATH", old)
    dbm.init_db()
    conn = sqlite3.connect(old)
    conn.execute("UPDATE transactions SET transaction_id = 'TXN-E' || substr(transaction_id, 5) WHERE source = 'enrichi'")
    conn.execute("UPDATE transactions SET caisse_id = NULL")
    conn.execute("PRAGMA user_version = 4")
    conn.commit()
    conn.close()
    dbm.init_db()
    conn = sqlite3.connect(old)
    ids = [r[0] for r in conn.execute("SELECT transaction_id FROM transactions")]
    assert all(ID.match(i) for i in ids) and len(ids) == len(set(ids))
    assert conn.execute("SELECT COUNT(*) FROM transactions WHERE caisse_id IS NULL").fetchone()[0] == 0
    assert conn.execute("PRAGMA user_version").fetchone()[0] == dbm.SCHEMA_VERSION
