import os
import sys
import tempfile
from pathlib import Path

import pytest

# Base de test isolée : la base de développement n'est jamais modifiée par les tests
_TMP = Path(tempfile.mkdtemp())
os.environ["MP_DB_PATH"] = str(_TMP / "test.db")
os.environ["MP_UPLOAD_DIR"] = str(_TMP / "uploads")
os.environ["MP_CONFIG_FILE"] = str(_TMP / "absent.env")  # jamais la configuration personnelle (~/.merchant-pay/config.env)
os.environ["MP_NOTIF_MINUTES"] = "0"  # pas de vérification des alertes en arrière-plan pendant les tests
for _k in ("MP_SMTP_HOST", "MP_SMTP_USER", "MP_SMTP_PASSWORD", "MP_GOOGLE_CLIENT_ID", "MP_AS_OF", "MP_ADMIN_EMAIL", "MP_ADMIN_PASSWORD"):
    os.environ.pop(_k, None)  # aucun e-mail réel ne part pendant les tests
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def login(client, ident="MER-2535", password="demo1234"):
    r = client.post("/api/auth/connexion", json={"identifiant": ident, "mot_de_passe": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def demo(client):
    return login(client)


PDF = ("registre_commerce.pdf", b"%PDF-1.4\n% registre de commerce de test\n", "application/pdf")


def register(client, account: dict, document=PDF, lang: str | None = None):
    """Inscription en multipart, comme le formulaire : champs + registre de commerce."""
    data = {k: ("true" if v is True else "false" if v is False else str(v)) for k, v in account.items()}
    files = {"document": document} if document else None
    headers = {"X-Lang": lang} if lang else None
    return client.post("/api/auth/inscription", data=data, files=files, headers=headers)


def admin_login(client):
    r = client.post("/api/auth/admin/connexion", json={"identifiant": "admin@merchantpay.test", "mot_de_passe": "admin1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return admin_login(client)


@pytest.fixture
def outbox(monkeypatch):
    """Remplace l'envoi d'e-mail : les codes envoyés (confirmation ou nouveau mot de passe) sont conservés ici."""
    from app import mailer
    sent = []
    monkeypatch.setattr(mailer, "send_code", lambda to, code, lang, name, kind="verify": sent.append(
        {"to": to, "code": code, "lang": lang, "kind": kind}) or "email")
    return sent
