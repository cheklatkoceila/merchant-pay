"""Tests de bout en bout : chaque indicateur est recalculé indépendamment avec pandas à partir du CSV."""
import pandas as pd
import pytest

from app import config

from .conftest import login


@pytest.fixture(scope="module")
def raw():
    df = pd.read_csv(config.TRANSACTIONS_CSV, parse_dates=["transaction_date"])
    return df[df.merchant_id == "MER-2535"]


def between(df, a, b):
    return df[(df.transaction_date >= pd.Timestamp(a)) & (df.transaction_date <= pd.Timestamp(b) + pd.Timedelta(hours=23, minutes=59, seconds=59))]


# --------------------------------------------------------------------------- Module 1
def test_login_and_auth(client):
    assert client.post("/api/auth/connexion", json={"identifiant": "MER-2535", "mot_de_passe": "faux"}).status_code == 401
    assert client.get("/api/tableau-de-bord").status_code == 401
    h = login(client, "mer2535@merchantpay.test")  # connexion par e-mail
    me = client.get("/api/commercant/moi", headers=h).json()
    assert me["merchant_id"] == "MER-2535" and "password_hash" not in me
    assert me["statistiques"]["n_officiel"] == 9


def test_update_profile(client):
    h = login(client, "MER-1106")
    r = client.put("/api/commercant/moi", headers=h, json={"monthly_goal": 1_000_000, "inactivity_days": 3})
    assert r.status_code == 200 and r.json()["monthly_goal"] == 1_000_000
    assert client.get("/api/alertes", headers=h).json()["parametres"]["jours_inactivite"] == 3
    # la catégorie d'activité est modifiable, avec contrôle des valeurs
    assert client.put("/api/commercant/moi", headers=h, json={"category": "Inconnue"}).status_code == 422
    r = client.put("/api/commercant/moi", headers=h, json={"category": "Electronics & Tech", "phone": "0550000000"})
    assert r.json()["category"] == "Electronics & Tech" and r.json()["phone"] == "0550000000"
    client.put("/api/commercant/moi", headers=h, json={"category": "Retail & Apparel"})


# --------------------------------------------------------------------------- Module 2
def test_transactions_filters(client, demo, raw):
    r = client.get("/api/transactions", headers=demo,
                   params={"statut": "Declined", "date_debut": "2026-11-01", "date_fin": "2026-11-22", "taille": 200}).json()
    expected = between(raw, "2026-11-01", "2026-11-22")
    expected = expected[expected.transaction_status == "Declined"]
    assert r["total"] == len(expected)
    assert all(t["transaction_status"] == "Declined" for t in r["items"])
    assert abs(r["somme_montants"] - expected.amount.sum()) < 0.01


def test_transactions_search_sort_and_isolation(client, demo):
    one = client.get("/api/transactions", headers=demo, params={"q": "TXN-20260005"}).json()
    assert one["total"] == 1 and one["items"][0]["amount"] == pytest.approx(6958.41)
    page = client.get("/api/transactions", headers=demo, params={"tri": "montant_desc", "taille": 5}).json()["items"]
    assert [t["amount"] for t in page] == sorted([t["amount"] for t in page], reverse=True)
    detail = client.get("/api/transactions/TXN-20260005", headers=demo).json()
    assert detail["explication_statut"] and detail["contexte"]["transactions_meme_jour"] >= 1
    # une transaction d'un autre commerçant n'est pas accessible
    assert client.get("/api/transactions/TXN-20260001", headers=demo).status_code == 404


# --------------------------------------------------------------------------- Module 3
def test_synthese_matches_pandas(client, demo, raw):
    s = client.get("/api/encaissements/synthese", headers=demo,
                   params={"date_debut": "2026-10-01", "date_fin": "2026-10-31"}).json()["indicateurs"]
    oct_ = between(raw, "2026-10-01", "2026-10-31")
    acc = oct_[oct_.transaction_status == "Accepted"]
    assert s["nb_transactions"] == len(oct_)
    assert s["montant_encaisse"] == pytest.approx(acc.amount.sum(), abs=0.01)
    assert s["montant_rejete"] == pytest.approx(oct_[oct_.transaction_status == "Declined"].amount.sum(), abs=0.01)
    assert s["montant_rembourse"] == pytest.approx(oct_[oct_.transaction_status == "Refunded"].amount.sum(), abs=0.01)
    assert s["panier_moyen"] == pytest.approx(acc.amount.mean(), abs=0.01)
    assert s["taux_rejet"] == pytest.approx((oct_.transaction_status == "Declined").mean(), abs=1e-4)


def test_evolution_sums_to_synthese(client, demo):
    params = {"date_debut": "2026-08-01", "date_fin": "2026-10-31"}
    serie = client.get("/api/encaissements/evolution", headers=demo, params={**params, "granularite": "mois"}).json()["serie"]
    total = client.get("/api/encaissements/synthese", headers=demo, params=params).json()["indicateurs"]["montant_encaisse"]
    assert [p["periode"] for p in serie] == ["2026-08-01", "2026-09-01", "2026-10-01"]
    assert sum(p["encaisse"] for p in serie) == pytest.approx(total, abs=0.05)
    weeks = client.get("/api/encaissements/evolution", headers=demo, params={**params, "granularite": "semaine"}).json()["serie"]
    assert all(pd.Timestamp(w["periode"]).weekday() == 6 for w in weeks)  # semaines du dimanche au samedi


def test_comparaison(client, demo):
    c = client.get("/api/encaissements/comparaison", headers=demo, params={
        "p1_debut": "2026-11-01", "p1_fin": "2026-11-22", "p2_debut": "2026-10-01", "p2_fin": "2026-10-22"}).json()
    v = c["variations"]["montant_encaisse"]
    assert v["actuel"] == c["periode_1"]["indicateurs"]["montant_encaisse"]
    assert v["variation_pct"] == pytest.approx(v["actuel"] / v["precedent"] - 1, abs=1e-4)


# --------------------------------------------------------------------------- Module 4
def test_dashboard(client, demo, raw):
    d = client.get("/api/tableau-de-bord", headers=demo).json()
    assert d["periode"] == {"debut": "2026-10-24", "fin": "2026-11-22", "jours": 30}
    last30 = between(raw, "2026-10-24", "2026-11-22")
    assert d["indicateurs"]["nb_transactions"] == len(last30)
    assert sum(c["nb"] for c in d["canaux"]) == len(last30)
    assert sum(map(sum, d["heatmap"]["valeurs"])) == len(last30)
    assert len(d["evolution"]) == 30 and len(d["evolution_precedente"]) == 30
    obj = d["objectif"]
    assert obj["p10"] <= obj["projection"] * 1.05 and obj["p10"] <= obj["p90"]
    assert obj["encaisse_a_date"] == pytest.approx(
        between(raw, "2026-11-01", "2026-11-22").query("transaction_status == 'Accepted'").amount.sum(), abs=0.05)


def test_benchmark(client, demo):
    b = client.get("/api/benchmark", headers=demo).json()
    assert b["nb_pairs"] == 7 and len(b["indicateurs"]) == 4
    assert all(0 <= i["position"] <= 1 for i in b["indicateurs"])


# --------------------------------------------------------------------------- Module 5
def test_alerts_demo_scenario(client, demo):
    a = client.get("/api/alertes", headers=demo).json()
    current = {x["type"] for x in a["alertes"] if x["en_cours"]}
    history = {x["type"] for x in a["alertes"] if not x["en_cours"]}
    assert {"baisse_activite", "hausse_rejets", "objectif_en_danger"} <= current
    assert {"inactivite", "objectif_atteint"} <= history
    assert a["recommandations"], "au moins une recommandation"
    gap = next(x for x in a["alertes"] if x["type"] == "inactivite")
    assert gap["valeurs"]["jours"] == 6 and gap["valeurs"]["debut"] == "2026-08-17"


def test_alerts_inactive_merchant(client):
    a = client.get("/api/alertes", headers=login(client, "MER-4657")).json()
    idle = [x for x in a["alertes"] if x["type"] == "inactivite" and x["en_cours"]]
    assert idle and idle[0]["valeurs"]["jours"] >= 5


# --------------------------------------------------------------------------- Simulateur
def test_simulator(client, demo):
    s = client.post("/api/simulation/scenario", headers=demo, json={"evolution_transactions_pct": 15}).json()
    assert s["base"] == "30_jours"
    assert s["simule"]["montant_encaisse"] == pytest.approx(s["actuel"]["montant_encaisse"] * 1.15, rel=1e-6)
    assert s["simule"]["nb_transactions"] == pytest.approx(s["actuel"]["nb_transactions"] * 1.15, abs=0.1)
    assert s["objectif"]["atteint_simule"] and not s["objectif"]["atteint_actuel"]
    mc = s["monte_carlo"]
    assert mc["simule"]["p10"] < mc["simule"]["p50"] < mc["simule"]["p90"]
    better = client.post("/api/simulation/scenario", headers=demo,
                         json={"evolution_transactions_pct": 0, "taux_rejet_cible_pct": 2}).json()
    assert better["simule"]["montant_encaisse"] > better["actuel"]["montant_encaisse"]


def test_goal_gap(client, demo):
    s = client.post("/api/simulation/scenario", headers=demo, json={"evolution_transactions_pct": 0}).json()
    g = client.get("/api/simulation/objectif", headers=demo, params={"cible": 4_000_000}).json()
    assert g["croissance_necessaire_pct"] == pytest.approx((4_000_000 / s["actuel"]["montant_encaisse"] - 1) * 100, abs=0.1)


def test_inject_and_reset(client):
    h = login(client, "MER-5506")
    before = client.get("/api/transactions", headers=h).json()["total"]
    as_of = client.get("/api/meta").json()["date_reference"][:10]
    r = client.post("/api/simulation/injecter", headers=h, json={"scenario": "rejets", "nombre": 12}).json()
    assert r["ajoutees"] == 12
    assert all(t["transaction_date"][:10] == as_of for t in r["transactions"])  # reste dans la journée
    assert client.get("/api/transactions", headers=h).json()["total"] == before + 12
    assert client.post("/api/simulation/reinitialiser", headers=h).json()["supprimees"] == 12
    assert client.get("/api/transactions", headers=h).json()["total"] == before


NEW_ACCOUNT = {
    "owner_name": "Salim Testeur", "email": "test@merchantpay.test", "phone": "0550 12 34 56",
    "business_name": "Boulangerie Test", "category": "Food & Dining", "city": "Alger",
    "mot_de_passe": "secret123", "confirmation_mot_de_passe": "secret123", "accepte_conditions": True,
}


def test_register_validation(client):
    from .conftest import register
    bad = [
        ({"accepte_conditions": False}, "18-07"),
        ({"confirmation_mot_de_passe": "autre1234"}, "correspondent"),
        ({"mot_de_passe": "court", "confirmation_mot_de_passe": "court"}, "8 caractères"),
        ({"phone": "12345"}, "téléphone"),
        ({"email": "pas-un-email"}, "e-mail"),
    ]
    for change, word in bad:
        r = register(client, {**NEW_ACCOUNT, "email": "x@merchantpay.test", **change})
        assert r.status_code == 422 and word in r.json()["detail"], (change, r.text)
    r = register(client, {**NEW_ACCOUNT, "accepte_conditions": False}, lang="en")
    assert "Law No. 18-07" in r.json()["detail"]
    # registre de commerce : obligatoire, format vérifié sur le contenu réel, 8 Mo au plus
    r = register(client, {**NEW_ACCOUNT, "email": "doc@merchantpay.test"}, document=None)
    assert r.status_code == 422 and "registre de commerce" in r.json()["detail"]
    r = register(client, {**NEW_ACCOUNT, "email": "doc@merchantpay.test"}, document=("note.txt", b"bonjour", "text/plain"))
    assert r.status_code == 415
    r = register(client, {**NEW_ACCOUNT, "email": "doc@merchantpay.test"}, document=("faux.pdf", b"\x89PNG\r\n\x1a\nxx", "application/pdf"))
    assert r.status_code == 415 and "contenu" in r.json()["detail"]
    r = register(client, {**NEW_ACCOUNT, "email": "doc@merchantpay.test"},
                 document=("gros.pdf", b"%PDF-" + b"0" * (8 * 1024 * 1024), "application/pdf"))
    assert r.status_code == 413


def test_register_and_seed_history(client, outbox, admin):
    """Parcours complet : inscription + registre -> code e-mail -> validation admin -> connexion."""
    from .conftest import register
    r = register(client, NEW_ACCOUNT)
    assert r.status_code == 201, r.text
    assert r.json()["verification_requise"] is True and "access_token" not in r.json()
    mid = r.json()["merchant_id"]
    assert outbox[-1]["to"] == "test@merchantpay.test" and len(outbox[-1]["code"]) == 6
    r = client.post("/api/auth/verifier-email", json={"email": "test@merchantpay.test", "code": outbox[-1]["code"]})
    assert r.status_code == 200 and r.json()["statut"] == "en_attente_validation" and "access_token" not in r.json()
    creds = {"identifiant": "TEST@merchantpay.test", "mot_de_passe": "secret123"}
    r = client.post("/api/auth/connexion", json=creds)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "compte_pending"
    # l'administrateur voit la demande, consulte le registre et valide
    pending = client.get("/api/admin/commercants", params={"statut": "a_valider"}, headers=admin).json()
    assert mid in [m["merchant_id"] for m in pending["items"]]
    doc = client.get(f"/api/admin/commercants/{mid}/document", headers=admin)
    assert doc.status_code == 200 and doc.headers["content-type"] == "application/pdf" and doc.content.startswith(b"%PDF-")
    r = client.post(f"/api/admin/commercants/{mid}/decision", json={"action": "approve"}, headers=admin)
    assert r.status_code == 200 and r.json()["approval_status"] == "approved"
    r = client.post("/api/auth/connexion", json=creds)
    assert r.status_code == 200, r.text
    assert r.json()["commercant"]["owner_name"] == "Salim Testeur"
    assert r.json()["commercant"]["phone"] == "0550123456" and r.json()["commercant"]["consent_at"]
    assert "commerce_document" not in r.json()["commercant"] and r.json()["commercant"]["commerce_document_name"] == "registre_commerce.pdf"
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/tableau-de-bord", headers=h).json()["indicateurs"]["nb_transactions"] == 0
    assert client.get("/api/sante", headers=h).json()["score"] is None
    assert client.post("/api/simulation/historique", headers=h).json()["ajoutees"] > 100
    me = client.get("/api/commercant/moi", headers=h).json()
    assert me["monthly_goal"] > 0
    assert client.get("/api/tableau-de-bord", headers=h).json()["indicateurs"]["nb_transactions"] > 0
    assert register(client, NEW_ACCOUNT).status_code == 409


def test_email_verification(client, outbox):
    from app import db
    from .conftest import register
    acc = {**NEW_ACCOUNT, "email": "code@merchantpay.test", "owner_name": "Lina Code"}
    r = register(client, acc, lang="ar")
    assert r.status_code == 201 and r.json()["envoi"] == "email" and outbox[-1]["lang"] == "ar"
    first = outbox[-1]["code"]
    # connexion refusée tant que l'adresse n'est pas confirmée (pas de nouveau code avant une minute)
    r = client.post("/api/auth/connexion", json={"identifiant": acc["email"], "mot_de_passe": acc["mot_de_passe"]})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "email_non_verifie" and r.json()["detail"]["envoi"] == "deja_envoye"
    assert len(outbox) == 1
    wrong = "000000" if first != "000000" else "111111"
    r = client.post("/api/auth/verifier-email", json={"email": acc["email"], "code": wrong})
    assert r.status_code == 400 and "Essais restants : 4" in r.json()["detail"]
    r = client.post("/api/auth/renvoyer-code", json={"email": acc["email"]})
    assert r.status_code == 429 and "Patientez" in r.json()["detail"]
    # code expiré
    conn = db.connect()
    mid = conn.execute("SELECT merchant_id FROM merchants WHERE email = ?", (acc["email"],)).fetchone()[0]
    conn.execute("UPDATE email_codes SET expires_at = '2000-01-01 00:00:00', sent_at = '2000-01-01 00:00:00' WHERE merchant_id = ?", (mid,))
    conn.commit()
    r = client.post("/api/auth/verifier-email", json={"email": acc["email"], "code": first})
    assert r.status_code == 400 and "expiré" in r.json()["detail"]
    # nouveau code après le délai : l'ancien n'est plus valable
    r = client.post("/api/auth/renvoyer-code", json={"email": acc["email"]})
    assert r.status_code == 200 and len(outbox) == 2
    second = outbox[-1]["code"]
    if first != second:
        assert client.post("/api/auth/verifier-email", json={"email": acc["email"], "code": first}).status_code == 400
    r = client.post("/api/auth/verifier-email", json={"email": acc["email"], "code": f" {second[:3]} {second[3:]} "})
    assert r.status_code == 200 and r.json()["statut"] == "en_attente_validation"
    r = client.post("/api/auth/connexion", json={"identifiant": acc["email"], "mot_de_passe": acc["mot_de_passe"]})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "compte_pending"
    assert client.post("/api/auth/verifier-email", json={"email": acc["email"], "code": second}).status_code == 409
    assert register(client, acc).status_code == 409
    # 5 essais au maximum, même avec le bon code ensuite
    acc2 = {**acc, "email": "essais@merchantpay.test"}
    mid2 = register(client, acc2).json()["merchant_id"]
    good = outbox[-1]["code"]
    bad = "123456" if good != "123456" else "654321"
    codes = [client.post("/api/auth/verifier-email", json={"email": acc2["email"], "code": bad}).status_code for _ in range(5)]
    assert codes == [400, 400, 400, 400, 429]
    assert client.post("/api/auth/verifier-email", json={"email": acc2["email"], "code": good}).status_code == 429
    # une inscription non confirmée peut être refaite avec la même adresse (même compte, nouveau code)
    r = register(client, {**acc2, "business_name": "Nouveau nom"})
    assert r.status_code == 201 and r.json()["merchant_id"] == mid2
    r = client.post("/api/auth/verifier-email", json={"email": acc2["email"], "code": outbox[-1]["code"]})
    assert r.status_code == 200 and r.json()["statut"] == "en_attente_validation"
    conn2 = db.connect()
    assert conn2.execute("SELECT business_name FROM merchants WHERE merchant_id = ?", (mid2,)).fetchone()[0] == "Nouveau nom"
    assert client.post("/api/auth/verifier-email", json={"email": "inconnu@x.test", "code": "123456"}).status_code == 404


def test_google_confirms_pending_email(client, outbox, monkeypatch):
    """Google confirme l'adresse d'une inscription en cours, mais le compte attend toujours la validation."""
    from app import config
    from app.routers import auth as auth_router
    from .conftest import register
    acc = {**NEW_ACCOUNT, "email": "attente@gmail.com"}
    assert register(client, acc).status_code == 201
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "client-test")
    monkeypatch.setattr(auth_router, "verify_google_token", lambda c: {
        "sub": "g-789", "email": "attente@gmail.com", "email_verified": True, "name": "Attente"})
    r = client.post("/api/auth/google", json={"credential": "jeton"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "compte_pending"
    r = client.post("/api/auth/connexion", json={"identifiant": acc["email"], "mot_de_passe": acc["mot_de_passe"]})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "compte_pending"  # e-mail confirmé par Google


def test_email_rendering_and_smtp(monkeypatch):
    from app import config, mailer
    subject, text, body = mailer.render("482913", "ar", "ليلى")
    assert "482913" in subject and 'dir="rtl"' in body and "482913" in text
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            sent["server"] = (host, port)
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def starttls(self, context):
            sent["tls"] = True
        def login(self, user, password):
            sent["login"] = (user, password)
        def send_message(self, msg):
            sent["msg"] = msg

    monkeypatch.setattr(config, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(config, "SMTP_USER", "boutique@gmail.com")
    monkeypatch.setattr(config, "SMTP_PASSWORD", "abcdefghijklmnop")
    monkeypatch.setattr(config, "SMTP_FROM", "boutique@gmail.com")
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    assert mailer.send_code("client@exemple.dz", "123456", "fr", "Amina") == "email"
    assert sent["server"] == ("smtp.gmail.com", 587) and sent["tls"] and sent["login"][0] == "boutique@gmail.com"
    assert sent["msg"]["To"] == "client@exemple.dz" and "123456" in sent["msg"]["Subject"]
    monkeypatch.setattr(config, "SMTP_USER", "")
    assert mailer.send_code("client@exemple.dz", "123456", "fr", "Amina") == "console"



def test_smtp_diagnostics_and_fallback(monkeypatch, client, capsys):
    """Gmail qui ferme la connexion : message clair, code affiché dans le terminal, inscription non bloquée."""
    import smtplib
    from app import config, mailer
    subject, text, body = mailer.render("482913", "fr", "Amina")
    assert "Encaissez. Comprenez. Décidez." in body and "#0b3d2e" in body

    class ClosingSMTP:
        def __init__(self, host, port, timeout=None, context=None):
            pass
        def starttls(self, context):
            pass
        def login(self, user, password):
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        def close(self):
            pass

    monkeypatch.setattr(config, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(config, "SMTP_USER", "boutique@gmail.com")
    monkeypatch.setattr(config, "SMTP_PASSWORD", "abcdefghijklmnop")
    monkeypatch.setattr(config, "SMTP_FROM", "boutique@gmail.com")
    monkeypatch.setattr(mailer.smtplib, "SMTP", ClosingSMTP)
    ok, detail = mailer.check_connection()
    assert not ok and "validation en deux étapes" in detail
    assert "injoignable" in mailer.explain(ConnectionRefusedError(61, "refused"))

    from .conftest import register
    r = register(client, {**NEW_ACCOUNT, "email": "nadia.smtp@exemple.dz"})
    assert r.status_code in (200, 201), r.text
    assert r.json()["envoi"] == "echec"
    out = capsys.readouterr().out
    assert "nadia.smtp@exemple.dz" in out and "validation en deux étapes" in out and "Code :" in out


# --------------------------------------------------------------------------- langues
def test_languages(client, demo):
    titles = {}
    for lang in ("fr", "en", "ar"):
        a = client.get("/api/alertes", headers={**demo, "X-Lang": lang}).json()
        titles[lang] = {x["type"]: x["titre"] for x in a["alertes"] if x["en_cours"]}
    assert titles["fr"]["baisse_activite"] == "Baisse significative de l'activité"
    assert titles["en"]["baisse_activite"] == "Significant drop in activity"
    assert titles["ar"]["baisse_activite"] == "انخفاض ملحوظ في النشاط"
    en = client.get("/api/alertes", headers={**demo, "X-Lang": "en"}).json()
    drop = next(x for x in en["alertes"] if x["type"] == "baisse_activite")
    assert "DZD" in drop["message"] and "27%" in drop["message"]
    meta = client.get("/api/meta", headers={"X-Lang": "ar"}).json()
    assert {c["valeur"]: c["libelle"] for c in meta["categories"]}["Food & Dining"] == "الإطعام"
    syn = client.get("/api/encaissements/synthese", headers={**demo, "X-Lang": "ar"}).json()
    assert "دج" in syn["synthese"][0]
    assert client.get("/api/commercant/moi", headers={**demo, "X-Lang": "en"}).json()["categorie_libelle"] == "Food & dining"


# --------------------------------------------------------------------------- indicateurs de gestion
def test_indicateurs(client, demo):
    params = {"date_debut": "2026-10-24", "date_fin": "2026-11-22"}
    ind = client.get("/api/indicateurs", headers=demo, params=params).json()
    dash = client.get("/api/tableau-de-bord", headers=demo, params=params).json()["indicateurs"]
    flat = {i["cle"]: i for c in ind["chapitres"] for i in c["indicateurs"]}
    assert [c["cle"] for c in ind["chapitres"]] == ["activite", "qualite", "canaux", "objectif"]
    assert flat["montant_encaisse"]["valeur"] == pytest.approx(dash["montant_encaisse"], abs=0.01)
    assert flat["nb_transactions"]["valeur"] == dash["nb_transactions"]
    assert flat["taux_rejet"]["valeur"] == pytest.approx(dash["taux_rejet"], abs=1e-4)
    assert sum(flat["montant_encaisse"]["serie"]) == pytest.approx(dash["montant_encaisse"], abs=0.1)
    assert flat["encaisse_par_jour"]["valeur"] == pytest.approx(dash["montant_encaisse"] / 30, abs=0.01)
    assert flat["progression_objectif"]["valeur"] > 0 and flat["projection_fin_mois"]["bas"] <= flat["projection_fin_mois"]["haut"]
    assert flat["canal_principal"]["canal"] == "TPE / POS Terminal"
    assert len(ind["jours_semaines"]) == len(ind["semaines"]) and sum(ind["jours_semaines"]) == 30
    assert ind["jours_semaines"][1:-1] == [7] * (len(ind["semaines"]) - 2)


# --------------------------------------------------------------------------- connexion Google
def test_google_login(client, monkeypatch):
    from app import config
    from app.routers import auth as auth_router

    assert client.post("/api/auth/google", json={"credential": "x"}).status_code == 503  # non configuré
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "client-test")
    monkeypatch.setattr(auth_router, "verify_google_token", lambda c: {
        "sub": "g-123", "email": "Nouveau.Client@gmail.com", "email_verified": True, "name": "Nouveau Client"})
    r = client.post("/api/auth/google", json={"credential": "jeton"})
    # pas de compte : l'inscription passe par le formulaire (registre de commerce), pré-rempli avec Google
    assert r.status_code == 409 and r.json()["detail"]["code"] == "inscription_requise"
    assert r.json()["detail"]["email"] == "nouveau.client@gmail.com" and r.json()["detail"]["nom"] == "Nouveau Client"
    # un compte existant (même e-mail) est relié à Google
    monkeypatch.setattr(auth_router, "verify_google_token", lambda c: {
        "sub": "g-456", "email": "mer2535@merchantpay.test", "email_verified": True, "name": "Karim"})
    linked = client.post("/api/auth/google", json={"credential": "jeton"})
    assert linked.status_code == 200 and linked.json()["commercant"]["merchant_id"] == "MER-2535"
    assert "google_sub" not in linked.json()["commercant"]
    monkeypatch.setattr(auth_router, "verify_google_token", lambda c: (_ for _ in ()).throw(ValueError("faux")))
    assert client.post("/api/auth/google", json={"credential": "faux"}).status_code == 401


# --------------------------------------------------------------------------- migration
def test_migration_adds_columns(tmp_path, monkeypatch):
    import sqlite3

    from app import config, db

    old = tmp_path / "ancienne.db"
    conn = sqlite3.connect(old)
    conn.executescript("""
        CREATE TABLE merchants (merchant_id TEXT PRIMARY KEY, business_name TEXT NOT NULL, category TEXT NOT NULL,
            city TEXT, address TEXT, phone TEXT, email TEXT UNIQUE, password_hash TEXT NOT NULL,
            monthly_goal REAL NOT NULL DEFAULT 0, drop_threshold_pct REAL NOT NULL DEFAULT 20,
            inactivity_days INTEGER NOT NULL DEFAULT 5, rejection_increase_pts REAL NOT NULL DEFAULT 10,
            created_at TEXT NOT NULL);
        INSERT INTO merchants VALUES ('MER-1', 'Ancien', 'Food & Dining', '', '', '', 'a@b.test', 'x', 0, 20, 5, 10, '2026-01-01');
    """)
    conn.commit()
    conn.close()
    monkeypatch.setattr(config, "DB_PATH", old)
    db.init_db()
    cols = {r[1] for r in sqlite3.connect(old).execute("PRAGMA table_info(merchants)")}
    assert {"owner_name", "auth_provider", "google_sub", "consent_at", "consent_version", "email_verified",
            "approval_status", "commerce_document", "rejection_reason", "reviewed_at", "last_login_at"} <= cols
    # les comptes d'une ancienne base restent utilisables (adresse vérifiée, compte validé), un administrateur existe
    check = sqlite3.connect(old)
    assert check.execute("SELECT email_verified, approval_status FROM merchants").fetchone() == (1, "approved")
    assert check.execute("SELECT COUNT(*) FROM admins").fetchone()[0] == 1
    assert check.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION


# --------------------------------------------------------------------------- administration
def test_admin_access_is_separate(client, demo, admin):
    assert client.post("/api/auth/admin/connexion", json={"identifiant": "admin@merchantpay.test", "mot_de_passe": "faux"}).status_code == 401
    assert client.get("/api/admin/moi", headers=demo).status_code == 401           # jeton commerçant refusé côté admin
    assert client.get("/api/commercant/moi", headers=admin).status_code == 401      # jeton admin refusé côté commerçant
    assert client.get("/api/admin/moi", headers=admin).json()["role"] == "admin"


def test_admin_overview(client, admin):
    r = client.get("/api/admin/vue-ensemble", headers=admin)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["comptes"]["approved"] >= 30 and d["comptes"]["total"] >= 30
    assert d["indicateurs"]["montant_encaisse"] > 0 and len(d["evolution"]) == 30
    assert abs(sum(c["part_nb"] for c in d["canaux"]) - 1) < 0.01
    assert len(d["adoption"]) == 6 and all(abs(sum(m["parts"].values()) - 1) < 0.01 for m in d["adoption"])
    risky = {m["merchant_id"]: m for m in d["a_risque"]}
    assert "MER-2535" in risky and "baisse" in risky["MER-2535"]["signaux"]
    assert "MER-4657" in risky and "inactif" in risky["MER-4657"]["signaux"]
    assert sum(d["sante"]["repartition"].values()) >= 30
    lst = client.get("/api/admin/commercants", params={"q": "djurdjura"}, headers=admin).json()
    assert [m["merchant_id"] for m in lst["items"]] == ["MER-2535"] and lst["items"][0]["score"] == 58
    det = client.get("/api/admin/commercants/MER-2535", headers=admin).json()
    assert det["sante"]["score"] == 58 and len(det["sante"]["facteurs"]) == 5
    assert {a["type"] for a in det["alertes"]} >= {"baisse_activite", "hausse_rejets"}
    assert len(det["dernieres_transactions"]) == 8 and "password_hash" not in det["commercant"]


def test_admin_decisions_and_suspension(client, outbox, admin):
    from .conftest import register
    acc = {**NEW_ACCOUNT, "email": "refus@merchantpay.test"}
    mid = register(client, acc).json()["merchant_id"]
    # e-mail pas encore confirmé : la décision attend
    assert client.post(f"/api/admin/commercants/{mid}/decision", json={"action": "approve"}, headers=admin).status_code == 409
    client.post("/api/auth/verifier-email", json={"email": acc["email"], "code": outbox[-1]["code"]})
    assert client.post(f"/api/admin/commercants/{mid}/decision", json={"action": "reject"}, headers=admin).status_code == 422
    r = client.post(f"/api/admin/commercants/{mid}/decision", json={"action": "reject", "motif": "Registre illisible"}, headers=admin)
    assert r.status_code == 200 and r.json()["approval_status"] == "rejected"
    assert client.post(f"/api/admin/commercants/{mid}/decision", json={"action": "approve"}, headers=admin).status_code == 409
    r = client.post("/api/auth/connexion", json={"identifiant": acc["email"], "mot_de_passe": acc["mot_de_passe"]})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "compte_rejected" and "Registre illisible" in r.json()["detail"]["message"]
    # suspension d'un compte actif : la session en cours est coupée, puis réactivation
    session = client.post("/api/auth/connexion", json={"identifiant": "mer4657@merchantpay.test", "mot_de_passe": "demo1234"}).json()
    h = {"Authorization": f"Bearer {session['access_token']}"}
    assert client.post("/api/admin/commercants/MER-4657/statut", json={"statut": "suspended"}, headers=admin).status_code == 422
    r = client.post("/api/admin/commercants/MER-4657/statut", json={"statut": "suspended", "motif": "Contrôle en cours"}, headers=admin)
    assert r.status_code == 200
    assert client.get("/api/tableau-de-bord", headers=h).status_code == 403
    r = client.post("/api/auth/connexion", json={"identifiant": "mer4657@merchantpay.test", "mot_de_passe": "demo1234"})
    assert r.json()["detail"]["code"] == "compte_suspended"
    assert client.post("/api/admin/commercants/MER-4657/statut", json={"statut": "approved"}, headers=admin).status_code == 200
    assert client.get("/api/tableau-de-bord", headers=h).status_code == 200
    # création sur place : consentement obligatoire, compte actif aussitôt
    new = {"owner_name": "Hakim Sur Place", "business_name": "Pharmacie du Port", "email": "port@merchantpay.test",
           "phone": "0660 11 22 33", "category": "Healthcare & Pharmacy", "city": "Béjaïa", "mot_de_passe": "agence2026",
           "monthly_goal": 900000}
    assert client.post("/api/admin/commercants", json=new, headers=admin).status_code == 422
    r = client.post("/api/admin/commercants", json={**new, "consentement": True}, headers=admin)
    assert r.status_code == 201
    assert client.post("/api/auth/connexion", json={"identifiant": "port@merchantpay.test", "mot_de_passe": "agence2026"}).status_code == 200
    journal = client.get("/api/admin/journal", headers=admin).json()["items"]
    actions = [j["action"] for j in journal]
    assert {"demande_refusee", "compte_suspendu", "compte_reactive", "compte_cree"} <= set(actions)
    assert journal[0]["admin_name"] and journal[0]["created_at"]


# --------------------------------------------------------------------------- valeur ajoutée
def test_health_score(client, demo):
    h = client.get("/api/sante", headers=demo).json()
    assert h["score"] == 58 and h["niveau"] == "surveiller"
    weights = {f["cle"]: f["poids"] for f in h["facteurs"]}
    assert weights == {"dynamique": 30, "qualite": 25, "regularite": 20, "objectif": 15, "canaux": 10}
    weakest = min(h["facteurs"], key=lambda f: f["score"])
    assert weakest["cle"] == "dynamique" and weakest["conseil"]
    ar = client.get("/api/sante", headers={**demo, "X-Lang": "ar"}).json()
    assert ar["libelle"] == "تحتاج إلى متابعة"


def test_assistant(client, demo):
    def ask(q, lang="fr"):
        r = client.post("/api/assistant", json={"question": q}, headers={**demo, "X-Lang": lang})
        assert r.status_code == 200, r.text
        return r.json()
    r = ask("Pourquoi mes ventes ont baissé ?")
    assert r["intention"] == "baisse" and "27\xa0%" in r["reponse"] and r["liens"]
    r = ask("Et si mes ventes augmentent de 15 % ?")
    assert r["intention"] == "simulation" and "4\u202f021\u202f415 DA" in r["reponse"]
    r = ask("كم حصلت اليوم؟")
    assert r["intention"] == "encaisse" and r["langue"] == "ar" and "دج" in r["reponse"]
    r = ask("What is my best day?")
    assert r["intention"] == "meilleur" and r["langue"] == "en"
    r = ask("chhal dkhalt had simana ?")
    assert r["intention"] == "encaisse" and r["periode"] == "semaine"
    r = ask("xyz")
    assert r["intention"] == "inconnu" and len(r["suggestions"]) == 6


def test_monthly_report(client, demo):
    r = client.get("/api/rapport", params={"mois": "2026-10"}, headers=demo).json()
    assert r["complet"] is True and r["objectif"]["atteint_le"] == "2026-10-29"
    assert r["indicateurs"]["montant_encaisse"] == sum(p["encaisse"] for p in r["serie"])
    assert r["mois_disponibles"][-1]["mois"] == "2026-11" and r["libelle"].startswith("Octobre")
    cur = client.get("/api/rapport", headers=demo).json()
    assert cur["mois"] == "2026-11" and cur["complet"] is False and cur["sante"]["score"] is not None


def test_rejected_request_can_be_redone(client, outbox, admin):
    from .conftest import register
    acc = {**NEW_ACCOUNT, "email": "seconde@merchantpay.test"}
    mid = register(client, acc).json()["merchant_id"]
    client.post("/api/auth/verifier-email", json={"email": acc["email"], "code": outbox[-1]["code"]})
    client.post(f"/api/admin/commercants/{mid}/decision", json={"action": "reject", "motif": "Document expiré"}, headers=admin)
    r = register(client, {**acc, "business_name": "Boulangerie Test 2"})
    assert r.status_code == 201 and r.json()["merchant_id"] == mid  # nouvelle demande, nouveau code
    r = client.post("/api/auth/verifier-email", json={"email": acc["email"], "code": outbox[-1]["code"]})
    assert r.json()["statut"] == "en_attente_validation"
    assert client.post(f"/api/admin/commercants/{mid}/decision", json={"action": "approve"}, headers=admin).status_code == 200
