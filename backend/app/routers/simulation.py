"""Fonctionnalité différenciante – simulateur commercial, et mécanisme de simulation de transactions."""
import sqlite3

import pandas as pd
from fastapi import APIRouter, Depends, Query

from .. import notifications
from ..analytics import load_tx
from ..db import get_db
from ..deps import as_of_dep, current_merchant, get_as_of
from ..i18n import lang_dep
from ..schemas import InjectIn, WhatIfIn
from ..simulation import goal_gap, inject, reset, seed_history, what_if

router = APIRouter(prefix="/simulation", tags=["Simulation"])


def _history(conn, m, as_of):
    return load_tx(conn, m["merchant_id"], as_of.normalize() - pd.DateOffset(months=4), as_of)


@router.post("/scenario")
def scenario(body: WhatIfIn, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
             as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    return what_if(_history(conn, m, as_of), m, as_of, body.evolution_transactions_pct, body.evolution_panier_pct,
                   body.taux_rejet_cible_pct, body.base, lang=lang, ramp_months=body.montee_progressive_mois)


@router.get("/objectif")
def objectif(cible: float = Query(..., gt=0), base: str = "30_jours", m: dict = Depends(current_merchant),
             conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep),
             lang: str = Depends(lang_dep)):
    return goal_gap(_history(conn, m, as_of), m, as_of, cible, base, lang)


@router.post("/injecter")
def injecter(body: InjectIn, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db)):
    rows = inject(conn, m, get_as_of(conn), body.scenario, body.nombre)
    notifications.check_soon(m["merchant_id"])  # e-mail d'alerte si le commerçant l'a activé
    return {"ajoutees": len(rows), "transactions": rows, "date_reference": get_as_of(conn).isoformat()}


@router.post("/historique")
def historique(jours: int = Query(120, ge=30, le=365), m: dict = Depends(current_merchant),
               conn: sqlite3.Connection = Depends(get_db)):
    n = seed_history(conn, m, get_as_of(conn), jours)
    return {"ajoutees": n}


@router.post("/reinitialiser")
def reinitialiser(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db)):
    return {"supprimees": reset(conn, m["merchant_id"])}
