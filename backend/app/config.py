"""Configuration de l'application (surchargée par variables d'environnement).

Les réglages personnels (e-mail Gmail, Google…) peuvent aussi être rangés dans un fichier HORS du projet,
~/.merchant-pay/config.env (ou le chemin donné par MP_CONFIG_FILE), une ligne CLE=valeur par réglage.
Ainsi, le mot de passe d'application n'est jamais copié dans le zip du projet. Une variable d'environnement
définie dans le terminal reste prioritaire sur le fichier."""
import os
from pathlib import Path


def _load_config_file() -> Path | None:
    path = Path(os.getenv("MP_CONFIG_FILE", Path.home() / ".merchant-pay" / "config.env")).expanduser()
    if not path.is_file():
        return None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (x.strip() for x in line.split("=", 1))
        if key.startswith("export "):
            key = key[7:].strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key.startswith("MP_") and key not in os.environ:
            os.environ[key] = value
    return path


CONFIG_FILE = _load_config_file()

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
DATA_DIR = Path(os.getenv("MP_DATA_DIR", ROOT_DIR / "data"))
DB_PATH = Path(os.getenv("MP_DB_PATH", BACKEND_DIR / "merchant_pay.db"))
FRONTEND_DIST = Path(os.getenv("MP_FRONTEND_DIST", ROOT_DIR / "frontend" / "dist"))
MEDIA_DIR = Path(os.getenv("MP_MEDIA_DIR", ROOT_DIR / "media"))  # vidéos de l'accueil et de la démonstration, sous-titres

SECRET_KEY = os.getenv("MP_SECRET_KEY", "dev-merchant-pay-a-changer-en-production")
TOKEN_HOURS = int(os.getenv("MP_TOKEN_HOURS", "12"))
DEMO_PASSWORD = os.getenv("MP_DEMO_PASSWORD", "demo1234")

# Administrateur. Avec MP_ADMIN_EMAIL et MP_ADMIN_PASSWORD, ce compte est créé au démarrage.
# Sans eux, et tant qu'aucun administrateur n'existe, un compte de démonstration est créé
# (admin@merchantpay.test / MP_DEMO_ADMIN_PASSWORD) : à remplacer hors démonstration.
ADMIN_EMAIL = os.getenv("MP_ADMIN_EMAIL", "").strip().lower()
ADMIN_PASSWORD = os.getenv("MP_ADMIN_PASSWORD", "")
ADMIN_NAME = os.getenv("MP_ADMIN_NAME", "Administrateur Merchant Pay").strip()
DEMO_ADMIN_EMAIL = "admin@merchantpay.test"
DEMO_ADMIN_PASSWORD = os.getenv("MP_DEMO_ADMIN_PASSWORD", "admin1234")

# Justificatifs déposés à l'inscription (registre de commerce) : hors du dossier public
UPLOAD_DIR = Path(os.getenv("MP_UPLOAD_DIR", BACKEND_DIR / "uploads" / "commerce"))
DOCUMENT_MAX_BYTES = 8 * 1024 * 1024

# Connexion Google : identifiant client OAuth (Google Cloud Console). Vide = bouton Google désactivé.
GOOGLE_CLIENT_ID = os.getenv("MP_GOOGLE_CLIENT_ID", "").strip()
GOOGLE_TICKET_MINUTES = 30  # durée pour finir le formulaire après « Continuer avec Google »

# Alertes envoyées par e-mail (commerçants qui l'ont activé) : vérification toutes les N minutes
NOTIF_MINUTES = int(os.getenv("MP_NOTIF_MINUTES", "2"))

# Envoi des e-mails (code de vérification de l'inscription). Sans MP_SMTP_USER, le code est affiché
# dans le terminal du serveur. Gmail : MP_SMTP_USER = adresse Gmail, MP_SMTP_PASSWORD = mot de passe d'application.
SMTP_USER = os.getenv("MP_SMTP_USER", "").strip()
SMTP_HOST = os.getenv("MP_SMTP_HOST", "").strip() or ("smtp.gmail.com" if SMTP_USER else "")
SMTP_PORT = int(os.getenv("MP_SMTP_PORT", "587"))
SMTP_PASSWORD = os.getenv("MP_SMTP_PASSWORD", "")
if SMTP_HOST == "smtp.gmail.com":
    SMTP_PASSWORD = SMTP_PASSWORD.replace(" ", "")  # Google affiche le mot de passe d'application par groupes de 4
SMTP_FROM = os.getenv("MP_SMTP_FROM", "").strip() or SMTP_USER

# Code de vérification envoyé par e-mail : durée de validité, délai avant renvoi, essais autorisés
CODE_MINUTES = int(os.getenv("MP_CODE_MINUTES", "10"))
CODE_RESEND_SECONDS = int(os.getenv("MP_CODE_RESEND_SECONDS", "60"))
CODE_MAX_ATTEMPTS = 5

# Version de la notice de consentement enregistrée avec chaque compte
CONSENT_VERSION = "loi-18-07-modifiee-loi-25-11"

# Date de référence (« aujourd'hui ») : par défaut la dernière transaction de la base.
# Exemple pour la figer : MP_AS_OF="2026-11-22 23:59"
AS_OF = os.getenv("MP_AS_OF")

TRANSACTIONS_CSV = DATA_DIR / "merchant_pay_transactions.csv"
MERCHANTS_CSV = DATA_DIR / "merchant_pay_merchants.csv"
CALIBRATION_JSON = DATA_DIR / "calibration.json"

# Module complémentaire « Merchant Pay Crédit » : jeu d'entraînement, modèle et offre d'abonnement
CREDIT_DATA_DIR = Path(os.getenv("MP_CREDIT_DATA_DIR", DATA_DIR / "credit"))
MODELS_DIR = Path(os.getenv("MP_MODELS_DIR", ROOT_DIR / "models"))
CREDIT_MODEL = MODELS_DIR / "credit_model.pkl"
CREDIT_REPORT = MODELS_DIR / "credit_report.json"
CREDIT_PRICE_DA = int(os.getenv("MP_CREDIT_PRIX_DA", "2900"))       # prix mensuel de l'abonnement (DA HT), réglable
CREDIT_TRIAL_DAYS = int(os.getenv("MP_CREDIT_ESSAI_JOURS", "30"))   # durée de l'essai gratuit
# Activité supplémentaire (deuxième commerce, troisième…) : prix mensuel par activité, 0 pour la rendre gratuite
ACTIVITY_PRICE_DA = int(os.getenv("MP_ACTIVITE_PRIX_DA", "1900"))
ACTIVITY_MAX = int(os.getenv("MP_ACTIVITES_MAX", "5"))              # activités supplémentaires par compte
APP_URL = os.getenv("MP_APP_URL", "http://localhost:8000").rstrip("/")  # lien des e-mails (bouton « Voir mes alertes »)
