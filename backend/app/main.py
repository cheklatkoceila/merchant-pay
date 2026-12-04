"""Merchant Pay – API FastAPI.

Lancement : uvicorn app.main:app --reload   (depuis le dossier backend/)
Documentation interactive : http://localhost:8000/docs
"""
import threading
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, mailer, notifications
from .db import get_db, init_db
from .deps import get_as_of
from .i18n import CATEGORY, CHANNEL, LANGS, STATUS, lang_dep
from .routers import (activites, admin, alertes, assistant, auth, caisses, credit, dashboard, encaissements, merchant,
                      messages, resume, simulation, transactions)


def _check_smtp() -> None:
    """Teste l'identification SMTP au démarrage (en arrière-plan) pour signaler tout de suite un mot de passe refusé."""
    ok, detail = mailer.check_connection()
    if ok:
        print(f"Merchant Pay : {detail}", flush=True)
    else:
        print(f"Merchant Pay : ATTENTION, les e-mails ne partiront pas : {detail} "
              "En attendant, les codes s'affichent dans ce terminal.", flush=True)


def _warm_credit() -> None:
    try:
        from .credit import service as credit_service
        card = credit_service.model_card()
        print(f"Merchant Pay : score de crédit prêt ({card['modele_nom']}, AUC {card['test']['auc']:.2f} sur des commerçants jamais vus)", flush=True)
    except Exception as exc:  # le reste de l'application fonctionne sans le module de crédit
        print(f"Merchant Pay : score de crédit indisponible ({exc})", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if mailer.smtp_configured():
        print(f"Merchant Pay : codes de vérification envoyés par e-mail ({config.SMTP_HOST}, {config.SMTP_USER})", flush=True)
        threading.Thread(target=_check_smtp, name="smtp-check", daemon=True).start()
    else:
        print("Merchant Pay : aucun serveur SMTP configuré, les codes de vérification s'affichent dans ce terminal", flush=True)
    print(f"Merchant Pay : connexion Google {'activée' if config.GOOGLE_CLIENT_ID else 'non configurée (MP_GOOGLE_CLIENT_ID)'}", flush=True)
    notifications.start_loop()
    # Modèle de crédit chargé en arrière-plan (réentraîné s'il vient d'une autre version de scikit-learn)
    threading.Thread(target=_warm_credit, name="credit-model", daemon=True).start()
    yield


app = FastAPI(
    title="Merchant Pay API",
    version="7.0.0",
    description="Plateforme de suivi et de pilotage des encaissements électroniques des commerçants (FINOVIA – ENSM × SATIM).",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

for r in (auth, merchant, caisses, transactions, encaissements, dashboard, alertes, simulation, assistant, messages, credit, admin,
          activites, resume):
    app.include_router(r.router, prefix="/api")


@app.get("/api/ping", tags=["Système"])
def ping():
    """Le serveur répond (supervision). /api/sante est la santé du commerce connecté."""
    return {"statut": "ok", "version": app.version}


@app.get("/api/meta", tags=["Système"])
def meta(conn=Depends(get_db), lang: str = Depends(lang_dep)):
    return {
        "date_reference": get_as_of(conn).isoformat(),
        "langues": list(LANGS),
        "google_client_id": config.GOOGLE_CLIENT_ID or None,
        "version_consentement": config.CONSENT_VERSION,
        "envoi_email": "smtp" if mailer.smtp_configured() else "console",
        "version": app.version,
        "statuts": [{"valeur": k, "libelle": v} for k, v in STATUS[lang].items()],
        "canaux": [{"valeur": k, "libelle": v} for k, v in CHANNEL[lang].items()],
        "categories": [{"valeur": k, "libelle": v} for k, v in CATEGORY[lang].items()],
    }


# Vidéos de l'accueil et de la démonstration (lecture par plages d'octets : avance rapide, Safari)
if config.MEDIA_DIR.is_dir():
    app.mount("/media", StaticFiles(directory=config.MEDIA_DIR), name="media")

# Sert l'interface compilée (frontend/dist) si elle existe : une seule commande pour la démo.
if (config.FRONTEND_DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        file = config.FRONTEND_DIST / path
        if path and file.is_file() and config.FRONTEND_DIST.resolve() in file.resolve().parents:
            return FileResponse(file)
        # La page est revalidée à chaque visite : après une mise à jour, le navigateur charge la nouvelle interface
        return FileResponse(config.FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-cache"})
