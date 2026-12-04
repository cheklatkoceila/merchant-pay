"""Corps des requêtes (validation Pydantic).

Les règles métier (e-mail, téléphone, mot de passe, consentement) sont vérifiées dans les routes
pour renvoyer des messages dans la langue de l'utilisateur.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    identifiant: str = Field(..., description="E-mail (ou identifiant commerçant, ex. MER-2535)")
    mot_de_passe: str


class RegisterIn(BaseModel):
    owner_name: str = Field(..., max_length=80, description="Nom complet du gérant")
    email: str = Field(..., max_length=120)
    phone: str = Field(..., max_length=30)
    business_name: str = Field(..., max_length=80)
    category: str
    city: str = ""
    address: str = ""
    mot_de_passe: str = Field(..., max_length=128)
    confirmation_mot_de_passe: str = Field(..., max_length=128)
    accepte_conditions: bool = Field(False, description="Consentement : loi n° 18-07 modifiée par la loi n° 25-11")


class GoogleIn(BaseModel):
    credential: str = Field(..., description="Jeton d'identité renvoyé par Google Identity Services")
    accepte_conditions: bool = False


class MerchantUpdate(BaseModel):
    owner_name: str | None = Field(None, min_length=3, max_length=80)
    business_name: str | None = Field(None, min_length=2, max_length=80)
    category: str | None = None
    city: str | None = None
    address: str | None = None
    phone: str | None = Field(None, max_length=30)
    email: str | None = Field(None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    monthly_goal: float | None = Field(None, ge=0)
    drop_threshold_pct: float | None = Field(None, gt=0, le=100)
    inactivity_days: int | None = Field(None, ge=1, le=60)
    rejection_increase_pts: float | None = Field(None, gt=0, le=100)
    charges_mensuelles: float | None = Field(None, ge=0, le=1e10, description="Charges fixes du mois : loyer, salaires…")
    notif_email: bool | None = Field(None, description="Recevoir les nouvelles alertes par e-mail")
    alert_email: str | None = Field(None, pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120,
                                    description="Adresse de réception des alertes (vide : l'adresse du compte)")


class PasswordChangeIn(BaseModel):
    actuel: str = Field("", max_length=128)
    nouveau: str = Field(..., max_length=128)
    confirmation: str = Field(..., max_length=128)


class ForgotIn(BaseModel):
    email: str = Field(..., max_length=120)


class ResetIn(BaseModel):
    email: str = Field(..., max_length=120)
    code: str = Field(..., max_length=12)
    mot_de_passe: str = Field(..., max_length=128)
    confirmation_mot_de_passe: str = Field(..., max_length=128)


class CaisseIn(BaseModel):
    nom: str = Field(..., min_length=2, max_length=40)
    type: Literal["comptoir", "en_ligne"] = "comptoir"


class CaisseUpdate(BaseModel):
    nom: str | None = Field(None, min_length=2, max_length=40)
    actif: bool | None = None


class ContactIn(BaseModel):
    nom: str = Field(..., max_length=80)
    email: str = Field(..., max_length=120)
    message: str = Field(..., max_length=2000)
    site: str = Field("", max_length=200, description="Champ piège : laissé vide par les humains")


class SuggestionIn(BaseModel):
    categorie: Literal["idee", "probleme", "autre"] = "idee"
    message: str = Field(..., max_length=2000)


class MessageStatusIn(BaseModel):
    statut: Literal["nouveau", "lu", "traite"]


class WhatIfIn(BaseModel):
    evolution_transactions_pct: float = Field(15, ge=-90, le=500)
    evolution_panier_pct: float = Field(0, ge=-90, le=500)
    taux_rejet_cible_pct: float | None = Field(None, ge=0, le=100)
    base: Literal["30_jours", "dernier_mois", "moyenne_3_mois"] = "30_jours"
    montee_progressive_mois: int = Field(0, ge=0, le=12, description="Mois pour atteindre le scénario (0 = effet immédiat)")


class InjectIn(BaseModel):
    scenario: Literal["ventes", "rejets"] = "ventes"
    nombre: int = Field(10, ge=1, le=100)


class VerifyIn(BaseModel):
    email: str = Field(..., max_length=120)
    code: str = Field(..., max_length=12, description="Code à 6 chiffres reçu par e-mail")


class ResendIn(BaseModel):
    email: str = Field(..., max_length=120)


class DecisionIn(BaseModel):
    action: str = Field(..., description="approve ou reject")
    motif: str = Field("", max_length=300, description="Obligatoire pour un refus")


class StatusIn(BaseModel):
    statut: str = Field(..., description="suspended (suspendre) ou approved (réactiver)")
    motif: str = Field("", max_length=300, description="Obligatoire pour une suspension")


class CreditSimulationIn(BaseModel):
    taux_rejet: float | None = Field(None, ge=0, le=0.6, description="Taux de rejet visé (0 à 0,6)")
    jours_actifs_mois: float | None = Field(None, ge=0, le=30, description="Jours d'activité par mois visés")
    hausse_ca_pct: float | None = Field(None, ge=-80, le=200, description="Évolution de l'encaissé (%)")


class CreditRequestIn(BaseModel):
    montant: int = Field(..., ge=50_000, le=50_000_000, description="Montant demandé (DA)")
    duree_mois: int = Field(..., ge=3, le=60)
    objet: str = Field("", max_length=300, description="Objet du financement (stock, équipement…)")


class CreditDecisionIn(BaseModel):
    decision: Literal["accordee", "refusee"]
    note: str = Field("", max_length=300, description="Obligatoire pour un refus")


class AdminMerchantIn(BaseModel):
    owner_name: str = Field(..., max_length=80)
    business_name: str = Field(..., max_length=80)
    email: str = Field(..., max_length=120)
    phone: str = Field(..., max_length=20)
    category: str
    city: str = Field("", max_length=60)
    address: str = Field("", max_length=160)
    mot_de_passe: str = Field(..., max_length=128)
    monthly_goal: float = Field(0, ge=0)
    consentement: bool = Field(False, description="Consentement recueilli auprès du commerçant (loi 18-07)")


class ActivityIn(BaseModel):
    """Nouvelle activité (autre commerce) gérée depuis le même compte."""
    nom: str = Field(..., min_length=2, max_length=80)
    categorie: str
    ville: str = Field("", max_length=60)
    adresse: str = Field("", max_length=160)
    telephone: str = Field("", max_length=30)
    objectif_mensuel: float = Field(0, ge=0, le=1e10)
    historique_demo: bool = Field(True, description="Ajouter 5 mois de transactions de démonstration")
    accepte_prix: bool = Field(False, description="Le commerçant accepte le prix mensuel de l'activité supplémentaire")
