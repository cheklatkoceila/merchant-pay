"""Module 4 – Tableau de bord, indicateurs de gestion, benchmark et prévision."""
import sqlite3

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends

from ..alerts import evaluate
from ..analytics import (benchmark, channels, heatmap, in_period, kpis, load_tx, peaks, period_bounds,
                         period_info, previous_period, series, variations, weekly_metrics)
from ..db import get_db
from ..deps import as_of_dep, current_merchant
from ..forecast import month_end_forecast
from ..health import merchant_health, metrics, score
from ..i18n import CATEGORY, CHANNEL, label, lang_dep, month_label

router = APIRouter(tags=["Tableau de bord"])


@router.get("/tableau-de-bord")
def dashboard(date_debut: str | None = None, date_fin: str | None = None, m: dict = Depends(current_merchant),
              conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep),
              lang: str = Depends(lang_dep)):
    start, end = period_bounds(as_of, date_debut, date_fin)
    p_start, p_end = previous_period(start, end)
    history_start = min(p_start, as_of.normalize() - pd.Timedelta(days=160))
    df = load_tx(conn, m["merchant_id"], history_start, max(end, as_of))
    cur, prev = in_period(df, start, end), in_period(df, p_start, p_end)
    k, kp = kpis(cur), kpis(prev)
    goal = float(m["monthly_goal"] or 0)
    al = evaluate(conn, m, as_of, lang)
    return {
        "date_reference": as_of.isoformat(),
        "periode": period_info(start, end),
        "periode_precedente": period_info(p_start, p_end),
        "indicateurs": k,
        "variations": variations(k, kp),
        "evolution": series(cur, start, end, lang=lang),
        "evolution_precedente": series(prev, p_start, p_end, lang=lang),
        "canaux": channels(cur, lang),
        "heatmap": heatmap(cur, lang),
        "pics": peaks(cur, start, end, lang),
        "objectif": month_end_forecast(df, as_of, goal, lang=lang) if goal > 0 else None,
        "alertes": {"resume": al["resume"], "principales": [a for a in al["alertes"] if a["en_cours"]][:3]},
        "anomalies": anomalies_in(al["alertes"], start, end),
        "signal": next((a for a in al["alertes"] if a["en_cours"] and a["type"] in SIGNALS and a["niveau"] in ("critique", "attention")), None),
    }


SIGNALS = ("baisse_activite", "hausse_rejets", "inactivite", "tresorerie", "objectif_en_danger", "anomalie")


def anomalies_in(alerts: list[dict], start: pd.Timestamp, end: pd.Timestamp) -> list[dict]:
    """Journées inhabituelles de la période, à marquer sur la courbe des encaissements."""
    a0, b0 = start.date().isoformat(), end.date().isoformat()
    return [{"date": a["date"], "sens": "haut" if a["niveau"] == "info" else "bas", "titre": a["titre"], "message": a["message"],
             "encaisse": a["valeurs"].get("encaisse"), "reference": a["valeurs"].get("reference")}
            for a in alerts if a["type"] == "anomalie" and a0 <= a["date"] <= b0]


def _div(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return np.divide(a, b, out=np.zeros_like(a), where=b != 0)


def _share(df: pd.DataFrame, chans: list[str]) -> float:
    return float(df.payment_channel.isin(chans).mean()) if len(df) else 0.0


@router.get("/indicateurs")
def indicateurs(date_debut: str | None = None, date_fin: str | None = None, m: dict = Depends(current_merchant),
                conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep),
                lang: str = Depends(lang_dep)):
    """Tous les indicateurs de gestion, regroupés par chapitre, avec période précédente et tendance hebdomadaire."""
    start, end = period_bounds(as_of, date_debut, date_fin)
    p_start, p_end = previous_period(start, end)
    df = load_tx(conn, m["merchant_id"], min(p_start, as_of.normalize() - pd.Timedelta(days=90)), max(end, as_of))
    cur, prev = in_period(df, start, end), in_period(df, p_start, p_end)
    k, kp = kpis(cur), kpis(prev)
    j, jp = period_info(start, end)["jours"], period_info(p_start, p_end)["jours"]
    w = weekly_metrics(cur, start, end)

    def item(cle, valeur, precedent, unite, meilleur_si, serie=None, **extra):
        rate = unite == "pct"
        return {"cle": cle, "valeur": None if valeur is None else round(float(valeur), 4),
                "precedent": None if precedent is None else round(float(precedent), 4),
                "ecart": None if valeur is None or precedent is None else round(float(valeur) - float(precedent), 4),
                "variation_pct": (None if rate or not precedent or valeur is None else round(float(valeur) / float(precedent) - 1, 4)),
                "unite": unite, "meilleur_si": meilleur_si,
                "serie": [round(float(x), 4) for x in (serie if serie is not None else [])], **extra}

    has_prev = kp["nb_transactions"] > 0
    pv = (lambda x: x) if has_prev else (lambda x: None)
    mob = ["Mobile App", "Contactless / NFC"]
    counts = cur.payment_channel.value_counts()
    top = counts.idxmax() if len(counts) else None
    goal = float(m["monthly_goal"] or 0)
    fc = month_end_forecast(df, as_of, goal, lang=lang) if goal > 0 else None

    chapters = [
        {"cle": "activite", "indicateurs": [
            item("montant_encaisse", k["montant_encaisse"], pv(kp["montant_encaisse"]), "da", "haut", w.enc),
            item("nb_transactions", k["nb_transactions"], pv(kp["nb_transactions"]), "nb", "haut", w.n),
            item("panier_moyen", k["panier_moyen"], pv(kp["panier_moyen"]), "da", "haut", _div(w.enc, w.acc)),
            item("encaisse_par_jour", k["montant_encaisse"] / j, pv(kp["montant_encaisse"] / jp), "da", "haut", _div(w.enc, w.jours)),
            item("ventes_brutes", k["ventes_brutes"], pv(kp["ventes_brutes"]), "da", "haut", w.enc + w.ref_amt),
        ]},
        {"cle": "qualite", "indicateurs": [
            item("taux_acceptation", k["taux_acceptation"], pv(kp["taux_acceptation"]), "pct", "haut", _div(w.acc, w.n)),
            item("taux_rejet", k["taux_rejet"], pv(kp["taux_rejet"]), "pct", "bas", _div(w.dec, w.n)),
            item("taux_remboursement", k["taux_remboursement"], pv(kp["taux_remboursement"]), "pct", "bas", _div(w.ref, w.acc + w.ref)),
            item("taux_annulation", k["taux_annulation"], pv(kp["taux_annulation"]), "pct", "bas", _div(w.can, w.n)),
            item("montant_rejete", k["montant_rejete"], pv(kp["montant_rejete"]), "da", "bas", w.rej_amt),
        ]},
        {"cle": "canaux", "indicateurs": [
            item("part_mobile_sans_contact", _share(cur, mob), pv(_share(prev, mob)), "pct", "haut", _div(w.mob, w.n)),
            item("part_ecommerce", _share(cur, ["E-commerce (CIB / Edahabia)"]), pv(_share(prev, ["E-commerce (CIB / Edahabia)"])),
                 "pct", "haut", _div(w.ecom, w.n)),
            item("canal_principal", (counts.max() / len(cur)) if top else None, pv(_share(prev, [top])) if top else None,
                 "pct", "neutre", canal=top, canal_libelle=label(CHANNEL, lang, top) if top else None),
        ]},
        {"cle": "objectif", "mois": fc["libelle_mois"] if fc else None, "indicateurs": [
            item("progression_objectif", fc["progression"] if fc else None, None, "pct", "haut", objectif=goal or None,
                 atteint_le=fc["atteint_le"] if fc else None),
            item("projection_fin_mois", fc["projection"] if fc else None, None, "da", "haut",
                 bas=fc["p10"] if fc else None, haut=fc["p90"] if fc else None),
            item("probabilite_objectif", fc["probabilite_objectif"] if fc else None, None, "pct", "haut"),
            item("necessaire_par_jour", fc["necessaire_par_jour"] if fc else None, None, "da", "bas",
                 rythme_actuel=fc["rythme_recent_jour"] if fc else None),
        ]},
    ]
    return {"date_reference": as_of.isoformat(), "periode": period_info(start, end),
            "periode_precedente": period_info(p_start, p_end) if has_prev else None,
            "semaines": [b.date().isoformat() for b in w.index],
            "jours_semaines": [int(x) for x in w.jours],  # 7 = semaine complète (dimanche -> samedi)
            "objectif": goal or None, "chapitres": chapters}


@router.get("/benchmark")
def bench(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
          as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    return benchmark(conn, m, as_of, lang=lang)


@router.get("/prevision")
def prevision(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
              as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    df = load_tx(conn, m["merchant_id"], as_of.normalize() - pd.Timedelta(days=90), as_of)
    return month_end_forecast(df, as_of, float(m["monthly_goal"] or 0), lang=lang)



@router.get("/sante")
def health(m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
           as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    """Score de santé du commerce (0 à 100) et ses cinq facteurs expliqués."""
    return merchant_health(conn, m, as_of, lang)


@router.get("/rapport")
def monthly_report(mois: str | None = None, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
                   as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    """Rapport mensuel imprimable : indicateurs du mois, comparaison au mois précédent, alertes et conseils."""
    first = conn.execute("SELECT MIN(transaction_date) FROM transactions WHERE merchant_id = ?", (m["merchant_id"],)).fetchone()[0]
    months = []
    if first:
        cursor = pd.Timestamp(first).normalize().replace(day=1)
        while cursor <= as_of:
            months.append({"mois": cursor.strftime("%Y-%m"), "libelle": month_label(cursor, lang, capital=True)})
            cursor += pd.DateOffset(months=1)
    try:
        ms = pd.Timestamp(f"{mois}-01") if mois else as_of.normalize().replace(day=1)
    except ValueError:
        ms = as_of.normalize().replace(day=1)
    me = min(ms + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1), as_of)
    ps = ms - pd.DateOffset(months=1)
    pe = ms - pd.Timedelta(seconds=1)
    df = load_tx(conn, m["merchant_id"], ps - pd.Timedelta(days=62), me)
    cur, prev = in_period(df, ms, me), in_period(df, ps, pe)
    k, kp = kpis(cur), kpis(prev)
    goal = float(m["monthly_goal"] or 0)
    reached = None
    if goal and len(cur):
        acc = cur[cur.transaction_status == "Accepted"].sort_values("transaction_date")
        hit = acc[acc.amount.cumsum() >= goal]
        reached = hit.transaction_date.iloc[0].date().isoformat() if len(hit) else None
    al = evaluate(conn, m, me, lang, peak_range=(ms, me)) if len(df) else {"alertes": [], "recommandations": []}
    in_month = [a for a in al["alertes"] if ms.date().isoformat() <= a["date"] <= me.date().isoformat()]
    h = score(metrics(df, me, goal), lang)
    return {
        "mois": ms.strftime("%Y-%m"), "libelle": month_label(ms, lang, capital=True),
        "libelle_precedent": month_label(ps, lang, capital=True),
        "complet": bool(me >= ms + pd.offsets.MonthEnd(0)), "periode": period_info(ms, me), "mois_disponibles": months,
        "commercant": {"merchant_id": m["merchant_id"], "business_name": m["business_name"], "owner_name": m["owner_name"],
                       "city": m["city"], "categorie_libelle": label(CATEGORY, lang, m["category"])},
        "indicateurs": k, "precedent": kp, "variations": variations(k, kp),
        "serie": series(cur, ms, me, "jour", lang), "canaux": channels(cur, lang),
        "pics": peaks(cur, ms, me, lang) if len(cur) else None,
        "objectif": {"montant": goal, "progression": round(k["montant_encaisse"] / goal, 4) if goal else None, "atteint_le": reached},
        "alertes": in_month, "recommandations": al["recommandations"], "sante": h,
        "genere_le": as_of.isoformat(),
    }
