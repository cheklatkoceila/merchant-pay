"""Base SQLite : schéma, connexion et chargement initial des données."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime

import pandas as pd

from . import caisses as caisses_mod
from . import config
from .security import hash_password

DATE_FMT = "%Y-%m-%d %H:%M:%S"

SCHEMA = """
CREATE TABLE IF NOT EXISTS merchants (
    merchant_id            TEXT PRIMARY KEY,
    business_name          TEXT NOT NULL,
    category               TEXT NOT NULL,
    city                   TEXT DEFAULT '',
    address                TEXT DEFAULT '',
    phone                  TEXT DEFAULT '',
    email                  TEXT UNIQUE,
    password_hash          TEXT NOT NULL,
    monthly_goal           REAL NOT NULL DEFAULT 0,
    drop_threshold_pct     REAL NOT NULL DEFAULT 20,
    inactivity_days        INTEGER NOT NULL DEFAULT 5,
    rejection_increase_pts REAL NOT NULL DEFAULT 10,
    created_at             TEXT NOT NULL,
    owner_name             TEXT DEFAULT '',
    auth_provider          TEXT NOT NULL DEFAULT 'email',
    google_sub             TEXT,
    consent_at             TEXT,
    consent_version        TEXT,
    email_verified         INTEGER NOT NULL DEFAULT 1,
    approval_status        TEXT NOT NULL DEFAULT 'approved'
                           CHECK (approval_status IN ('pending','approved','rejected','suspended')),
    rejection_reason       TEXT DEFAULT '',
    commerce_document      TEXT,
    commerce_document_name TEXT,
    reviewed_at            TEXT,
    reviewed_by            TEXT,
    last_login_at          TEXT
);
CREATE TABLE IF NOT EXISTS admins (
    admin_id       TEXT PRIMARY KEY,
    email          TEXT NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    full_name      TEXT NOT NULL DEFAULT 'Administrateur',
    created_at     TEXT NOT NULL,
    last_login_at  TEXT
);
CREATE TABLE IF NOT EXISTS admin_audit (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_id     TEXT NOT NULL REFERENCES admins(admin_id),
    action       TEXT NOT NULL,
    merchant_id  TEXT REFERENCES merchants(merchant_id) ON DELETE SET NULL,
    detail       TEXT DEFAULT '',
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_date ON admin_audit (created_at);
CREATE INDEX IF NOT EXISTS idx_audit_merchant ON admin_audit (merchant_id);
CREATE TABLE IF NOT EXISTS email_codes (
    merchant_id  TEXT PRIMARY KEY REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    code_hash    TEXT NOT NULL,
    expires_at   TEXT NOT NULL,
    sent_at      TEXT NOT NULL,
    attempts     INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id     TEXT PRIMARY KEY,
    merchant_id        TEXT NOT NULL REFERENCES merchants(merchant_id),
    transaction_date   TEXT NOT NULL,
    amount             REAL NOT NULL CHECK (amount > 0),
    payment_channel    TEXT NOT NULL,
    transaction_status TEXT NOT NULL CHECK (transaction_status IN ('Accepted','Declined','Cancelled','Refunded')),
    merchant_category  TEXT NOT NULL,
    source             TEXT NOT NULL DEFAULT 'officiel',
    caisse_id          TEXT
);
CREATE INDEX IF NOT EXISTS idx_tx_merchant_date ON transactions (merchant_id, transaction_date);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions (transaction_date);
CREATE TABLE IF NOT EXISTS caisses (
    caisse_id    TEXT PRIMARY KEY,
    merchant_id  TEXT NOT NULL REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    nom          TEXT,
    type         TEXT NOT NULL DEFAULT 'comptoir' CHECK (type IN ('comptoir','en_ligne')),
    rang         INTEGER NOT NULL DEFAULT 1,
    actif        INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_caisses_merchant ON caisses (merchant_id);
CREATE TABLE IF NOT EXISTS password_resets (
    merchant_id  TEXT PRIMARY KEY REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    code_hash    TEXT NOT NULL,
    expires_at   TEXT NOT NULL,
    sent_at      TEXT NOT NULL,
    attempts     INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    kind         TEXT NOT NULL CHECK (kind IN ('contact','suggestion')),
    merchant_id  TEXT REFERENCES merchants(merchant_id) ON DELETE SET NULL,
    name         TEXT NOT NULL DEFAULT '',
    email        TEXT NOT NULL DEFAULT '',
    categorie    TEXT NOT NULL DEFAULT 'autre',
    body         TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'nouveau' CHECK (status IN ('nouveau','lu','traite')),
    created_at   TEXT NOT NULL,
    handled_at   TEXT,
    handled_by   TEXT
);
CREATE INDEX IF NOT EXISTS idx_messages_status ON messages (status, created_at);
CREATE TABLE IF NOT EXISTS alert_notifications (
    merchant_id  TEXT NOT NULL REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    alert_id     TEXT NOT NULL,
    sent_at      TEXT NOT NULL,
    PRIMARY KEY (merchant_id, alert_id)
);
CREATE TABLE IF NOT EXISTS subscriptions (
    merchant_id         TEXT PRIMARY KEY REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    plan                TEXT NOT NULL DEFAULT 'credit',
    status              TEXT NOT NULL CHECK (status IN ('essai','actif','resilie','expire')),
    price_da            INTEGER NOT NULL,
    started_at          TEXT NOT NULL,
    trial_ends_at       TEXT,
    current_period_end  TEXT,
    canceled_at         TEXT,
    trial_used          INTEGER NOT NULL DEFAULT 1,
    updated_at          TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS subscription_payments (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_id   TEXT NOT NULL REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    amount_da     INTEGER NOT NULL,
    period_start  TEXT NOT NULL,
    period_end    TEXT NOT NULL,
    method        TEXT NOT NULL DEFAULT 'simulation',
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS credit_requests (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_id      TEXT NOT NULL REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    amount_da        INTEGER NOT NULL,
    duration_months  INTEGER NOT NULL,
    purpose          TEXT NOT NULL DEFAULT '',
    score            INTEGER,
    model_decision   INTEGER,
    reliability      TEXT,
    status           TEXT NOT NULL DEFAULT 'en_attente' CHECK (status IN ('en_attente','accordee','refusee','annulee')),
    admin_note       TEXT NOT NULL DEFAULT '',
    created_at       TEXT NOT NULL,
    decided_at       TEXT,
    decided_by       TEXT
);
CREATE INDEX IF NOT EXISTS idx_credit_requests_status ON credit_requests (status, created_at);
CREATE TABLE IF NOT EXISTS credit_calculs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_id    TEXT NOT NULL REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    created_at     TEXT NOT NULL,
    score          INTEGER,
    probabilite    REAL,
    credit_accorde INTEGER,
    statut         TEXT NOT NULL,
    avis           TEXT,
    fiabilite      TEXT,
    transactions   INTEGER NOT NULL DEFAULT 0,
    details        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_credit_calculs_merchant ON credit_calculs (merchant_id, created_at);
CREATE TABLE IF NOT EXISTS activity_plans (
    activity_id         TEXT PRIMARY KEY REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    owner_id            TEXT NOT NULL REFERENCES merchants(merchant_id) ON DELETE CASCADE,
    status              TEXT NOT NULL CHECK (status IN ('actif','resilie','expire')),
    price_da            INTEGER NOT NULL,
    started_at          TEXT NOT NULL,
    current_period_end  TEXT,
    canceled_at         TEXT,
    updated_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_activity_plans_owner ON activity_plans (owner_id);
"""


# Colonnes ajoutées après la première version : ajoutées automatiquement aux anciennes bases
NEW_COLUMNS = {
    "owner_name": "TEXT DEFAULT ''",
    "auth_provider": "TEXT NOT NULL DEFAULT 'email'",
    "google_sub": "TEXT",
    "consent_at": "TEXT",
    "consent_version": "TEXT",
    # Les comptes existants (démo, anciennes bases) sont considérés comme vérifiés et validés
    "email_verified": "INTEGER NOT NULL DEFAULT 1",
    "approval_status": "TEXT NOT NULL DEFAULT 'approved'",
    "rejection_reason": "TEXT DEFAULT ''",
    "commerce_document": "TEXT",
    "commerce_document_name": "TEXT",
    "reviewed_at": "TEXT",
    "reviewed_by": "TEXT",
    "last_login_at": "TEXT",
    "charges_mensuelles": "REAL NOT NULL DEFAULT 0",
    "notif_email": "INTEGER NOT NULL DEFAULT 0",
    # dernier envoi d'alertes par e-mail (affiché dans « Mon commerce »)
    "notif_last_at": "TEXT",
    "notif_last_to": "TEXT",
    "notif_last_result": "TEXT",
    "notif_last_count": "INTEGER",
    "langue": "TEXT NOT NULL DEFAULT 'fr'",
    "alert_email": "TEXT NOT NULL DEFAULT ''",
    # activité supplémentaire d'un commerçant : identifiant du compte titulaire (NULL pour un compte principal)
    "owner_id": "TEXT",
}
# Colonnes ajoutées à d'autres tables
TABLE_COLUMNS = {
    "subscription_payments": {"plan": "TEXT NOT NULL DEFAULT 'credit'", "activity_id": "TEXT"},
}
# PRAGMA user_version : 1 initial, 2 Google/consentement, 3 vérification e-mail, 4 administration,
# 5 caisses, identifiants unifiés, mot de passe oublié, messages, alertes par e-mail,
# 6 Merchant Pay Crédit (abonnements, paiements simulés, demandes de financement), adresse des alertes,
# 7 activités multiples (compte titulaire, formule par activité), calculs de crédit enregistrés, dernier envoi d'alertes
SCHEMA_VERSION = 7
ID_LOCK = threading.Lock()  # attribution des identifiants de transactions (requêtes simultanées)
ID_RE_GLOB = "TXN-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]*"


def next_transaction_ids(conn: sqlite3.Connection, n: int) -> list[str]:
    """Identifiants à la suite des existants, au format du jeu officiel (TXN- suivi de 8 chiffres).
    À appeler sous ID_LOCK, jusqu'à l'enregistrement des transactions."""
    row = conn.execute("SELECT MAX(CAST(SUBSTR(transaction_id, 5) AS INTEGER)) FROM transactions WHERE transaction_id GLOB ?",
                       (ID_RE_GLOB,)).fetchone()
    start = int(row[0] or 20260000) + 1
    return [f"TXN-{i:08d}" for i in range(start, start + n)]


def _renumber_transactions(conn: sqlite3.Connection) -> int:
    """Anciennes bases : les identifiants TXN-E… (jeu enrichi) et TXN-S… (simulés) prennent le format officiel.
    L'ordre des TXN-E est celui du fichier : on retrouve exactement les identifiants du jeu de données actuel."""
    rows = conn.execute(
        """SELECT transaction_id FROM transactions WHERE transaction_id NOT GLOB ?
           ORDER BY CASE WHEN source = 'enrichi' THEN 0 ELSE 1 END,
                    CASE WHEN source = 'enrichi' THEN transaction_id ELSE transaction_date END, transaction_id""",
        (ID_RE_GLOB,)).fetchall()
    if not rows:
        return 0
    new_ids = next_transaction_ids(conn, len(rows))
    conn.executemany("UPDATE transactions SET transaction_id = ? WHERE transaction_id = ?",
                     [(nid, r[0]) for nid, r in zip(new_ids, rows)])
    return len(rows)

OWNER_NAMES = [
    "Rachid Belkacem", "Nadia Ouali", "Samir Hamidi", "Meriem Saadi", "Farid Mansouri", "Sabrina Kaci",
    "Karim Ait Ouali", "Lamia Cherif", "Nassim Bouzid", "Kahina Amrani", "Walid Ferhat", "Mourad Larbi",
    "Riad Sahraoui", "Djamila Mebarki", "Anis Rezgui", "Yasmine Hadjadj", "Omar Bensalem", "Feriel Lounis",
    "Hichem Guerfi", "Sarah Mokrani", "Bilal Djebbar", "Asma Toumi", "Nabil Ouamar", "Ines Benamar",
    "Adel Khelifi", "Rym Zerrouki", "Yacine Medjber", "Chahinez Bouali", "Fares Benyahia", "Leila Rahmani",
]


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    """Dépendance FastAPI : une connexion par requête."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Crée le schéma, migre une ancienne base, charge les CSV si la base est vide et crée l'administrateur."""
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        migrate(conn)
        if conn.execute("SELECT COUNT(*) FROM merchants").fetchone()[0] == 0:
            seed(conn)
            caisses_mod.backfill(conn)  # jeu de données sans colonne caisse_id (ancien fichier)
            conn.commit()
        from .credit import demo as credit_demo  # commerçants de démonstration du score de crédit
        credit_demo.ensure(conn)
        ensure_admin(conn)
    finally:
        conn.close()


def migrate(conn: sqlite3.Connection) -> None:
    existing = {r[1] for r in conn.execute("PRAGMA table_info(merchants)")}
    for name, ddl in NEW_COLUMNS.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE merchants ADD COLUMN {name} {ddl}")
    admin_cols = {r[1] for r in conn.execute("PRAGMA table_info(admins)")}
    if "last_login_at" not in admin_cols:
        conn.execute("ALTER TABLE admins ADD COLUMN last_login_at TEXT")
    tx_cols = {r[1] for r in conn.execute("PRAGMA table_info(transactions)")}
    if "caisse_id" not in tx_cols:
        conn.execute("ALTER TABLE transactions ADD COLUMN caisse_id TEXT")
    for table, cols in TABLE_COLUMNS.items():
        have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        for name, ddl in cols.items():
            if name not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
    # Index créés après les colonnes, pour qu'une ancienne base puisse être migrée
    conn.execute("CREATE INDEX IF NOT EXISTS idx_merchants_status ON merchants (approval_status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_merchants_owner ON merchants (owner_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_merchant_status ON transactions (merchant_id, transaction_status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_merchant_caisse ON transactions (merchant_id, caisse_id)")
    renamed = _renumber_transactions(conn)
    attached = caisses_mod.backfill(conn)
    if renamed or attached:
        print(f"Merchant Pay : base mise à jour ({renamed} identifiants harmonisés, {attached} transactions rattachées à une caisse)",
              flush=True)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.commit()


def ensure_admin(conn: sqlite3.Connection) -> None:
    """Administrateur défini par MP_ADMIN_EMAIL / MP_ADMIN_PASSWORD, sinon compte de démonstration s'il n'y en a aucun."""
    now = datetime.now().strftime(DATE_FMT)

    def create(email: str, password: str, name: str) -> None:
        n = conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0] + 1
        conn.execute("INSERT INTO admins (admin_id, email, password_hash, full_name, created_at) VALUES (?,?,?,?,?)",
                     (f"ADM-{n:03d}", email, hash_password(password), name, now))
        conn.commit()

    if config.ADMIN_EMAIL and config.ADMIN_PASSWORD:
        if not conn.execute("SELECT 1 FROM admins WHERE email = ?", (config.ADMIN_EMAIL,)).fetchone():
            create(config.ADMIN_EMAIL, config.ADMIN_PASSWORD, config.ADMIN_NAME)
    if conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0] == 0:
        create(config.DEMO_ADMIN_EMAIL, config.DEMO_ADMIN_PASSWORD, config.ADMIN_NAME)
        print(f"Merchant Pay : administrateur de démonstration créé ({config.DEMO_ADMIN_EMAIL}). "
              "Définissez MP_ADMIN_EMAIL et MP_ADMIN_PASSWORD hors démonstration.", flush=True)


def seed(conn: sqlite3.Connection) -> None:
    merchants = pd.read_csv(config.MERCHANTS_CSV, dtype=str).fillna("")
    tx = pd.read_csv(config.TRANSACTIONS_CSV, dtype={"transaction_id": str, "merchant_id": str})
    # Date d'inscription des comptes du jeu de données : la veille de leur première transaction, à 9 h.
    first = pd.to_datetime(tx.transaction_date).groupby(tx.merchant_id).min()
    fallback = datetime.now().strftime(DATE_FMT)

    def joined(mid: str) -> str:
        if mid not in first.index:
            return fallback
        return (first[mid].normalize() - pd.Timedelta(days=1) + pd.Timedelta(hours=9)).strftime(DATE_FMT)

    conn.executemany(
        """INSERT INTO merchants (merchant_id, business_name, category, city, address, phone, email,
                                  password_hash, monthly_goal, created_at, owner_name, consent_at, consent_version)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(m.merchant_id, m.business_name, m.category, m.city, m.address, m.phone, m.email,
          hash_password(config.DEMO_PASSWORD), float(m.monthly_goal or 0), joined(m.merchant_id),
          OWNER_NAMES[i % len(OWNER_NAMES)], joined(m.merchant_id), config.CONSENT_VERSION)
         for i, m in enumerate(merchants.itertuples())],
    )
    caisses_csv = config.DATA_DIR / "merchant_pay_caisses.csv"
    if caisses_csv.is_file() and "caisse_id" in tx.columns:
        cs = pd.read_csv(caisses_csv, dtype=str).fillna("")
        conn.executemany(
            "INSERT INTO caisses (caisse_id, merchant_id, nom, type, rang, actif, created_at) VALUES (?,?,?,?,?,1,?)",
            [(c.caisse_id, c.merchant_id, c.nom or None, c.type, int(c.rang), joined(c.merchant_id)) for c in cs.itertuples()])
    else:
        tx["caisse_id"] = None
    tx["caisse_id"] = tx["caisse_id"].where(tx["caisse_id"].notna() & (tx["caisse_id"] != ""), None)
    conn.executemany(
        """INSERT INTO transactions (transaction_id, merchant_id, transaction_date, amount, payment_channel,
                                     transaction_status, merchant_category, source, caisse_id)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        tx[["transaction_id", "merchant_id", "transaction_date", "amount", "payment_channel",
            "transaction_status", "merchant_category", "source", "caisse_id"]].itertuples(index=False, name=None),
    )
    conn.commit()
