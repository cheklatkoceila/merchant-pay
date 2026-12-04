"""Moteur d'alertes à règles et recommandations (aucun modèle d'IA requis par le cahier des charges).

Règles du cahier des charges (seuils réglables par le commerçant) :
  1. Baisse significative des encaissements par rapport à la semaine précédente
  2. Absence de transactions pendant une durée définie
  3. Augmentation inhabituelle des transactions rejetées
  4. Atteinte de l'objectif mensuel d'encaissement
Règles complémentaires : objectif en danger (projection Monte Carlo), journée inhabituelle
(score robuste médiane / MAD par jour de semaine), trésorerie tendue (charges du mois vs projection). Une hausse des rejets est accompagnée
d'un diagnostic (caisse, paiement en ligne, heure, fin de mois, gros montants) et une baisse est
expliquée par le calendrier algérien quand un jour férié tombe dans la période.
Tous les textes sont produits dans la langue demandée (voir i18n.py).
"""
from __future__ import annotations

import sqlite3

import pandas as pd

from . import calendar_dz
from .analytics import daily_accepted, kpis, load_tx, peaks, wd_name
from .forecast import month_end_forecast
from .i18n import CHANNEL, caisse_label, da as _da, days, dm, dmy, label, month_label, pct as _pct, ratio, tr

LEVEL_ORDER = {"critique": 0, "attention": 1, "info": 2, "succes": 3}


# Formats en français par défaut (utilisés aussi par d'autres modules)
def da(x: float, lang: str = "fr") -> str:
    return _da(x, lang)


def pct(x: float, digits: int = 0, lang: str = "fr") -> str:
    return _pct(x, lang, digits)


def _win(df: pd.DataFrame, a: pd.Timestamp, b: pd.Timestamp) -> pd.DataFrame:
    return df[(df.transaction_date > a) & (df.transaction_date <= b)]


def _acc(df: pd.DataFrame) -> pd.DataFrame:
    return df[df.transaction_status == "Accepted"]


def _alert(kind, level, title, message, date, current=True, detail=None, values=None, link=None) -> dict:
    return {"id": f"{kind}-{date}", "type": kind, "niveau": level, "titre": title, "message": message,
            "detail": detail, "date": date, "en_cours": current, "valeurs": values or {}, "lien": link}


def _caisse_names(conn: sqlite3.Connection, merchant_id: str, lang: str) -> dict[str, str]:
    rows = conn.execute("SELECT caisse_id, nom, type, rang FROM caisses WHERE merchant_id = ?", (merchant_id,)).fetchall()
    return {r["caisse_id"]: caisse_label(r["nom"], r["type"], r["rang"], lang) for r in rows}


def rejection_diagnosis(cur: pd.DataFrame, base: pd.DataFrame, names: dict[str, str], lang: str) -> dict:
    """Causes probables des refus des 7 derniers jours, de la plus nette à la moins nette, avec l'action à mener."""
    L = lang
    D = lambda x: _da(x, L)  # noqa: E731
    P = lambda x, d=0: _pct(x, L, d)  # noqa: E731
    dec = cur[cur.transaction_status == "Declined"]
    out = {"refus": int(len(dec)), "taux": round(float(len(dec) / len(cur)), 4) if len(cur) else 0.0, "causes": [],
           "taux_reference": round(float((base.transaction_status == "Declined").mean()), 4) if len(base) else None}
    if len(dec) < 3:
        return out
    causes = []
    # 1. une caisse concentre les refus
    if "caisse_id" in cur and cur.caisse_id.notna().any() and cur.caisse_id.nunique() >= 2:
        share_dec = dec.caisse_id.value_counts(normalize=True)
        share_tx = cur.caisse_id.value_counts(normalize=True)
        c = share_dec.idxmax()
        if share_dec[c] >= 0.5 and share_dec[c] >= share_tx.get(c, 0) + 0.15:
            causes.append((share_dec[c] - share_tx.get(c, 0), "caisse", tr(L, "diag_caisse", caisse=names.get(c, c),
                           part=P(share_dec[c]), part_tx=P(share_tx.get(c, 0))), tr(L, "diag_caisse_act"), {"caisse_id": c}))
    # 2. paiement en ligne
    ecom = cur[cur.payment_channel == "E-commerce (CIB / Edahabia)"]
    if len(ecom) >= 3:
        part = float((dec.payment_channel == "E-commerce (CIB / Edahabia)").mean())
        rate = float((ecom.transaction_status == "Declined").mean())
        if part >= 0.4 and rate >= 0.2:
            causes.append((part - len(ecom) / len(cur), "en_ligne", tr(L, "diag_ecom", part=P(part), taux=P(rate)),
                           tr(L, "diag_ecom_act"), {}))
    # 3. créneau de deux heures
    slot = (dec.transaction_date.dt.hour // 2) * 2
    if len(slot):
        top = int(slot.value_counts().idxmax())
        part = float((slot == top).mean())
        part_tx = float(((cur.transaction_date.dt.hour // 2) * 2 == top).mean())
        if part >= 0.4 and part >= part_tx + 0.15:
            causes.append((part - part_tx, "heure", tr(L, "diag_heure", debut=top, fin=top + 2, part=P(part)),
                           tr(L, "diag_heure_act"), {"debut": top}))
    # 4. fin de mois (sur 35 jours, pour couvrir un passage de mois)
    hist = pd.concat([base, cur])
    if len(hist) >= 40:
        end_mask = hist.transaction_date.dt.day >= 25
        if end_mask.sum() >= 10 and (~end_mask).sum() >= 10:
            r_end = float((hist[end_mask].transaction_status == "Declined").mean())
            r_rest = float((hist[~end_mask].transaction_status == "Declined").mean())
            if r_end >= 1.5 * r_rest and r_end - r_rest >= 0.05:
                causes.append((r_end - r_rest, "fin_mois", tr(L, "diag_fin_mois", fin=P(r_end), reste=P(r_rest)),
                               tr(L, "diag_fin_mois_act"), {}))
    # 5. gros montants
    if len(hist) >= 40:
        cut = float(hist.amount.quantile(0.9))
        big = hist[hist.amount >= cut]
        r_big = float((big.transaction_status == "Declined").mean()) if len(big) else 0.0
        r_all = float((hist.transaction_status == "Declined").mean())
        if len(big) >= 8 and r_big >= 1.8 * r_all and r_big - r_all >= 0.08:
            causes.append((r_big - r_all, "montant", tr(L, "diag_montant", taux=P(r_big), seuil=D(cut)),
                           tr(L, "diag_montant_act"), {}))
    causes.sort(key=lambda c: -c[0])
    out["causes"] = [{"cause": k, "message": msg, "action": act, "valeurs": v} for _, k, msg, act, v in causes[:3]]
    if not out["causes"]:
        out["causes"] = [{"cause": "aucune", "message": tr(L, "diag_none"), "action": tr(L, "diag_none_act"), "valeurs": {}}]
    # Montant récupérable par mois si le taux revient au niveau de référence
    ref = out["taux_reference"]
    if ref is not None and out["taux"] > ref:
        lost = float(dec.amount.sum()) / 7 * 30 * (1 - ref / out["taux"])
        out["recuperable_mois"] = round(lost, 2)
        out["recuperation"] = tr(L, "diag_recovery", cible=P(ref), montant=D(lost))
    return out


def evaluate(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, lang: str = "fr",
             peak_range: tuple | None = None) -> dict:
    L = lang
    D = lambda x: _da(x, L)  # noqa: E731
    P = lambda x, d=0: _pct(x, L, d)  # noqa: E731
    today = as_of.normalize()
    df = load_tx(conn, merchant["merchant_id"], start=today - pd.Timedelta(days=160), end=as_of)
    seuil = float(merchant["drop_threshold_pct"]) / 100
    jours = int(merchant["inactivity_days"])
    pts = float(merchant["rejection_increase_pts"]) / 100
    goal = float(merchant["monthly_goal"] or 0)
    d7, d14, d35 = (pd.Timedelta(days=x) for x in (7, 14, 35))
    cur, prev, base = _win(df, as_of - d7, as_of), _win(df, as_of - d14, as_of - d7), _win(df, as_of - d35, as_of - d7)
    last7 = {"date_debut": (as_of - pd.Timedelta(days=6)).date().isoformat(), "date_fin": as_of.date().isoformat()}
    alerts: list[dict] = []
    facts: dict = {}

    # 1. Baisse (ou hausse) des encaissements sur 7 jours glissants
    enc_cur, enc_prev = _acc(cur).amount.sum(), _acc(prev).amount.sum()
    if enc_prev > 0:
        var = enc_cur / enc_prev - 1
        facts["variation_7j"] = var
        if var <= -seuil:
            by_ch = (_acc(cur).groupby("payment_channel").amount.sum()
                     .subtract(_acc(prev).groupby("payment_channel").amount.sum(), fill_value=0))
            detail = None
            if len(by_ch) and by_ch.min() < 0:
                ch = by_ch.idxmin()
                prev_ch = _acc(prev)[_acc(prev).payment_channel == ch].amount.sum()
                if prev_ch:
                    detail = tr(L, "drop_detail", canal=label(CHANNEL, L, ch), pct=P(by_ch[ch] / prev_ch))
            holidays = calendar_dz.in_window(as_of - d7 + pd.Timedelta(seconds=1), as_of)
            if holidays:
                names = ", ".join(f"{tr(L, ev[1])} ({dm(pd.Timestamp(ev[0]))})" for ev in holidays)
                explained = tr(L, "cal_explained", evenements=names)
                detail = f"{detail} {explained}" if detail else explained
                facts["baisse_expliquee"] = names
            alerts.append(_alert(
                "baisse_activite", "critique" if var <= -2 * seuil else "attention", tr(L, "drop_title"),
                tr(L, "drop_msg", pct=P(-var), cur=D(enc_cur), prev=D(enc_prev)), as_of.date().isoformat(), detail=detail,
                values={"variation": round(var, 4), "encaisse_7j": round(enc_cur, 2), "encaisse_7j_precedents": round(enc_prev, 2)},
                link={"page": "encaissements"}))
        elif var >= seuil:
            alerts.append(_alert("hausse_activite", "succes", tr(L, "rise_title"),
                                 tr(L, "rise_msg", pct=P(var), cur=D(enc_cur), prev=D(enc_prev)), as_of.date().isoformat(),
                                 values={"variation": round(var, 4)}))

    # 2. Absence de transactions (en cours et historique sur 120 jours)
    if len(df):
        last = df.transaction_date.max()
        idle = int((as_of - last).total_seconds() // 86400)
        if idle >= jours:
            alerts.append(_alert(
                "inactivite", "critique" if idle >= 2 * jours else "attention", tr(L, "idle_title"),
                tr(L, "idle_msg", duree=days(idle, L), date=dmy(last), heure=f"{last:%H:%M}"), as_of.date().isoformat(),
                values={"jours": idle, "derniere_transaction": last.isoformat()}))
            facts["inactif"] = idle
        seen = pd.Series(sorted(df[df.transaction_date >= today - pd.Timedelta(days=120)].transaction_date.dt.normalize().unique()))
        for a, b in zip(seen[:-1], seen[1:]):
            gap = (b - a).days - 1
            if gap >= jours:
                first, end = a + pd.Timedelta(days=1), b - pd.Timedelta(days=1)
                alerts.append(_alert(
                    "inactivite", "info", tr(L, "gap_title"),
                    tr(L, "gap_msg", debut=dm(first), fin=dmy(end), duree=days(gap, L)), end.date().isoformat(), current=False,
                    values={"jours": gap, "debut": first.date().isoformat(), "fin": end.date().isoformat()},
                    link={"page": "transactions", "filtres": {"date_debut": (a - pd.Timedelta(days=2)).date().isoformat(),
                                                              "date_fin": (b + pd.Timedelta(days=2)).date().isoformat()}}))
    else:
        alerts.append(_alert("inactivite", "attention", tr(L, "empty_title"), tr(L, "empty_msg"), as_of.date().isoformat()))

    # 3. Hausse inhabituelle des rejets : 7 derniers jours vs les 28 jours précédents
    if len(cur) >= 5 and len(base) >= 10:
        r_cur = float((cur.transaction_status == "Declined").mean())
        r_base = float((base.transaction_status == "Declined").mean())
        facts["taux_rejet_7j"], facts["taux_rejet_base"] = r_cur, r_base
        if r_cur - r_base >= pts:
            stats = cur.groupby("payment_channel").transaction_status.agg(
                n="size", dec=lambda s: int((s == "Declined").sum()))
            stats = stats[stats.n >= 3]
            detail = None
            if len(stats) and stats.dec.max() > 0:
                stats["taux"] = stats.dec / stats.n
                ch = stats.sort_values(["dec", "taux"], ascending=False).index[0]  # canal qui rejette le plus
                facts["canal_rejets"] = ch
                detail = tr(L, "rej_detail", canal=label(CHANNEL, L, ch), taux=P(stats.taux[ch]), dec=int(stats.dec[ch]),
                            n=int(stats.n[ch]), montant=D(cur[cur.transaction_status == "Declined"].amount.sum()))
            diag = rejection_diagnosis(cur, base, _caisse_names(conn, merchant["merchant_id"], L), L)
            facts["diagnostic_rejets"] = diag
            first = diag["causes"][0] if diag["causes"] else None
            if first and first["cause"] != "aucune":
                detail = first["message"]
            alerts.append(_alert(
                "hausse_rejets", "critique" if r_cur - r_base >= 2 * pts else "attention", tr(L, "rej_title"),
                tr(L, "rej_msg", cur=P(r_cur), base=P(r_base)), as_of.date().isoformat(), detail=detail,
                values={"taux_7j": round(r_cur, 4), "taux_reference": round(r_base, 4), "diagnostic": diag},
                link={"page": "transactions", "filtres": {"statut": "Declined", **last7}}))

    # 4. Objectif mensuel : atteint (mois en cours + 3 mois précédents) ou en danger
    if goal > 0:
        m_start = today.replace(day=1)
        acc = _acc(df)
        for k in range(0, 4):
            ms = m_start - pd.DateOffset(months=k)
            me = (ms + pd.offsets.MonthEnd(0)) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
            sub = acc[(acc.transaction_date >= ms) & (acc.transaction_date <= min(me, as_of))].sort_values("transaction_date")
            cum = sub.amount.cumsum()
            if len(cum) and cum.iloc[-1] >= goal:
                when = sub.transaction_date[cum >= goal].iloc[0]
                title = tr(L, "goal_title_now") if k == 0 else tr(L, "goal_title_past", mois=month_label(ms, L))
                msg_key = "goal_msg_now" if k == 0 else "goal_msg_past"
                alerts.append(_alert(
                    "objectif_atteint", "succes", title,
                    tr(L, msg_key, objectif=D(goal), date=dmy(when), encaisse=D(cum.iloc[-1])), when.date().isoformat(),
                    current=(k == 0), values={"objectif": goal, "encaisse": round(float(cum.iloc[-1]), 2), "mois": ms.strftime("%Y-%m")}))
        fc = month_end_forecast(df, as_of, goal, lang=L, charges=float(merchant.get("charges_mensuelles") or 0))
        facts["prevision"] = fc
        if fc["atteint_le"] is None and fc["jours_restants"] > 0 and (fc["probabilite_objectif"] or 0) < 0.5:
            alerts.append(_alert(
                "objectif_en_danger", "attention", tr(L, "risk_title"),
                tr(L, "risk_msg", mois=fc["libelle_mois"], projection=D(fc["projection"]), part=P(fc["projection"] / goal),
                   proba=P(fc["probabilite_objectif"])), as_of.date().isoformat(),
                detail=tr(L, "risk_detail", necessaire=D(fc["necessaire_par_jour"]), rythme=D(fc["rythme_recent_jour"])),
                values={"projection": fc["projection"], "probabilite": fc["probabilite_objectif"]},
                link={"page": "simulateur"}))

    # 4 bis. Trésorerie : les encaissements du mois couvriront-ils les charges fixes saisies par le commerçant ?
    charges = float(merchant.get("charges_mensuelles") or 0)
    if charges > 0:
        fc_c = facts.get("prevision") or month_end_forecast(df, as_of, goal, lang=L, charges=charges)
        facts["prevision_charges"] = fc_c
        risk = fc_c.get("probabilite_charges_non_couvertes") or 0
        if fc_c["jours_restants"] > 0 and risk >= 0.4:
            alerts.append(_alert(
                "tresorerie", "critique" if risk >= 0.7 else "attention", tr(L, "treso_title"),
                tr(L, "treso_msg", proba=P(risk), mois=fc_c["libelle_mois"], charges=D(charges)), as_of.date().isoformat(),
                detail=tr(L, "treso_detail", p50=D(fc_c["p50"]), manque=D(fc_c["manque_median"] or 0)),
                values={"probabilite": risk, "charges": charges, "p50": fc_c["p50"], "manque": fc_c["manque_median"]},
                link={"page": "simulateur"}))

    # 5. Journées inhabituelles (60 derniers jours) : écart robuste au même jour de semaine
    daily = daily_accepted(df, today - pd.Timedelta(days=159), today)
    found = []
    for d in daily.index[daily.index >= today - pd.Timedelta(days=59)]:
        ref = daily[[d - pd.Timedelta(weeks=w) for w in range(1, 9) if d - pd.Timedelta(weeks=w) in daily.index]]
        if len(ref) < 6:
            continue
        med = float(ref.median())
        mad = float((ref - med).abs().median())
        if med <= 0 or mad <= 0:
            continue
        z = (daily[d] - med) / (1.4826 * mad)
        if (z >= 3.5 and daily[d] >= 2 * med) or (z <= -3.5 and 0 < daily[d] < 0.3 * med):
            found.append((d, z, med))
    for d, z, med in found[-3:]:
        high = z > 0
        jour = wd_name(d.weekday(), L)
        jour = jour.lower() if L == "fr" else jour
        alerts.append(_alert(
            "anomalie", "info" if high else "attention", tr(L, "anom_high_title" if high else "anom_low_title"),
            tr(L, "anom_msg", jour=jour, date=dm(d), montant=D(daily[d]), ratio=ratio(daily[d] / med, L), reference=D(med)),
            d.date().isoformat(), current=d >= today - pd.Timedelta(days=6),
            values={"score_robuste": round(float(z), 2), "encaisse": round(float(daily[d]), 2), "reference": round(med, 2)},
            link={"page": "transactions", "filtres": {"date_debut": d.date().isoformat(), "date_fin": d.date().isoformat()}}))

    alerts.sort(key=lambda a: (not a["en_cours"], LEVEL_ORDER[a["niveau"]], -int(a["date"].replace("-", ""))))
    recos = recommendations(df, merchant, as_of, alerts, facts, L, peak_range)
    resume = {lvl: sum(1 for a in alerts if a["en_cours"] and a["niveau"] == lvl) for lvl in LEVEL_ORDER}
    diag = facts.get("diagnostic_rejets") or rejection_diagnosis(cur, base, _caisse_names(conn, merchant["merchant_id"], L), L)
    return {"date_reference": as_of.isoformat(), "resume": resume, "alertes": alerts, "recommandations": recos,
            "diagnostic_rejets": diag,
            "calendrier": calendar_dz.upcoming(df, as_of, merchant["category"], L),
            "parametres": {"seuil_baisse_pct": merchant["drop_threshold_pct"], "jours_inactivite": jours,
                           "hausse_rejets_pts": merchant["rejection_increase_pts"], "objectif_mensuel": goal,
                           "charges_mensuelles": charges}}


def recommendations(df: pd.DataFrame, merchant: dict, as_of: pd.Timestamp, alerts: list[dict], facts: dict,
                    lang: str = "fr", peak_range: tuple | None = None) -> list[dict]:
    """Conseils déduits des alertes en cours. Les meilleurs jours et créneaux se lisent sur les 30 derniers jours,
    ou sur la fenêtre `peak_range` (début, fin) quand le rapport mensuel la fournit, pour rester cohérents avec lui."""
    L = lang
    D = lambda x: _da(x, L)  # noqa: E731
    P = lambda x, d=0: _pct(x, L, d)  # noqa: E731
    today = as_of.normalize()
    types = {a["type"] for a in alerts if a["en_cours"]}
    out: list[dict] = []
    last30 = df[df.transaction_date > as_of - pd.Timedelta(days=30)]
    prev30 = df[(df.transaction_date > as_of - pd.Timedelta(days=60)) & (df.transaction_date <= as_of - pd.Timedelta(days=30))]
    k30, kp = kpis(last30), kpis(prev30)
    basket = k30["panier_moyen"]
    if peak_range:
        a, b = peak_range
        win = df[(df.transaction_date >= a) & (df.transaction_date <= b)]
        pk = peaks(win, a, b, L) if len(win) else None
        basket = kpis(win)["panier_moyen"] or basket
    else:
        pk = peaks(last30, today - pd.Timedelta(days=29), today, L) if len(last30) else None
    best_day = None
    if pk and pk["meilleur_jour_semaine"]:
        best_day = pk["meilleur_jour_semaine"].lower() if L == "fr" else pk["meilleur_jour_semaine"]

    def reco(rid, title, msg, why):
        out.append({"id": rid, "titre": tr(L, title), "message": msg, "pourquoi": why})

    if "hausse_rejets" in types:
        diag = facts.get("diagnostic_rejets") or {}
        first = (diag.get("causes") or [None])[0]
        why = tr(L, "reco_rej_why", cur=P(facts["taux_rejet_7j"]), base=P(facts["taux_rejet_base"]))
        if diag.get("recuperation"):
            why = f"{why} {diag['recuperation']}"
        if first and first["cause"] != "aucune":
            reco("reco-rejets", "reco_rej_title", first["action"], why)
        else:
            ch = facts.get("canal_rejets")
            key = {"E-commerce (CIB / Edahabia)": "reco_rej_ecom", "TPE / POS Terminal": "reco_rej_tpe"}.get(ch, "reco_rej_other")
            reco("reco-rejets", "reco_rej_title", tr(L, key) + tr(L, "reco_rej_suffix"), why)
    if "tresorerie" in types and facts.get("prevision_charges"):
        fc_c = facts["prevision_charges"]
        reco("reco-tresorerie", "reco_treso_title", tr(L, "reco_treso_msg", manque=D(fc_c["manque_median"] or 0)),
             tr(L, "reco_treso_why", proba=P(fc_c["probabilite_charges_non_couvertes"] or 0)))
    if "baisse_activite" in types and best_day:
        c = pk["creneau_de_pointe"]
        reco("reco-creneaux", "reco_slots_title",
             tr(L, "reco_slots_msg", jour=best_day, debut=c["debut"], fin=c["fin"], part=P(c["part_transactions"])),
             tr(L, "reco_slots_why", pct=P(-facts["variation_7j"])))
    fc = facts.get("prevision")
    if "objectif_en_danger" in types and fc and basket:
        per_day = fc["necessaire_par_jour"]
        reco("reco-rythme", "reco_pace_title",
             tr(L, "reco_pace_msg", objectif=D(fc["objectif"]), par_jour=D(per_day), ventes=f"{per_day / basket:.0f}",
                panier=D(basket)),
             tr(L, "reco_pace_why", projection=D(fc["projection"])))
    if "inactivite" in types:
        reco("reco-inactivite", "reco_idle_title", tr(L, "reco_idle_msg"),
             tr(L, "reco_idle_why", duree=days(int(facts.get("inactif") or 0), L)))
    if len(last30):
        share = float(last30.payment_channel.isin(["Mobile App", "Contactless / NFC"]).mean())
        if share < 0.25:
            reco("reco-mobile", "reco_mobile_title", tr(L, "reco_mobile_msg", part=P(share)), tr(L, "reco_mobile_why"))
        if k30["taux_remboursement"] > 0.05:
            reco("reco-remboursements", "reco_refund_title",
                 tr(L, "reco_refund_msg", part=P(k30["taux_remboursement"], 1), montant=D(k30["montant_rembourse"])),
                 tr(L, "reco_refund_why"))
        if kp["panier_moyen"] and k30["panier_moyen"] / kp["panier_moyen"] - 1 <= -0.10:
            reco("reco-panier", "reco_basket_title",
                 tr(L, "reco_basket_msg", pct=P(1 - k30["panier_moyen"] / kp["panier_moyen"]), cur=D(k30["panier_moyen"]),
                    prev=D(kp["panier_moyen"])),
                 tr(L, "reco_basket_why"))
    if not out and best_day:
        reco("reco-lancee", "reco_keep_title", tr(L, "reco_keep_msg", jour=best_day), tr(L, "reco_keep_why"))
    return out[:6]
