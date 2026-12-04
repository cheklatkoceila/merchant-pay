"""Module 5 – Alertes et recommandations."""
import sqlite3

import pandas as pd
from fastapi import APIRouter, Depends

from ..alerts import evaluate
from ..db import get_db
from ..deps import as_of_dep, current_merchant
from ..i18n import lang_dep

router = APIRouter(prefix="/alertes", tags=["Alertes"])


@router.get("")
def alertes(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
            as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    return evaluate(conn, m, as_of, lang)
