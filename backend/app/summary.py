"""Résumés en un clic, dans la langue de l'interface (français, anglais, arabe).

Deux résumés côté serveur, rédigés à partir des mêmes calculs que les pages qu'ils résument :
- « tableau » : l'activité d'un commerce sur la période choisie (encaissé, évolution, refus, rythme, objectif, alertes,
  conseils) ;
- « global » : toutes les activités du compte (total, activité principale, hausses et baisses, alertes).
Le résumé du score de crédit est rédigé par l'interface à partir du dernier calcul (mêmes libellés que la page).
Chaque résumé est un titre, quelques paragraphes courts et une liste de points d'action : lisible à l'écran, à voix
haute (lecture vocale du navigateur) et réutilisable par l'application mobile."""
from __future__ import annotations

import sqlite3

import pandas as pd

from .alerts import evaluate
from .analytics import channels, in_period, kpis, load_tx, peaks, period_bounds, previous_period
from .forecast import month_end_forecast
from .i18n import da, dmy, num, pct

TXT = {
    "title_dash": {"fr": "Résumé de l'activité de {nom}", "en": "Activity summary for {nom}", "ar": "ملخص نشاط {nom}"},
    "period": {"fr": "Du {a} au {b}", "en": "From {a} to {b}", "ar": "من {a} إلى {b}"},
    "sales": {"fr": "{nom} a encaissé {montant} grâce à {n} ventes acceptées, soit un panier moyen de {panier}.",
              "en": "{nom} collected {montant} from {n} accepted sales, an average basket of {panier}.",
              "ar": "حصّل {nom} مبلغ {montant} من {n} عملية بيع مقبولة، أي بمتوسط سلة قدره {panier}."},
    "up": {"fr": "C'est {pct} de plus que la période précédente ({prev}).", "en": "That is {pct} more than the previous period ({prev}).",
           "ar": "أي بزيادة {pct} مقارنة بالفترة السابقة ({prev})."},
    "down": {"fr": "C'est {pct} de moins que la période précédente ({prev}).", "en": "That is {pct} less than the previous period ({prev}).",
             "ar": "أي بانخفاض {pct} مقارنة بالفترة السابقة ({prev})."},
    "flat": {"fr": "C'est stable par rapport à la période précédente.", "en": "That is stable compared with the previous period.",
             "ar": "وهو مستوى مستقر مقارنة بالفترة السابقة."},
    "noprev": {"fr": "Aucune période précédente à comparer.", "en": "No previous period to compare with.", "ar": "لا توجد فترة سابقة للمقارنة."},
    "nosales": {"fr": "Aucune vente acceptée sur la période.", "en": "No accepted sale over the period.", "ar": "لا توجد مبيعات مقبولة خلال الفترة."},
    "quality": {"fr": "Sur {n} transactions, {taux} ont été refusées ({ecart}) et {remb} remboursées.",
                "en": "Out of {n} transactions, {taux} were declined ({ecart}) and {remb} refunded.",
                "ar": "من أصل {n} معاملة، رُفضت {taux} ({ecart}) واستُرجعت {remb}."},
    "pts_up": {"fr": "+{v} pt par rapport à avant", "en": "+{v} pt vs before", "ar": "+{v} نقطة مقارنة بما قبل"},
    "pts_down": {"fr": "−{v} pt par rapport à avant", "en": "−{v} pt vs before", "ar": "−{v} نقطة مقارنة بما قبل"},
    "pts_same": {"fr": "stable", "en": "stable", "ar": "مستقر"},
    "rhythm": {"fr": "Meilleur jour : le {date} ({montant}). Vos clients paient surtout entre {h1} h et {h2} h, et le canal le plus utilisé est {canal} ({part} des transactions).",
               "en": "Best day: {date} ({montant}). Customers mostly pay between {h1}:00 and {h2}:00, and the most used channel is {canal} ({part} of transactions).",
               "ar": "أفضل يوم: {date} ({montant}). يدفع زبائنك غالبًا بين الساعة {h1} والساعة {h2}، والقناة الأكثر استعمالًا هي {canal} ({part} من المعاملات)."},
    "goal": {"fr": "Objectif de {mois} : {pct} atteint ({enc} sur {obj}). Au rythme actuel, le mois devrait finir vers {proj}.",
             "en": "{mois} goal: {pct} reached ({enc} of {obj}). At the current pace, the month should end around {proj}.",
             "ar": "هدف {mois}: تحقق {pct} ({enc} من {obj}). بالوتيرة الحالية، يُتوقع أن ينتهي الشهر عند حوالي {proj}."},
    "goal_done": {"fr": "Objectif de {mois} atteint le {date} : {enc} encaissés pour {obj} visés.",
                  "en": "{mois} goal reached on {date}: {enc} collected for a {obj} target.",
                  "ar": "تحقق هدف {mois} يوم {date}: تم تحصيل {enc} مقابل هدف {obj}."},
    "alerts": {"fr": "{alertes} : {liste}.", "en": "{alertes}: {liste}.", "ar": "{alertes}: {liste}."},
    "noalerts": {"fr": "Aucune alerte en cours : l'activité est normale.", "en": "No current alert: activity is normal.",
                 "ar": "لا توجد تنبيهات حالية: النشاط عادي."},
    "points_dash": {"fr": "À faire", "en": "What to do", "ar": "ما يجب فعله"},
    "nothing": {"fr": "Continuez ainsi : rien d'urgent à corriger.", "en": "Keep it up: nothing urgent to fix.",
                "ar": "واصل هكذا: لا يوجد ما يستعجل إصلاحه."},
    # vue globale
    "title_global": {"fr": "Résumé de toutes vos activités", "en": "Summary of all your businesses", "ar": "ملخص جميع أنشطتك"},
    "global_total": {"fr": "Vos {n} activités ont encaissé {montant} au total, pour {tx} transactions.",
                     "en": "Your {n} businesses collected {montant} in total, from {tx} transactions.",
                     "ar": "حصّلت أنشطتك الـ {n} ما مجموعه {montant}، من {tx} معاملة."},
    "global_best": {"fr": "{nom} apporte la plus grande part de l'encaissé ({part}).", "en": "{nom} brings the largest share of collections ({part}).",
                    "ar": "يساهم {nom} بأكبر حصة من المحصّل ({part})."},
    "global_up": {"fr": "Plus forte hausse : {nom} ({pct}).", "en": "Strongest growth: {nom} ({pct}).", "ar": "أقوى ارتفاع: {nom} ({pct})."},
    "global_down": {"fr": "À surveiller : {nom} recule de {pct}.", "en": "To watch: {nom} is down {pct}.", "ar": "يجب المتابعة: {nom} تراجع بـ {pct}."},
    "global_alerts": {"fr": "Sur l'ensemble : {alertes}.", "en": "Overall: {alertes}.", "ar": "في المجموع: {alertes}."},
    "global_crit": {"fr": "dont {n} critique", "en": "{n} of them critical", "ar": "منها {n} حرجة"},
    "global_line": {"fr": "{nom} : {montant} ({var}), {alertes}", "en": "{nom}: {montant} ({var}), {alertes}",
                    "ar": "{nom}: {montant} ({var})، {alertes}"},
    "points_global": {"fr": "Par activité", "en": "By business", "ar": "حسب النشاط"},
    "var_na": {"fr": "nouvelle", "en": "new", "ar": "جديد"},
}


def t(key: str, lang: str, **kw) -> str:
    e = TXT[key]
    return e.get(lang, e["fr"]).format(**kw)


def alerts_label(n: int, lang: str) -> str:
    """« 1 alerte en cours », « 3 alertes en cours » ; en arabe, singulier, duel, pluriel de 3 à 10 et au-delà."""
    if lang == "en":
        return "no current alert" if n == 0 else "1 current alert" if n == 1 else f"{n} current alerts"
    if lang == "ar":
        if n == 0:
            return "لا توجد تنبيهات حالية"
        if n == 1:
            return "تنبيه واحد حالي"
        if n == 2:
            return "تنبيهان حاليان"
        return f"{n} تنبيهات حالية" if n <= 10 else f"{n} تنبيهًا حاليًا"
    return "aucune alerte en cours" if n == 0 else "1 alerte en cours" if n == 1 else f"{n} alertes en cours"


def _signed(x: float, lang: str) -> str:
    return ("+" if x > 0 else "−" if x < 0 else "") + pct(abs(x), lang)


def _join(items: list[str], lang: str) -> str:
    sep = "، " if lang == "ar" else ", "
    return sep.join(items)


def dashboard(conn: sqlite3.Connection, m: dict, as_of: pd.Timestamp, lang: str, date_from: str | None = None,
              date_to: str | None = None) -> dict:
    start, end = period_bounds(as_of, date_from, date_to)
    p_start, p_end = previous_period(start, end)
    df = load_tx(conn, m["merchant_id"], min(p_start, as_of.normalize() - pd.Timedelta(days=160)), max(end, as_of))
    cur, prev = in_period(df, start, end), in_period(df, p_start, p_end)
    k, kp = kpis(cur), kpis(prev)
    name = m["business_name"]
    paras = []
    if k["nb_acceptees"]:
        s = t("sales", lang, nom=name, montant=da(k["montant_encaisse"], lang), n=num(k["nb_acceptees"], lang), panier=da(k["panier_moyen"], lang))
        if kp["montant_encaisse"]:
            v = (k["montant_encaisse"] - kp["montant_encaisse"]) / kp["montant_encaisse"]
            key = "up" if v > 0.005 else "down" if v < -0.005 else "flat"
            s += " " + t(key, lang, pct=pct(abs(v), lang), prev=da(kp["montant_encaisse"], lang))
        else:
            s += " " + t("noprev", lang)
        paras.append(s)
    else:
        paras.append(t("nosales", lang))
    if k["nb_transactions"]:
        gap = round((k["taux_rejet"] - kp["taux_rejet"]) * 100, 1) if kp["nb_transactions"] else 0
        ecart = (t("pts_up", lang, v=num(abs(gap), lang, 1)) if gap > 0 else t("pts_down", lang, v=num(abs(gap), lang, 1)) if gap < 0
                 else t("pts_same", lang))
        paras.append(t("quality", lang, n=num(k["nb_transactions"], lang), taux=pct(k["taux_rejet"], lang, 1), ecart=ecart,
                       remb=num(k["nb_remboursees"], lang)))
    if k["nb_acceptees"]:
        pk = peaks(cur, start, end, lang)
        ch = max(channels(cur, lang), key=lambda c: c["nb"])
        best = pk["meilleurs_jours"][0] if pk["meilleurs_jours"] else None
        if best:
            slot = pk["creneau_de_pointe"]
            paras.append(t("rhythm", lang, date=dmy(pd.Timestamp(best["date"])), montant=da(best["encaisse"], lang), h1=slot["debut"],
                           h2=slot["fin"], canal=ch["libelle"], part=pct(ch["part_nb"], lang)))
    goal = float(m.get("monthly_goal") or 0)
    if goal > 0:
        o = month_end_forecast(df, as_of, goal, lang=lang)
        if o.get("atteint_le"):
            paras.append(t("goal_done", lang, mois=o["libelle_mois"], date=dmy(pd.Timestamp(o["atteint_le"])), enc=da(o["encaisse_a_date"], lang),
                           obj=da(goal, lang)))
        else:
            paras.append(t("goal", lang, mois=o["libelle_mois"], pct=pct(o["progression"] or 0, lang), enc=da(o["encaisse_a_date"], lang),
                           obj=da(goal, lang), proj=da(o.get("projection") or o["encaisse_a_date"], lang)))
    ev = evaluate(conn, m, as_of, lang)
    current = [a for a in ev["alertes"] if a["en_cours"]]
    paras.append(t("alerts", lang, alertes=alerts_label(len(current), lang).capitalize() if lang == "fr" else alerts_label(len(current), lang),
                   liste=_join([a["titre"] for a in current[:3]], lang)) if current else t("noalerts", lang))
    def point(r: dict) -> str:
        msg = r["message"]
        if lang == "fr":  # en français, pas de majuscule après les deux-points
            return f"{r['titre']} : {msg[:1].lower()}{msg[1:]}"
        return f"{r['titre']}: {msg}"
    points = [point(r) for r in ev.get("recommandations", [])[:3]]
    return {"contexte": "tableau", "titre": t("title_dash", lang, nom=name),
            "sous_titre": t("period", lang, a=dmy(start), b=dmy(end)), "paragraphes": paras,
            "points_titre": t("points_dash", lang), "points": points or [t("nothing", lang)]}


def overview(s: dict, lang: str) -> dict:
    """s : la réponse de /activites/synthese."""
    items, tot = s["activites"], s["total"]
    byid = {x["merchant_id"]: x for x in items}
    paras = [t("global_total", lang, n=len(items), montant=da(tot["montant_encaisse"], lang), tx=num(tot["nb_transactions"], lang))]
    if tot.get("variation") is not None:
        v = tot["variation"]
        key = "up" if v > 0.005 else "down" if v < -0.005 else "flat"
        paras[0] += " " + t(key, lang, pct=pct(abs(v), lang), prev=da(tot["precedent"], lang))
    if s.get("meilleure") and len(items) > 1:
        b = byid[s["meilleure"]]
        paras.append(t("global_best", lang, nom=b["business_name"], part=pct(b["part"], lang)))
    if s.get("plus_forte_hausse") and byid[s["plus_forte_hausse"]]["variation"] > 0:
        b = byid[s["plus_forte_hausse"]]
        paras.append(t("global_up", lang, nom=b["business_name"], pct=_signed(b["variation"], lang)))
    if s.get("plus_forte_baisse"):
        b = byid[s["plus_forte_baisse"]]
        paras.append(t("global_down", lang, nom=b["business_name"], pct=pct(abs(b["variation"]), lang)))
    if tot["alertes"]:
        label = alerts_label(tot["alertes"], lang)
        if tot["alertes_critiques"]:
            label += ("، " if lang == "ar" else ", ") + t("global_crit", lang, n=tot["alertes_critiques"])
        paras.append(t("global_alerts", lang, alertes=label))
    else:
        paras.append(t("noalerts", lang))
    points = [t("global_line", lang, nom=x["business_name"], montant=da(x["indicateurs"]["montant_encaisse"], lang),
                var=_signed(x["variation"], lang) if x["variation"] is not None else t("var_na", lang),
                alertes=alerts_label(x["alertes"], lang)) for x in items]
    return {"contexte": "global", "titre": t("title_global", lang),
            "sous_titre": t("period", lang, a=dmy(pd.Timestamp(s["periode"]["debut"])), b=dmy(pd.Timestamp(s["periode"]["fin"]))),
            "paragraphes": paras, "points_titre": t("points_global", lang), "points": points}
