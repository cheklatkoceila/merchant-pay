"""Module 3 – Suivi des encaissements : synthèse, évolution par période, comparaison de deux périodes."""
import sqlite3

import pandas as pd
from fastapi import APIRouter, Depends, Query

from ..analytics import (channels, in_period, kpis, load_tx, period_bounds, period_info, series,
                         status_breakdown, variations)
from ..db import get_db
from ..deps import as_of_dep, current_merchant
from ..i18n import da, lang_dep, num, pct, tr
from .caisses import caisses_with_stats

router = APIRouter(prefix="/encaissements", tags=["Encaissements"])


def synthesis_lines(k: dict, lang: str = "fr") -> list[str]:
    L = lang
    lines = [tr(L, "syn_enc", montant=da(k["montant_encaisse"], L), n=num(k["nb_acceptees"], L), panier=da(k["panier_moyen"], L))]
    if k["nb_rejetees"]:
        lines.append(tr(L, "syn_rej", n=num(k["nb_rejetees"], L), montant=da(k["montant_rejete"], L), taux=pct(k["taux_rejet"], L, 1)))
    if k["nb_remboursees"]:
        lines.append(tr(L, "syn_ref", n=num(k["nb_remboursees"], L), montant=da(k["montant_rembourse"], L),
                        taux=pct(k["taux_remboursement"], L, 1)))
    if k["nb_annulees"]:
        lines.append(tr(L, "syn_can", n=num(k["nb_annulees"], L), montant=da(k["montant_annule"], L)))
    return lines


@router.get("/synthese")
def synthese(date_debut: str | None = None, date_fin: str | None = None, m: dict = Depends(current_merchant),
             conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep),
             lang: str = Depends(lang_dep)):
    start, end = period_bounds(as_of, date_debut, date_fin)
    df = load_tx(conn, m["merchant_id"], start, end)
    k = kpis(df)
    tills = [c for c in caisses_with_stats(conn, m["merchant_id"], start, end, lang) if c["actif"] or c["nb_transactions"]]
    return {"periode": period_info(start, end), "indicateurs": k, "par_statut": status_breakdown(df, lang),
            "par_canal": channels(df, lang), "par_caisse": tills, "synthese": synthesis_lines(k, lang)}


@router.get("/evolution")
def evolution(date_debut: str | None = None, date_fin: str | None = None,
              granularite: str = Query("jour", pattern="^(jour|semaine|mois)$"),
              m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
              as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    start, end = period_bounds(as_of, date_debut, date_fin, default_days=90)
    df = load_tx(conn, m["merchant_id"], start, end)
    return {"periode": period_info(start, end), "granularite": granularite, "serie": series(df, start, end, granularite, lang)}


@router.get("/comparaison")
def comparaison(p1_debut: str, p1_fin: str, p2_debut: str, p2_fin: str, m: dict = Depends(current_merchant),
                conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep)):
    """p1 = période analysée, p2 = période de référence."""
    s1, e1 = period_bounds(as_of, p1_debut, p1_fin)
    s2, e2 = period_bounds(as_of, p2_debut, p2_fin)
    df = load_tx(conn, m["merchant_id"], min(s1, s2), max(e1, e2))
    d1, d2 = in_period(df, s1, e1), in_period(df, s2, e2)
    k1, k2 = kpis(d1), kpis(d2)
    j1, j2 = period_info(s1, e1)["jours"], period_info(s2, e2)["jours"]
    return {
        "periode_1": {**period_info(s1, e1), "indicateurs": k1, "serie": series(d1, s1, e1)},
        "periode_2": {**period_info(s2, e2), "indicateurs": k2, "serie": series(d2, s2, e2)},
        "variations": variations(k1, k2),
        "encaisse_par_jour": {"periode_1": round(k1["montant_encaisse"] / j1, 2), "periode_2": round(k2["montant_encaisse"] / j2, 2)},
    }
