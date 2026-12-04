"""Assistant du commerçant : questions en langage courant, réponses calculées sur ses propres chiffres."""
import sqlite3
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..assistant import T, answer
from ..db import get_db
from ..deps import as_of_dep, current_merchant
from ..i18n import lang_dep

router = APIRouter(tags=["Assistant"])


class QuestionIn(BaseModel):
    question: str = Field(..., min_length=1, max_length=300)
    langue: Literal["fr", "en", "ar"] | None = Field(None, description="Langue imposée de la réponse (celle de la voix choisie) ; "
                                                                       "sinon la langue de la question")


@router.post("/assistant")
def ask(body: QuestionIn, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
        as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    return answer(conn, m, as_of, body.question, lang, force_lang=body.langue)


@router.get("/assistant/suggestions")
def suggestions(m: dict = Depends(current_merchant), lang: str = Depends(lang_dep)):
    return {"suggestions": T[lang]["examples"]}
