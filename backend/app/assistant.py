"""Assistant du commerçant : questions en français, anglais, arabe ou darija (écrite en lettres latines).

Pas de modèle externe ni de connexion Internet : l'assistant reconnaît l'intention de la question
(mots-clés pondérés), la période citée et un éventuel pourcentage, puis répond avec les indicateurs
calculés pour ce commerçant. Chaque réponse renvoie vers la page qui détaille le chiffre.
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata

import pandas as pd

from .alerts import evaluate
from .analytics import channels, in_period, kpis, load_tx, peaks
from .forecast import month_end_forecast
from .health import merchant_health
from .i18n import da, dmy, label, month_label, num, pct, CHANNEL
from .simulation import what_if

# ----------------------------------------------------------------------------- intentions
INTENTS: dict[str, list[str]] = {
    "salutation": ["bonjour", "salut", "bonsoir", "hello", "hi ", "hey", "salam", "slm", "saha", "مرحبا", "السلام", "اهلا", "أهلا", "aide", "help", "مساعدة"],
    "encaisse": ["combien", "encaiss", "recette", "chiffre", "gagne", "vendu", "ventes", "total", "how much", "revenue", "collected",
                 "earned", "sales", "turnover", "كم", "مداخيل", "تحصيل", "حصلت", "ربحت", "مبيعات", "رقم الأعمال", "chhal", "chal",
                 "dakhla", "dkhal", "rbe7", "rbah", "bi3", "drahem", "dra3em"],
    "baisse": ["pourquoi", "baisse", "diminu", "chute", "recul", "moins", "why", "drop", "down", "decline", "fell", "decrease",
               "لماذا", "انخفاض", "انخفض", "تراجع", "نقص", "قلت", "هبط", "علاش", "3lach", "alach", "nqass", "naqs", "habet", "hbat", "tay7"],
    "rejets": ["rejet", "refus", "declin", "echou", "echec", "declined", "rejected", "failed", "refused", "رفض", "مرفوض",
               "فشل", "ma tmchach", "matmchach", "refusé"],
    "meilleur": ["meilleur", "pic", "affluence", "heure", "creneau", "quand", "jour fort", "best", "peak", "busiest", "when",
                 "hour", "أفضل", "ذروة", "وقت", "ساعة", "أي يوم", "wa9tach", "waqtach", "ach men nhar", "wach men nhar"],
    "canal": ["canal", "canaux", "tpe", "mobile", "sans contact", "e-commerce", "ecommerce", "carte", "channel", "card",
              "contactless", "online", "قناة", "قنوات", "بطاقة", "هاتف", "لاتلامسي", "carta"],
    "objectif": ["objectif", "cible", "atteindre", "atteint", "goal", "target", "reach", "هدف", "الهدف", "نصل", "hadaf", "objectif"],
    "prevision": ["prevision", "fin du mois", "fin de mois", "projection", "prevoir", "forecast", "predict", "end of month",
                  "توقع", "نهاية الشهر", "تنبؤ"],
    "panier": ["panier", "ticket moyen", "montant moyen", "moyenne", "average", "basket", "ticket", "متوسط", "معدل"],
    "sante": ["sante", "score", "note", "etat", "health", "status", "صحة", "حالة", "تقييم", "kifach rani", "kirani"],
    "conseil": ["conseil", "ameliorer", "que faire", "recommand", "astuce", "advice", "improve", "tip", "what should",
                "نصيحة", "نصائح", "تحسين", "ماذا أفعل", "wach ndir", "wesh ndir", "chnou ndir", "kifach nzid"],
    "simulation": ["simul", "si j'augmente", "si j augmente", "si mes", "augmente", "hausse de", "what if", "increase",
                   "grow by", "إذا زاد", "إذا ارتفع", "ماذا لو", "لو زاد", "زيادة", "محاكاة", "ida zad", "ila zad", "nzid"],
    "alertes": ["alerte", "probleme", "souci", "inquiet", "warning", "alert", "issue", "problem", "تنبيه", "تنبيهات", "مشكل",
                "مشكلة", "mochkil", "machakil"],
}
PERIODS = {
    "aujourdhui": ["aujourd", "today", "اليوم", "lyoum", "el youm", "lyum"],
    "hier": ["hier", "yesterday", "أمس", "البارحة", "lbare7", "lbareh", "yamess"],
    "semaine": ["semaine", "7 jours", "week", "7 days", "أسبوع", "الأسبوع", "simana", "jem3a"],
    "mois_dernier": ["mois dernier", "mois precedent", "last month", "previous month", "الشهر الماضي", "chhar li fat", "chhar lifet"],
    "mois": ["mois", "month", "شهر", "الشهر", "chhar", "ce mois"],
    "trente": ["30 jours", "30 days", "30 يوم", "trente"],
    "trimestre": ["trimestre", "90 jours", "3 mois", "quarter", "90 days", "ثلاثة أشهر", "فصل"],
}


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))  # accents latins et voyelles arabes
    t = re.sub("[إأآا]", "ا", t).replace("ى", "ي").replace("ة", "ه").replace("’", "'")
    return f" {t} "


def _norm_kw(k: str) -> str:
    return normalize(k).strip()


def detect(question: str) -> tuple[str, str | None, float | None]:
    q = normalize(question)
    scores = {}
    for intent, words in INTENTS.items():
        scores[intent] = sum(len(_norm_kw(w)) for w in words if _norm_kw(w) and _norm_kw(w) in q)
    pct_match = re.search(r"([+-]?\d+(?:[.,]\d+)?)\s*(?:%|pour ?cent|percent|بالمائة|في المائة)", q)
    if pct_match and any(w in q for w in ("si ", "if ", "اذا", " لو ", "ida", "ila", "simul", "augment", "increase", "زاد", "زياده")):
        scores["simulation"] += 20  # « et si … de 15 % » : c'est une simulation, quels que soient les autres mots
    period = None
    for key in ("mois_dernier", "aujourdhui", "hier", "trimestre", "trente", "semaine", "mois"):
        if any(_norm_kw(w) in q for w in PERIODS[key]):
            period = key
            break
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        best = "inconnu"
    # Une question chiffrée sur une période (« combien cette semaine ») prime sur la salutation qui l'accompagne
    if best == "salutation" and any(scores[k] for k in INTENTS if k != "salutation"):
        best = max((k for k in INTENTS if k != "salutation"), key=scores.get)
    value = float(pct_match.group(1).replace(",", ".")) if pct_match else None
    return best, period, value


EN_WORDS = {"what", "how", "why", "my", "is", "the", "did", "will", "when", "which", "much", "sales", "best", "day", "goal", "if", "i", "do"}
FR_WORDS = {"quel", "quelle", "combien", "pourquoi", "mon", "ma", "mes", "est", "le", "la", "les", "j'ai", "je", "et", "si", "des", "ce", "vais"}
ARABIC = re.compile("[\u0600-\u06FF]")


def guess_lang(question: str, ui_lang: str) -> str:
    """Répond dans la langue de la question : arabe (écriture arabe), anglais ou français ; darija latine : langue de l'interface."""
    if ARABIC.search(question):
        return "ar"
    words = set(re.findall(r"[a-z']+", question.lower()))
    en, fr = len(words & EN_WORDS), len(words & FR_WORDS)
    if en > fr and en >= 2:
        return "en"
    if fr > en and fr >= 2:
        return "fr"
    return ui_lang


def _period(key: str | None, as_of: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp, str]:
    day = as_of.normalize()
    end = day + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    if key == "aujourdhui":
        return day, end, "today"
    if key == "hier":
        y = day - pd.Timedelta(days=1)
        return y, day - pd.Timedelta(seconds=1), "yesterday"
    if key == "semaine":
        return day - pd.Timedelta(days=6), end, "week"
    if key == "trente":
        return day - pd.Timedelta(days=29), end, "thirty"
    if key == "trimestre":
        return day - pd.Timedelta(days=89), end, "quarter"
    if key == "mois_dernier":
        first = day.replace(day=1)
        prev_first = (first - pd.Timedelta(days=1)).replace(day=1)
        return prev_first, first - pd.Timedelta(seconds=1), "last_month"
    return day.replace(day=1), end, "month"


# ----------------------------------------------------------------------------- textes
T = {
    "fr": {
        "today": "Aujourd'hui", "yesterday": "Hier", "week": "Sur les 7 derniers jours", "thirty": "Sur les 30 derniers jours",
        "quarter": "Sur les 90 derniers jours", "month": "Depuis le début de {mois}", "last_month": "En {mois}",
        "enc": "{periode}, vous avez encaissé {montant} grâce à {n} paiements acceptés (panier moyen : {panier}).",
        "enc_none": "{periode}, aucun paiement accepté n'a été enregistré.",
        "enc_cmp": "C'est {sens} que sur la période précédente de même durée ({precedent}, {var}).",
        "more": "plus", "less": "moins", "same": "autant",
        "enc_goal": "Vous en êtes à {pct} de votre objectif de {objectif}.",
        "drop": "Sur les 7 derniers jours, l'encaissé {sens} de {var} ({actuel} contre {precedent}).",
        "drop_down": "a baissé", "drop_up": "a augmenté",
        "drop_vol": "Nombre de paiements acceptés : {var_n} ({n1} contre {n0}).",
        "drop_basket": "Panier moyen : {var_b} ({b1} contre {b0}).",
        "drop_main_vol": "La variation vient surtout du nombre de ventes, pas du montant de chaque vente.",
        "drop_main_basket": "La variation vient surtout du montant moyen des ventes.",
        "drop_rej": "Les rejets ont aussi pesé : {r1} des paiements rejetés contre {r0} la semaine précédente, soit {montant} de ventes refusées.",
        "drop_none": "Pas de baisse sur les 7 derniers jours : l'encaissé est de {actuel} contre {precedent} la semaine précédente.",
        "rej": "Taux de rejet : {r1} sur les 7 derniers jours, contre {r0} sur les 7 jours précédents ({n} paiements rejetés, {montant}).",
        "rej_channel": "Le canal le plus touché est {canal} ({taux} de rejets).",
        "rej_tip": "Vérifiez la connexion et le terminal, et rappelez aux clients les plafonds de leurs cartes.",
        "best": "Votre meilleur jour en moyenne est le {jour} ({montant} encaissés en moyenne). Le créneau le plus actif est {debut} h – {fin} h ({part} des transactions).",
        "best_low": "Jour le plus calme : le {jour} ({montant} en moyenne).",
        "chan": "Sur les 30 derniers jours, vos paiements se répartissent ainsi : {liste}.",
        "chan_tip": "Les paiements mobiles et sans contact représentent {part} : les mettre en avant accélère l'encaissement en caisse.",
        "goal": "Objectif de {mois} : {objectif}. Vous avez encaissé {actuel}, soit {pct}.",
        "goal_done": "Objectif atteint le {date}. Bravo !",
        "goal_proj": "À ce rythme, la fin du mois devrait se situer entre {bas} et {haut} (estimation centrale {proj}), soit {proba} de chances d'atteindre l'objectif.",
        "goal_need": "Il faut encaisser environ {jour} par jour d'ici la fin du mois, contre {rythme} par jour actuellement.",
        "goal_none": "Vous n'avez pas encore fixé d'objectif mensuel : vous pouvez le faire dans « Mon commerce ».",
        "proj": "Projection de fin de {mois} : {proj}, entre {bas} et {haut} dans 8 cas sur 10.",
        "basket": "Votre panier moyen est de {panier} sur les 30 derniers jours, contre {precedent} sur les 30 jours précédents ({var}).",
        "health": "Score de santé : {score}/100, {libelle}. {resume}",
        "health_factor": "{nom} : {score}/100 ({valeur}).",
        "tips": "Voici mes conseils, tirés de vos chiffres :",
        "sim": "Avec {g} de transactions, votre encaissement mensuel passerait de {actuel} à {simule} ({ecart} par mois).",
        "sim_goal_yes": "Vous dépasseriez votre objectif de {objectif}.", "sim_goal_no": "Ce serait encore en dessous de votre objectif de {objectif}.",
        "sim_ask": "Indiquez un pourcentage, par exemple : « Et si mes ventes augmentent de 15 % ? »",
        "alerts": "Vous avez {n} alerte(s) en cours :", "alerts_none": "Aucune alerte en cours : votre activité est normale.",
        "hello": "Bonjour ! Je réponds à partir de vos propres chiffres. Essayez par exemple :",
        "unknown": "Je n'ai pas compris la question. Voici ce que je sais faire :",
        "examples": ["Combien j'ai encaissé ce mois-ci ?", "Pourquoi mes ventes ont baissé ?", "Quel est mon meilleur jour ?",
                     "Vais-je atteindre mon objectif ?", "Et si mes ventes augmentent de 15 % ?", "Quel est mon score de santé ?"],
        "link_tx": "Voir les transactions", "link_enc": "Voir les encaissements", "link_dash": "Ouvrir le tableau de bord",
        "link_al": "Voir les alertes", "link_sim": "Ouvrir le simulateur", "link_ind": "Voir les indicateurs", "link_prof": "Fixer un objectif",
    },
    "en": {
        "today": "Today", "yesterday": "Yesterday", "week": "Over the last 7 days", "thirty": "Over the last 30 days",
        "quarter": "Over the last 90 days", "month": "Since the start of {mois}", "last_month": "In {mois}",
        "enc": "{periode}, you collected {montant} from {n} accepted payments (average basket: {panier}).",
        "enc_none": "{periode}, no accepted payment was recorded.",
        "enc_cmp": "That is {sens} than the previous period of the same length ({precedent}, {var}).",
        "more": "more", "less": "less", "same": "as much",
        "enc_goal": "You are at {pct} of your {objectif} goal.",
        "drop": "Over the last 7 days, collections {sens} by {var} ({actuel} vs {precedent}).",
        "drop_down": "fell", "drop_up": "rose",
        "drop_vol": "Accepted payments: {var_n} ({n1} vs {n0}).",
        "drop_basket": "Average basket: {var_b} ({b1} vs {b0}).",
        "drop_main_vol": "The change comes mainly from the number of sales, not the amount of each sale.",
        "drop_main_basket": "The change comes mainly from the average sale amount.",
        "drop_rej": "Declines also weighed: {r1} of payments declined vs {r0} the previous week, i.e. {montant} of refused sales.",
        "drop_none": "No drop over the last 7 days: {actuel} collected vs {precedent} the previous week.",
        "rej": "Decline rate: {r1} over the last 7 days vs {r0} over the previous 7 days ({n} declined payments, {montant}).",
        "rej_channel": "The most affected channel is {canal} ({taux} declined).",
        "rej_tip": "Check the connection and the terminal, and remind customers of their card limits.",
        "best": "Your best day on average is {jour} ({montant} collected on average). The busiest time slot is {debut}:00 – {fin}:00 ({part} of transactions).",
        "best_low": "Quietest day: {jour} ({montant} on average).",
        "chan": "Over the last 30 days, your payments split as follows: {liste}.",
        "chan_tip": "Mobile and contactless payments account for {part}: promoting them speeds up checkout.",
        "goal": "{mois} goal: {objectif}. You have collected {actuel}, i.e. {pct}.",
        "goal_done": "Goal reached on {date}. Well done!",
        "goal_proj": "At this pace, the month should end between {bas} and {haut} (central estimate {proj}): {proba} chance of reaching the goal.",
        "goal_need": "You need about {jour} per day until the end of the month, vs {rythme} per day currently.",
        "goal_none": "You have not set a monthly goal yet: you can do it in “My business”.",
        "proj": "End of {mois} projection: {proj}, between {bas} and {haut} in 8 cases out of 10.",
        "basket": "Your average basket is {panier} over the last 30 days, vs {precedent} over the previous 30 days ({var}).",
        "health": "Health score: {score}/100, {libelle}. {resume}",
        "health_factor": "{nom}: {score}/100 ({valeur}).",
        "tips": "Here is my advice, based on your figures:",
        "sim": "With {g} transactions, your monthly collections would go from {actuel} to {simule} ({ecart} per month).",
        "sim_goal_yes": "You would exceed your {objectif} goal.", "sim_goal_no": "It would still be below your {objectif} goal.",
        "sim_ask": "Give a percentage, for example: “What if my sales grow by 15%?”",
        "alerts": "You have {n} current alert(s):", "alerts_none": "No current alert: your activity is normal.",
        "hello": "Hello! I answer from your own figures. Try for example:",
        "unknown": "I did not understand the question. Here is what I can do:",
        "examples": ["How much did I collect this month?", "Why did my sales drop?", "What is my best day?",
                     "Will I reach my goal?", "What if my sales grow by 15%?", "What is my health score?"],
        "link_tx": "See transactions", "link_enc": "See collections", "link_dash": "Open the dashboard",
        "link_al": "See alerts", "link_sim": "Open the simulator", "link_ind": "See indicators", "link_prof": "Set a goal",
    },
    "ar": {
        "today": "اليوم", "yesterday": "أمس", "week": "خلال الأيام السبعة الأخيرة", "thirty": "خلال الثلاثين يومًا الأخيرة",
        "quarter": "خلال التسعين يومًا الأخيرة", "month": "منذ بداية {mois}", "last_month": "في {mois}",
        "enc": "{periode}، حصّلت {montant} من {n} دفعة مقبولة (متوسط السلة: {panier}).",
        "enc_none": "{periode}، لم تُسجَّل أي دفعة مقبولة.",
        "enc_cmp": "هذا {sens} من الفترة السابقة بنفس المدة ({precedent}، {var}).",
        "more": "أكثر", "less": "أقل", "same": "مساوٍ",
        "enc_goal": "وصلت إلى {pct} من هدفك البالغ {objectif}.",
        "drop": "خلال الأيام السبعة الأخيرة، {sens} التحصيل بنسبة {var} ({actuel} مقابل {precedent}).",
        "drop_down": "انخفض", "drop_up": "ارتفع",
        "drop_vol": "عدد الدفعات المقبولة: {var_n} ({n1} مقابل {n0}).",
        "drop_basket": "متوسط السلة: {var_b} ({b1} مقابل {b0}).",
        "drop_main_vol": "يعود التغير أساسًا إلى عدد المبيعات، لا إلى مبلغ كل عملية.",
        "drop_main_basket": "يعود التغير أساسًا إلى متوسط مبلغ المبيعات.",
        "drop_rej": "أثّرت حالات الرفض أيضًا: {r1} من الدفعات مرفوضة مقابل {r0} الأسبوع السابق، أي {montant} من المبيعات المرفوضة.",
        "drop_none": "لا يوجد انخفاض خلال الأيام السبعة الأخيرة: {actuel} مقابل {precedent} الأسبوع السابق.",
        "rej": "نسبة الرفض: {r1} خلال الأيام السبعة الأخيرة مقابل {r0} في الأيام السبعة السابقة ({n} دفعة مرفوضة، {montant}).",
        "rej_channel": "القناة الأكثر تأثرًا هي {canal} ({taux} مرفوضة).",
        "rej_tip": "تحقق من الاتصال ومن الجهاز، وذكّر الزبائن بسقف بطاقاتهم.",
        "best": "أفضل يوم لديك في المتوسط هو {jour} ({montant} في المتوسط). أنشط فترة هي من {debut}:00 إلى {fin}:00 ({part} من المعاملات).",
        "best_low": "أهدأ يوم: {jour} ({montant} في المتوسط).",
        "chan": "خلال الثلاثين يومًا الأخيرة، تتوزع مدفوعاتك كما يلي: {liste}.",
        "chan_tip": "تمثل المدفوعات عبر الهاتف واللاتلامسية {part}: إبرازها يسرّع الدفع عند الصندوق.",
        "goal": "هدف {mois}: {objectif}. حصّلت {actuel}، أي {pct}.",
        "goal_done": "تم بلوغ الهدف في {date}. أحسنت!",
        "goal_proj": "بهذه الوتيرة، يُتوقع أن ينتهي الشهر بين {bas} و{haut} (التقدير المركزي {proj})، أي احتمال {proba} لبلوغ الهدف.",
        "goal_need": "تحتاج إلى نحو {jour} يوميًا حتى نهاية الشهر، مقابل {rythme} يوميًا حاليًا.",
        "goal_none": "لم تحدد هدفًا شهريًا بعد: يمكنك ذلك في «متجري».",
        "proj": "توقع نهاية {mois}: {proj}، بين {bas} و{haut} في 8 حالات من 10.",
        "basket": "متوسط سلتك {panier} خلال الثلاثين يومًا الأخيرة، مقابل {precedent} في الثلاثين يومًا السابقة ({var}).",
        "health": "مؤشر الصحة: {score}/100، {libelle}. {resume}",
        "health_factor": "{nom}: {score}/100 ({valeur}).",
        "tips": "هذه نصائحي المستخلصة من أرقامك:",
        "sim": "مع {g} في المعاملات، سينتقل تحصيلك الشهري من {actuel} إلى {simule} ({ecart} شهريًا).",
        "sim_goal_yes": "ستتجاوز هدفك البالغ {objectif}.", "sim_goal_no": "سيبقى ذلك دون هدفك البالغ {objectif}.",
        "sim_ask": "أدخل نسبة مئوية، مثلًا: «ماذا لو زادت مبيعاتي بنسبة 15%؟»",
        "alerts": "لديك {n} تنبيه(ات) جارية:", "alerts_none": "لا توجد تنبيهات جارية: نشاطك عادي.",
        "hello": "مرحبًا! أجيب انطلاقًا من أرقامك. جرّب مثلًا:",
        "unknown": "لم أفهم السؤال. إليك ما يمكنني فعله:",
        "examples": ["كم حصّلت هذا الشهر؟", "لماذا انخفضت مبيعاتي؟", "ما هو أفضل يوم لدي؟",
                     "هل سأبلغ هدفي؟", "ماذا لو زادت مبيعاتي بنسبة 15%؟", "ما هو مؤشر صحة متجري؟"],
        "link_tx": "عرض المعاملات", "link_enc": "عرض التحصيلات", "link_dash": "فتح لوحة القيادة",
        "link_al": "عرض التنبيهات", "link_sim": "فتح المحاكي", "link_ind": "عرض المؤشرات", "link_prof": "تحديد هدف",
    },
}


def _signed_pct(x: float | None, lang: str) -> str:
    if x is None:
        return "—"
    return ("+" if x >= 0 else "−") + pct(abs(x), lang)


def answer(conn: sqlite3.Connection, merchant: dict, as_of: pd.Timestamp, question: str, ui_lang: str = "fr",
           force_lang: str | None = None) -> dict:
    """Réponse calculée sur les chiffres du commerçant, dans la langue imposée (voix choisie) ou celle de la question."""
    lang = force_lang if force_lang in T else guess_lang(question, ui_lang)
    t = T[lang]
    intent, period, value = detect(question)
    D = lambda x: da(x, lang)  # noqa: E731
    P = lambda x, d=0: pct(x, lang, d)  # noqa: E731
    lines: list[str] = []
    links: list[dict] = []
    goal = float(merchant["monthly_goal"] or 0)
    df = load_tx(conn, merchant["merchant_id"], as_of.normalize() - pd.Timedelta(days=190), as_of)

    if intent in ("salutation", "inconnu"):
        lines.append(t["hello"] if intent == "salutation" else t["unknown"])
        return {"intention": intent, "langue": lang, "reponse": "\n".join(lines), "liens": [], "suggestions": t["examples"]}

    if intent == "encaisse":
        start, end, key = _period(period, as_of)
        k = kpis(in_period(df, start, end))
        mois = month_label(start, lang, capital=False)
        per = t[key].format(mois=mois)
        if k["nb_acceptees"]:
            lines.append(t["enc"].format(periode=per, montant=D(k["montant_encaisse"]), n=num(k["nb_acceptees"], lang), panier=D(k["panier_moyen"])))
        else:
            lines.append(t["enc_none"].format(periode=per))
        length = end.normalize() - start.normalize() + pd.Timedelta(days=1)
        pk = kpis(in_period(df, start - length, start - pd.Timedelta(seconds=1)))
        if pk["montant_encaisse"]:
            v = k["montant_encaisse"] / pk["montant_encaisse"] - 1
            sens = t["more"] if v > 0.005 else t["less"] if v < -0.005 else t["same"]
            lines.append(t["enc_cmp"].format(sens=sens, precedent=D(pk["montant_encaisse"]), var=_signed_pct(v, lang)))
        if key == "month" and goal:
            lines.append(t["enc_goal"].format(pct=P(k["montant_encaisse"] / goal), objectif=D(goal)))
        links = [{"page": "/encaissements", "libelle": t["link_enc"]}, {"page": "/transactions", "libelle": t["link_tx"]}]

    elif intent == "baisse":
        day = as_of.normalize()
        cur = in_period(df, day - pd.Timedelta(days=6), as_of)
        prev = in_period(df, day - pd.Timedelta(days=13), day - pd.Timedelta(days=7) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1))
        k1, k0 = kpis(cur), kpis(prev)
        if k0["montant_encaisse"] and k1["montant_encaisse"] < k0["montant_encaisse"] * 0.97:
            v = k1["montant_encaisse"] / k0["montant_encaisse"] - 1
            lines.append(t["drop"].format(sens=t["drop_down"], var=P(abs(v)), actuel=D(k1["montant_encaisse"]), precedent=D(k0["montant_encaisse"])))
            vn = k1["nb_acceptees"] / k0["nb_acceptees"] - 1 if k0["nb_acceptees"] else None
            vb = k1["panier_moyen"] / k0["panier_moyen"] - 1 if k0["panier_moyen"] else None
            lines.append(t["drop_vol"].format(var_n=_signed_pct(vn, lang), n1=num(k1["nb_acceptees"], lang), n0=num(k0["nb_acceptees"], lang)))
            lines.append(t["drop_basket"].format(var_b=_signed_pct(vb, lang), b1=D(k1["panier_moyen"]), b0=D(k0["panier_moyen"])))
            if vn is not None and vb is not None:
                lines.append(t["drop_main_vol"] if abs(vn) >= abs(vb) else t["drop_main_basket"])
            if k1["taux_rejet"] - k0["taux_rejet"] >= 0.03:
                lines.append(t["drop_rej"].format(r1=P(k1["taux_rejet"]), r0=P(k0["taux_rejet"]), montant=D(k1["montant_rejete"])))
        else:
            lines.append(t["drop_none"].format(actuel=D(k1["montant_encaisse"]), precedent=D(k0["montant_encaisse"])))
        al = evaluate(conn, merchant, as_of, lang)
        for a in al["alertes"]:
            if a["en_cours"] and a["type"] == "anomalie":
                lines.append(f"{a['titre']} : {a['message']}" if lang != "ar" else f"{a['titre']}: {a['message']}")
                break
        links = [{"page": "/encaissements", "libelle": t["link_enc"]}, {"page": "/alertes", "libelle": t["link_al"]}]

    elif intent == "rejets":
        day = as_of.normalize()
        cur = in_period(df, day - pd.Timedelta(days=6), as_of)
        prev = in_period(df, day - pd.Timedelta(days=13), day - pd.Timedelta(days=6) - pd.Timedelta(seconds=1))
        k1, k0 = kpis(cur), kpis(prev)
        lines.append(t["rej"].format(r1=P(k1["taux_rejet"], 1), r0=P(k0["taux_rejet"], 1), n=num(k1["nb_rejetees"], lang), montant=D(k1["montant_rejete"])))
        if len(cur):
            by = cur.groupby("payment_channel").transaction_status.apply(lambda s: (s == "Declined").mean())
            by = by[cur.payment_channel.value_counts().reindex(by.index) >= 3]
            if len(by):
                c = by.idxmax()
                lines.append(t["rej_channel"].format(canal=label(CHANNEL, lang, c), taux=P(by.max())))
        lines.append(t["rej_tip"])
        links = [{"page": "/transactions?statut=Declined", "libelle": t["link_tx"]}, {"page": "/alertes", "libelle": t["link_al"]}]

    elif intent == "meilleur":
        day = as_of.normalize()
        start = day - pd.Timedelta(days=29)
        pk = peaks(df[df.transaction_date > as_of - pd.Timedelta(days=30)], start, day, lang)
        days_avg = sorted(pk["moyenne_par_jour_semaine"], key=lambda x: x["encaisse_moyen"])
        best = next((d for d in days_avg if d["jour"] == pk["meilleur_jour_semaine"]), days_avg[-1])
        low = days_avg[0]
        c = pk["creneau_de_pointe"]
        lines.append(t["best"].format(jour=best["jour"].lower() if lang == "fr" else best["jour"], montant=D(best["encaisse_moyen"]),
                                      debut=c["debut"], fin=c["fin"], part=P(c["part_transactions"])))
        lines.append(t["best_low"].format(jour=low["jour"].lower() if lang == "fr" else low["jour"], montant=D(low["encaisse_moyen"])))
        links = [{"page": "/", "libelle": t["link_dash"]}]

    elif intent == "canal":
        day = as_of.normalize()
        ch = channels(in_period(df, day - pd.Timedelta(days=29), as_of), lang)
        ch = sorted(ch, key=lambda c: -c["nb"])
        lines.append(t["chan"].format(liste=", ".join(f"{c['libelle']} {P(c['part_nb'])}" for c in ch if c["nb"])))
        modern = sum(c["part_nb"] for c in ch if c["canal"] in ("Mobile App", "Contactless / NFC"))
        lines.append(t["chan_tip"].format(part=P(modern)))
        links = [{"page": "/indicateurs#ch-canaux", "libelle": t["link_ind"]}]

    elif intent in ("objectif", "prevision"):
        mois = month_label(as_of, lang, capital=False)
        if not goal:
            lines.append(t["goal_none"])
            links = [{"page": "/profil", "libelle": t["link_prof"]}]
        else:
            fc = month_end_forecast(df, as_of, goal, lang=lang)
            mtd = float(df[(df.transaction_status == "Accepted") & (df.transaction_date >= as_of.normalize().replace(day=1))].amount.sum())
            if intent == "objectif":
                lines.append(t["goal"].format(mois=mois, objectif=D(goal), actuel=D(mtd), pct=P(mtd / goal)))
            if fc.get("atteint_le"):
                lines.append(t["goal_done"].format(date=dmy(pd.Timestamp(fc["atteint_le"]))))
            else:
                if intent == "prevision":
                    lines.append(t["proj"].format(mois=mois, proj=D(fc["projection"]), bas=D(fc["p10"]), haut=D(fc["p90"])))
                lines.append(t["goal_proj"].format(bas=D(fc["p10"]), haut=D(fc["p90"]), proj=D(fc["projection"]), proba=P(fc["probabilite_objectif"])))
                if fc["jours_restants"]:
                    lines.append(t["goal_need"].format(jour=D(fc["necessaire_par_jour"]), rythme=D(mtd / max(1, fc["jours_ecoules"]))))
            links = [{"page": "/simulateur", "libelle": t["link_sim"]}, {"page": "/", "libelle": t["link_dash"]}]

    elif intent == "panier":
        day = as_of.normalize()
        k1 = kpis(in_period(df, day - pd.Timedelta(days=29), as_of))
        k0 = kpis(in_period(df, day - pd.Timedelta(days=59), day - pd.Timedelta(days=29) - pd.Timedelta(seconds=1)))
        v = k1["panier_moyen"] / k0["panier_moyen"] - 1 if k0["panier_moyen"] else None
        lines.append(t["basket"].format(panier=D(k1["panier_moyen"]), precedent=D(k0["panier_moyen"]), var=_signed_pct(v, lang)))
        links = [{"page": "/indicateurs", "libelle": t["link_ind"]}]

    elif intent == "sante":
        h = merchant_health(conn, merchant, as_of, lang)
        if h["score"] is None:
            lines.append(h["resume"])
        else:
            lines.append(t["health"].format(score=h["score"], libelle=h["libelle"].lower() if lang != "ar" else h["libelle"], resume=h["resume"]))
            for f in h["facteurs"]:
                lines.append("• " + t["health_factor"].format(nom=f["nom"], score=f["score"], valeur=f["valeur"]))
        links = [{"page": "/", "libelle": t["link_dash"]}]

    elif intent == "conseil":
        al = evaluate(conn, merchant, as_of, lang)
        lines.append(t["tips"])
        for r in al["recommandations"][:3]:
            lines.append(f"• {r['titre']} : {r['message']}" if lang != "ar" else f"• {r['titre']}: {r['message']}")
        links = [{"page": "/alertes", "libelle": t["link_al"]}]

    elif intent == "simulation":
        if value is None:
            lines.append(t["sim_ask"])
        else:
            r = what_if(df, merchant, as_of, value, lang=lang)
            lines.append(t["sim"].format(g=_signed_pct(value / 100, lang), actuel=D(r["actuel"]["montant_encaisse"]),
                                         simule=D(r["simule"]["montant_encaisse"]),
                                         ecart=("+" if r["ecart"]["montant_encaisse"] >= 0 else "−") + D(abs(r["ecart"]["montant_encaisse"]))))
            if goal:
                lines.append((t["sim_goal_yes"] if r["simule"]["montant_encaisse"] >= goal else t["sim_goal_no"]).format(objectif=D(goal)))
        links = [{"page": "/simulateur", "libelle": t["link_sim"]}]

    elif intent == "alertes":
        al = evaluate(conn, merchant, as_of, lang)
        cur = [a for a in al["alertes"] if a["en_cours"] and a["niveau"] != "succes"]
        if cur:
            lines.append(t["alerts"].format(n=len(cur)))
            lines += [f"• {a['titre']}" for a in cur[:5]]
        else:
            lines.append(t["alerts_none"])
        links = [{"page": "/alertes", "libelle": t["link_al"]}]

    return {"intention": intent, "periode": period, "langue": lang, "reponse": "\n".join(lines), "liens": links,
            "suggestions": [e for e in t["examples"]][:4]}
