"""Résumé en un clic, dans la langue choisie (en-tête X-Lang) : activité d'un commerce ou de toutes les activités."""
import sqlite3

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from .. import summary
from ..db import get_db
from ..deps import account_of, as_of_dep, current_merchant
from ..i18n import lang_dep, tr
from .activites import overview

router = APIRouter(tags=["Résumé"])


@router.get("/resume")
def resume(contexte: str = Query("tableau", pattern="^(tableau|global)$"), date_debut: str | None = None, date_fin: str | None = None,
           m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep),
           lang: str = Depends(lang_dep)):
    if contexte == "global":
        data = overview(date_debut, date_fin, account_of(m), conn, as_of, lang)
        if not data["activites"]:
            raise HTTPException(404, tr(lang, "err_not_found"))
        return summary.overview(data, lang)
    return summary.dashboard(conn, m, as_of, lang, date_debut, date_fin)
