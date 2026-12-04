"""Traductions des textes produits par l'API (français, anglais, arabe).

La langue est lue dans l'en-tête « X-Lang » (envoyé par l'interface), puis dans le paramètre
« lang », puis dans « Accept-Language ». Par défaut : français.
"""
from __future__ import annotations

from fastapi import Request

LANGS = ("fr", "en", "ar")
DEFAULT = "fr"


def lang_dep(request: Request) -> str:
    raw = request.headers.get("x-lang") or request.query_params.get("lang") or request.headers.get("accept-language", "")
    code = raw[:2].lower()
    return code if code in LANGS else DEFAULT


# ----------------------------------------------------------------------------- libellés
STATUS = {
    "fr": {"Accepted": "Acceptée", "Declined": "Rejetée", "Cancelled": "Annulée", "Refunded": "Remboursée"},
    "en": {"Accepted": "Accepted", "Declined": "Declined", "Cancelled": "Cancelled", "Refunded": "Refunded"},
    "ar": {"Accepted": "مقبولة", "Declined": "مرفوضة", "Cancelled": "ملغاة", "Refunded": "مستردة"},
}
CHANNEL = {
    "fr": {"TPE / POS Terminal": "TPE", "E-commerce (CIB / Edahabia)": "E-commerce", "Mobile App": "Paiement mobile",
           "Contactless / NFC": "Sans contact", "Bank Transfer / Virement": "Virement"},
    "en": {"TPE / POS Terminal": "POS terminal", "E-commerce (CIB / Edahabia)": "E-commerce", "Mobile App": "Mobile payment",
           "Contactless / NFC": "Contactless", "Bank Transfer / Virement": "Bank transfer"},
    "ar": {"TPE / POS Terminal": "جهاز الدفع (TPE)", "E-commerce (CIB / Edahabia)": "الدفع عبر الإنترنت",
           "Mobile App": "الدفع عبر الهاتف", "Contactless / NFC": "الدفع اللاتلامسي", "Bank Transfer / Virement": "تحويل بنكي"},
}
CATEGORY = {
    "fr": {"Food & Dining": "Restauration", "Retail & Apparel": "Commerce & habillement",
           "Groceries & Supermarkets": "Alimentation & supérettes", "Healthcare & Pharmacy": "Santé & pharmacie",
           "Travel & Hospitality": "Voyage & hébergement", "Digital Services & Telecom": "Services numériques & télécom",
           "Electronics & Tech": "Électronique & high-tech"},
    "en": {"Food & Dining": "Food & dining", "Retail & Apparel": "Retail & apparel",
           "Groceries & Supermarkets": "Groceries & supermarkets", "Healthcare & Pharmacy": "Health & pharmacy",
           "Travel & Hospitality": "Travel & hospitality", "Digital Services & Telecom": "Digital services & telecom",
           "Electronics & Tech": "Electronics & tech"},
    "ar": {"Food & Dining": "الإطعام", "Retail & Apparel": "التجارة والملابس",
           "Groceries & Supermarkets": "المواد الغذائية والمتاجر", "Healthcare & Pharmacy": "الصحة والصيدلة",
           "Travel & Hospitality": "السفر والإيواء", "Digital Services & Telecom": "الخدمات الرقمية والاتصالات",
           "Electronics & Tech": "الإلكترونيات والتكنولوجيا"},
}
# lundi = 0 ... dimanche = 6 (convention pandas)
WEEKDAY = {
    "fr": ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "ar": ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"],
}
MONTHS = {
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    # noms de mois en usage en Algérie
    "ar": ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
}
MONTHS_SHORT = {
    "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "ar": MONTHS["ar"],
}
CURRENCY = {"fr": "DA", "en": "DZD", "ar": "دج"}


def label(table: dict, lang: str, key: str) -> str:
    return table.get(lang, table[DEFAULT]).get(key, key)


# ----------------------------------------------------------------------------- nombres
def num(x: float, lang: str = DEFAULT, digits: int = 0) -> str:
    s = f"{abs(x):,.{digits}f}"  # 1,234,567.89
    if lang == "fr":
        s = s.replace(",", " ").replace(".", ",")
    elif lang == "ar":
        s = s.replace(",", "\u0001").replace(".", ",").replace("\u0001", ".")
    return ("−" if x < 0 else "") + s


def da(x: float, lang: str = DEFAULT) -> str:
    return f"{num(round(x), lang)} {CURRENCY.get(lang, 'DA')}"


def pct(x: float, lang: str = DEFAULT, digits: int = 0) -> str:
    value = num(x * 100, lang, digits)
    return f"{value}%" if lang == "en" else f"{value} %"


def ratio(x: float, lang: str = DEFAULT) -> str:
    return num(x, lang, 1)


def days(n: int, lang: str = DEFAULT) -> str:
    if lang == "en":
        return f"{n} day" if n == 1 else f"{n} days"
    if lang == "ar":
        if n == 1:
            return "يوم واحد"
        if n == 2:
            return "يومين"
        return f"{n} أيام" if 3 <= n <= 10 else f"{n} يومًا"
    return f"{n} jour" if n == 1 else f"{n} jours"


def dmy(ts) -> str:
    return f"{ts:%d/%m/%Y}"


def dm(ts) -> str:
    return f"{ts:%d/%m}"


def month_label(ts, lang: str = DEFAULT, capital: bool = False) -> str:
    m = MONTHS.get(lang, MONTHS[DEFAULT])[ts.month - 1]
    if capital and lang == "fr":
        m = m.capitalize()
    return f"{m} {ts.year}"


# ----------------------------------------------------------------------------- messages
T = {
    # alertes
    "drop_title": {"fr": "Baisse significative de l'activité", "en": "Significant drop in activity", "ar": "انخفاض ملحوظ في النشاط"},
    "drop_msg": {"fr": "Votre activité a diminué de {pct} par rapport à la semaine précédente ({cur} contre {prev}).",
                 "en": "Your activity fell by {pct} compared with the previous week ({cur} vs {prev}).",
                 "ar": "انخفض نشاطك بنسبة {pct} مقارنة بالأسبوع السابق ({cur} مقابل {prev})."},
    "drop_detail": {"fr": "La baisse vient surtout du canal {canal} ({pct}).", "en": "The drop comes mainly from {canal} ({pct}).",
                    "ar": "يعود الانخفاض أساسًا إلى قناة {canal} ({pct})."},
    "rise_title": {"fr": "Activité en hausse", "en": "Activity up", "ar": "ارتفاع في النشاط"},
    "rise_msg": {"fr": "Votre activité a progressé de {pct} par rapport à la semaine précédente ({cur} contre {prev}).",
                 "en": "Your activity grew by {pct} compared with the previous week ({cur} vs {prev}).",
                 "ar": "ارتفع نشاطك بنسبة {pct} مقارنة بالأسبوع السابق ({cur} مقابل {prev})."},
    "idle_title": {"fr": "Aucune transaction récente", "en": "No recent transactions", "ar": "لا توجد معاملات حديثة"},
    "idle_msg": {"fr": "Vous n'avez enregistré aucune transaction depuis {duree} (dernière le {date} à {heure}).",
                 "en": "You have not recorded any transaction for {duree} (last one on {date} at {heure}).",
                 "ar": "لم تسجل أي معاملة منذ {duree} (آخر معاملة يوم {date} على الساعة {heure})."},
    "gap_title": {"fr": "Période sans transaction", "en": "Period without transactions", "ar": "فترة بدون معاملات"},
    "gap_msg": {"fr": "Aucune transaction du {debut} au {fin} ({duree}).", "en": "No transactions from {debut} to {fin} ({duree}).",
                "ar": "لا توجد أي معاملة من {debut} إلى {fin} ({duree})."},
    "empty_title": {"fr": "Aucune transaction enregistrée", "en": "No transactions yet", "ar": "لا توجد معاملات بعد"},
    "empty_msg": {"fr": "Votre espace ne contient encore aucune transaction.", "en": "Your space does not contain any transaction yet.",
                  "ar": "لا يحتوي فضاؤك على أي معاملة بعد."},
    "rej_title": {"fr": "Hausse inhabituelle des rejets", "en": "Unusual rise in declined payments", "ar": "ارتفاع غير عادي في المعاملات المرفوضة"},
    "rej_msg": {"fr": "Le taux de transactions rejetées a augmenté cette semaine : {cur} contre {base} habituellement.",
                "en": "The share of declined transactions rose this week: {cur} vs {base} usually.",
                "ar": "ارتفعت نسبة المعاملات المرفوضة هذا الأسبوع: {cur} مقابل {base} عادةً."},
    "rej_detail": {"fr": "Le canal {canal} concentre le plus de rejets : {taux} de ses paiements refusés ({dec} sur {n}). Montant rejeté sur 7 jours : {montant}.",
                   "en": "{canal} has the most declines: {taux} of its payments declined ({dec} of {n}). Amount declined over 7 days: {montant}.",
                   "ar": "تتركز أغلب حالات الرفض في قناة {canal}: رُفض {taux} من مدفوعاتها ({dec} من أصل {n}). المبلغ المرفوض خلال 7 أيام: {montant}."},
    "goal_title_now": {"fr": "Objectif mensuel atteint", "en": "Monthly target reached", "ar": "تم بلوغ الهدف الشهري"},
    "goal_title_past": {"fr": "Objectif de {mois} atteint", "en": "{mois} target reached", "ar": "تم بلوغ هدف شهر {mois}"},
    "goal_msg_now": {"fr": "Objectif de {objectif} atteint le {date} ({encaisse} encaissés à ce jour).",
                     "en": "Target of {objectif} reached on {date} ({encaisse} collected so far).",
                     "ar": "تم بلوغ الهدف المقدر بـ {objectif} يوم {date} ({encaisse} محصلة إلى غاية اليوم)."},
    "goal_msg_past": {"fr": "Objectif de {objectif} atteint le {date} ({encaisse} encaissés sur le mois).",
                      "en": "Target of {objectif} reached on {date} ({encaisse} collected over the month).",
                      "ar": "تم بلوغ الهدف المقدر بـ {objectif} يوم {date} ({encaisse} محصلة خلال الشهر)."},
    "risk_title": {"fr": "Objectif mensuel en danger", "en": "Monthly target at risk", "ar": "الهدف الشهري في خطر"},
    "risk_msg": {"fr": "Au rythme actuel, vous finiriez {mois} vers {projection} ({part} de l'objectif). Probabilité de l'atteindre : {proba}.",
                 "en": "At the current pace, you would end {mois} at about {projection} ({part} of the target). Probability of reaching it: {proba}.",
                 "ar": "بالوتيرة الحالية، ستنهي شهر {mois} بحوالي {projection} ({part} من الهدف). احتمال بلوغه: {proba}."},
    "risk_detail": {"fr": "Il faudrait encaisser {necessaire} par jour d'ici la fin du mois, contre {rythme} par jour ces 14 derniers jours.",
                    "en": "You would need to collect {necessaire} per day until the end of the month, vs {rythme} per day over the last 14 days.",
                    "ar": "يجب تحصيل {necessaire} يوميًا حتى نهاية الشهر، مقابل {rythme} يوميًا خلال الأيام الـ14 الأخيرة."},
    "anom_high_title": {"fr": "Journée exceptionnelle", "en": "Exceptional day", "ar": "يوم استثنائي"},
    "anom_low_title": {"fr": "Journée anormalement faible", "en": "Unusually weak day", "ar": "يوم ضعيف بشكل غير عادي"},
    "anom_msg": {"fr": "Le {jour} {date}, vous avez encaissé {montant}, soit {ratio} fois un {jour} habituel ({reference}).",
                 "en": "On {jour} {date}, you collected {montant}, i.e. {ratio} times a usual {jour} ({reference}).",
                 "ar": "يوم {jour} {date}، حصّلت {montant}، أي {ratio} مرة مقارنة بيوم {jour} عادي ({reference})."},
    # recommandations
    "reco_rej_title": {"fr": "Réduire les paiements rejetés", "en": "Reduce declined payments", "ar": "تقليل المدفوعات المرفوضة"},
    "reco_rej_ecom": {"fr": "Les rejets se concentrent sur le paiement en ligne. Vérifiez la configuration de votre passerelle et rappelez à vos clients que le paiement en ligne doit être activé sur leur carte CIB ou Edahabia.",
                      "en": "Declines are concentrated on online payment. Check your gateway settings and remind customers that online payment must be enabled on their CIB or Edahabia card.",
                      "ar": "تتركز حالات الرفض في الدفع عبر الإنترنت. تحقق من إعدادات بوابة الدفع وذكّر زبائنك بضرورة تفعيل الدفع عبر الإنترنت في بطاقة CIB أو الذهبية."},
    "reco_rej_tpe": {"fr": "Contrôlez votre terminal (connexion, mise à jour) et contactez votre banque si les rejets persistent.",
                     "en": "Check your terminal (connection, updates) and contact your bank if declines persist.",
                     "ar": "تحقق من جهاز الدفع (الاتصال، التحديث) واتصل بالبنك إذا استمرت حالات الرفض."},
    "reco_rej_other": {"fr": "Identifiez le canal concerné et contactez votre banque ou votre prestataire de paiement.",
                       "en": "Identify the channel concerned and contact your bank or payment provider.",
                       "ar": "حدد القناة المعنية واتصل بالبنك أو بمقدم خدمة الدفع."},
    "reco_rej_suffix": {"fr": " Proposez un autre moyen de paiement aux clients dont la transaction est refusée.",
                        "en": " Offer another payment method to customers whose transaction is declined.",
                        "ar": " اقترح وسيلة دفع أخرى على الزبائن الذين تُرفض معاملاتهم."},
    "reco_rej_why": {"fr": "Taux de rejet de {cur} sur 7 jours contre {base} habituellement.",
                     "en": "Decline rate of {cur} over 7 days vs {base} usually.",
                     "ar": "نسبة رفض بلغت {cur} خلال 7 أيام مقابل {base} عادةً."},
    "reco_slots_title": {"fr": "Miser sur vos meilleurs créneaux", "en": "Focus on your best time slots", "ar": "ركّز على أفضل أوقاتك"},
    "reco_slots_msg": {"fr": "Le {jour} est votre meilleur jour et {debut}h–{fin}h votre créneau le plus actif ({part} des transactions) : programmez vos promotions et votre personnel sur ces moments.",
                       "en": "{jour} is your best day and {debut}:00–{fin}:00 your busiest slot ({part} of transactions): schedule promotions and staff at those times.",
                       "ar": "يوم {jour} هو أفضل أيامك والفترة من {debut}:00 إلى {fin}:00 هي الأكثر نشاطًا ({part} من المعاملات): برمج عروضك وعمالك في هذه الأوقات."},
    "reco_slots_why": {"fr": "Activité en baisse de {pct} sur 7 jours.", "en": "Activity down {pct} over 7 days.",
                       "ar": "تراجع النشاط بنسبة {pct} خلال 7 أيام."},
    "reco_pace_title": {"fr": "Se fixer un rythme quotidien", "en": "Set a daily pace", "ar": "حدد وتيرة يومية"},
    "reco_pace_msg": {"fr": "Pour atteindre {objectif}, visez {par_jour} par jour jusqu'à la fin du mois, soit environ {ventes} ventes au panier moyen de {panier}.",
                      "en": "To reach {objectif}, aim for {par_jour} per day until the end of the month, about {ventes} sales at your average basket of {panier}.",
                      "ar": "لبلوغ {objectif}، استهدف {par_jour} يوميًا حتى نهاية الشهر، أي حوالي {ventes} عملية بيع بمتوسط سلة {panier}."},
    "reco_pace_why": {"fr": "Projection de fin de mois : {projection}.", "en": "Month-end projection: {projection}.",
                      "ar": "توقع نهاية الشهر: {projection}."},
    "reco_idle_title": {"fr": "Vérifier vos moyens de paiement", "en": "Check your payment equipment", "ar": "تحقق من وسائل الدفع لديك"},
    "reco_idle_msg": {"fr": "Assurez-vous que votre TPE et votre service de paiement en ligne fonctionnent, ou indiquez une fermeture temporaire.",
                      "en": "Make sure your POS terminal and online payment service are working, or record a temporary closure.",
                      "ar": "تأكد من أن جهاز الدفع وخدمة الدفع عبر الإنترنت يعملان، أو أشر إلى إغلاق مؤقت."},
    "reco_idle_why": {"fr": "Aucune transaction depuis {duree}.", "en": "No transactions for {duree}.", "ar": "لا توجد معاملات منذ {duree}."},
    "reco_mobile_title": {"fr": "Développer le paiement mobile et sans contact", "en": "Grow mobile and contactless payments",
                          "ar": "طوّر الدفع عبر الهاتف والدفع اللاتلامسي"},
    "reco_mobile_msg": {"fr": "Ils ne représentent que {part} de vos transactions : affichez votre QR code de paiement en caisse et activez le sans-contact sur votre TPE.",
                        "en": "They account for only {part} of your transactions: display your payment QR code at the till and enable contactless on your terminal.",
                        "ar": "لا يمثلان سوى {part} من معاملاتك: اعرض رمز QR للدفع عند الصندوق وفعّل الدفع اللاتلامسي في جهازك."},
    "reco_mobile_why": {"fr": "Part du mobile et du sans contact sur 30 jours.", "en": "Share of mobile and contactless over 30 days.",
                        "ar": "حصة الدفع عبر الهاتف واللاتلامسي خلال 30 يومًا."},
    "reco_refund_title": {"fr": "Surveiller les remboursements", "en": "Watch refunds", "ar": "راقب عمليات الاسترداد"},
    "reco_refund_msg": {"fr": "{part} des ventes ont été remboursées ({montant}) : identifiez les produits ou services concernés.",
                        "en": "{part} of sales were refunded ({montant}): identify the products or services concerned.",
                        "ar": "تم استرداد {part} من المبيعات ({montant}): حدد المنتجات أو الخدمات المعنية."},
    "reco_refund_why": {"fr": "Taux de remboursement sur 30 jours.", "en": "Refund rate over 30 days.", "ar": "نسبة الاسترداد خلال 30 يومًا."},
    "reco_basket_title": {"fr": "Relever le panier moyen", "en": "Raise the average basket", "ar": "ارفع متوسط السلة"},
    "reco_basket_msg": {"fr": "Votre panier moyen a baissé de {pct} ({cur} contre {prev}) : proposez des formules ou des offres groupées.",
                        "en": "Your average basket fell by {pct} ({cur} vs {prev}): offer bundles or set menus.",
                        "ar": "انخفض متوسط سلتك بنسبة {pct} ({cur} مقابل {prev}): اقترح عروضًا مجمعة."},
    "reco_basket_why": {"fr": "Panier moyen des 30 derniers jours comparé aux 30 jours précédents.",
                        "en": "Average basket over the last 30 days vs the previous 30 days.",
                        "ar": "متوسط السلة خلال آخر 30 يومًا مقارنة بالـ30 يومًا السابقة."},
    "reco_keep_title": {"fr": "Continuer sur cette lancée", "en": "Keep it up", "ar": "واصل على هذا النحو"},
    "reco_keep_msg": {"fr": "Aucun signal négatif. Votre meilleur jour reste le {jour}.", "en": "No warning signs. Your best day is still {jour}.",
                      "ar": "لا توجد مؤشرات سلبية. يبقى يوم {jour} أفضل أيامك."},
    "reco_keep_why": {"fr": "Aucune alerte en cours.", "en": "No active alerts.", "ar": "لا توجد تنبيهات حالية."},
    # synthèse des encaissements
    "syn_enc": {"fr": "{montant} encaissés sur {n} transactions acceptées (panier moyen : {panier}).",
                "en": "{montant} collected from {n} accepted transactions (average basket: {panier}).",
                "ar": "تم تحصيل {montant} من {n} معاملة مقبولة (متوسط السلة: {panier})."},
    "syn_rej": {"fr": "{n} transactions rejetées pour {montant}, soit un taux de rejet de {taux}.",
                "en": "{n} declined transactions for {montant}, a decline rate of {taux}.",
                "ar": "{n} معاملة مرفوضة بقيمة {montant}، أي بنسبة رفض {taux}."},
    "syn_ref": {"fr": "{n} remboursements pour {montant} ({taux} des ventes autorisées).",
                "en": "{n} refunds for {montant} ({taux} of authorised sales).",
                "ar": "{n} عملية استرداد بقيمة {montant} ({taux} من المبيعات المرخصة)."},
    "syn_can": {"fr": "{n} transactions annulées avant règlement ({montant}).", "en": "{n} transactions cancelled before settlement ({montant}).",
                "ar": "{n} معاملة ملغاة قبل التسوية ({montant})."},
    # projection et simulateur
    "fc_method": {"fr": "Rythme des 14 derniers jours x profil hebdomadaire des 8 dernières semaines ; fourchette issue de 2 000 simulations Monte Carlo.",
                  "en": "Pace of the last 14 days x weekly profile of the last 8 weeks; range from 2,000 Monte Carlo simulations.",
                  "ar": "وتيرة آخر 14 يومًا × النمط الأسبوعي لآخر 8 أسابيع؛ المجال مستخرج من 2000 محاكاة مونت كارلو."},
    "base_30": {"fr": "30 derniers jours (du {debut} au {fin})", "en": "Last 30 days ({debut} to {fin})", "ar": "آخر 30 يومًا (من {debut} إلى {fin})"},
    "base_3m": {"fr": "Moyenne mensuelle de {m1} à {m2}", "en": "Monthly average from {m1} to {m2}", "ar": "المتوسط الشهري من {m1} إلى {m2}"},
    "gap_no_data": {"fr": "Pas d'encaissement sur la période de référence.", "en": "No collections in the reference period.",
                    "ar": "لا توجد تحصيلات خلال الفترة المرجعية."},
    "week": {"fr": "Sem. {d}", "en": "Wk {d}", "ar": "أسبوع {d}"},
    # aide sur les statuts
    "help_Accepted": {"fr": "Paiement autorisé et réglé : le montant est encaissé.", "en": "Payment authorised and settled: the amount is collected.",
                      "ar": "دفع مرخص ومُسوّى: تم تحصيل المبلغ."},
    "help_Declined": {"fr": "Paiement refusé par la banque ou la passerelle (solde, carte, authentification…) : rien n'est encaissé.",
                      "en": "Payment declined by the bank or gateway (balance, card, authentication…): nothing is collected.",
                      "ar": "دفع رفضه البنك أو بوابة الدفع (الرصيد، البطاقة، المصادقة…): لم يُحصّل أي مبلغ."},
    "help_Cancelled": {"fr": "Transaction annulée avant règlement : rien n'est encaissé.", "en": "Transaction cancelled before settlement: nothing is collected.",
                       "ar": "معاملة ملغاة قبل التسوية: لم يُحصّل أي مبلغ."},
    "help_Refunded": {"fr": "Paiement accepté puis remboursé au client : le montant a été restitué.",
                      "en": "Payment accepted then refunded to the customer: the amount was returned.",
                      "ar": "دفع مقبول ثم مسترد للزبون: تمت إعادة المبلغ."},
    # benchmark
    "bench_encaisse_mensuel": {"fr": "Encaissé moyen par mois", "en": "Average collected per month", "ar": "متوسط التحصيل الشهري"},
    "bench_panier_moyen": {"fr": "Panier moyen", "en": "Average basket", "ar": "متوسط السلة"},
    "bench_taux_rejet": {"fr": "Taux de rejet", "en": "Decline rate", "ar": "نسبة الرفض"},
    "bench_part_mobile_sans_contact": {"fr": "Part du mobile et du sans contact", "en": "Mobile and contactless share",
                                       "ar": "حصة الدفع عبر الهاتف واللاتلامسي"},
    "bench_few": {"fr": "Pas assez de commerces comparables dans votre catégorie pour un benchmark fiable.",
                  "en": "Not enough comparable businesses in your category for a reliable benchmark.",
                  "ar": "لا يوجد عدد كافٍ من المحلات المماثلة في فئتك لمقارنة موثوقة."},
    # erreurs
    "err_login": {"fr": "E-mail ou mot de passe incorrect", "en": "Incorrect e-mail or password", "ar": "البريد الإلكتروني أو كلمة المرور غير صحيحة"},
    "err_session": {"fr": "Session invalide ou expirée", "en": "Invalid or expired session", "ar": "جلسة غير صالحة أو منتهية"},
    "err_exists": {"fr": "Un compte existe déjà avec cet e-mail", "en": "An account already exists with this e-mail",
                   "ar": "يوجد حساب مسجل بهذا البريد الإلكتروني"},
    "err_pw_mismatch": {"fr": "Les deux mots de passe ne correspondent pas", "en": "The two passwords do not match", "ar": "كلمتا المرور غير متطابقتين"},
    "err_pw_weak": {"fr": "Le mot de passe doit contenir au moins 8 caractères, dont un chiffre",
                    "en": "The password must have at least 8 characters, including a digit",
                    "ar": "يجب أن تحتوي كلمة المرور على 8 أحرف على الأقل منها رقم"},
    "err_consent": {"fr": "Vous devez accepter la notice de protection des données (loi n° 18-07)",
                    "en": "You must accept the data protection notice (Law No. 18-07)",
                    "ar": "يجب الموافقة على إشعار حماية المعطيات (القانون رقم 18-07)"},
    "err_name": {"fr": "Indiquez votre nom complet (3 caractères minimum)", "en": "Enter your full name (at least 3 characters)",
                 "ar": "أدخل اسمك الكامل (3 أحرف على الأقل)"},
    "err_business": {"fr": "Indiquez le nom de votre établissement", "en": "Enter your business name", "ar": "أدخل اسم محلك"},
    "err_email": {"fr": "Adresse e-mail invalide", "en": "Invalid e-mail address", "ar": "بريد إلكتروني غير صالح"},
    "err_phone": {"fr": "Numéro de téléphone invalide (ex. 0550 12 34 56 ou +213 550 12 34 56)",
                  "en": "Invalid phone number (e.g. 0550 12 34 56 or +213 550 12 34 56)",
                  "ar": "رقم هاتف غير صالح (مثال: 0550123456 أو 213550123456+)"},
    "err_category": {"fr": "Catégorie inconnue", "en": "Unknown category", "ar": "فئة غير معروفة"},
    "err_activity_max": {"fr": "Vous gérez déjà {n} activités supplémentaires, le maximum pour un compte.",
                         "en": "You already manage {n} additional businesses, the maximum for one account.",
                         "ar": "أنت تسيّر بالفعل {n} أنشطة إضافية، وهو الحد الأقصى للحساب الواحد."},
    "err_activity_price": {"fr": "Cochez la case qui confirme le prix mensuel de l'activité supplémentaire.",
                           "en": "Tick the box confirming the monthly price of the additional business.",
                           "ar": "ضع علامة في الخانة التي تؤكد السعر الشهري للنشاط الإضافي."},
    "err_activity_name": {"fr": "Vous avez déjà une activité à ce nom.", "en": "You already have a business with this name.",
                          "ar": "لديك بالفعل نشاط بهذا الاسم."},
    "msg_activity_added": {"fr": "« {nom} » est ajoutée à vos activités.", "en": "“{nom}” has been added to your businesses.",
                           "ar": "تمت إضافة « {nom} » إلى أنشطتك."},
    "err_email_used": {"fr": "Cet e-mail est déjà utilisé", "en": "This e-mail is already in use", "ar": "هذا البريد الإلكتروني مستخدم بالفعل"},
    "err_tx": {"fr": "Transaction introuvable", "en": "Transaction not found", "ar": "المعاملة غير موجودة"},
    "err_google_off": {"fr": "La connexion Google n'est pas configurée sur ce serveur", "en": "Google sign-in is not configured on this server",
                       "ar": "تسجيل الدخول عبر Google غير مُفعّل على هذا الخادم"},
    "err_google_bad": {"fr": "Connexion Google refusée : jeton invalide", "en": "Google sign-in refused: invalid token",
                       "ar": "رُفض تسجيل الدخول عبر Google: رمز غير صالح"},
    "err_google_consent": {"fr": "Première connexion : acceptez la notice de protection des données pour créer votre espace",
                           "en": "First sign-in: accept the data protection notice to create your space",
                           "ar": "أول تسجيل دخول: وافق على إشعار حماية المعطيات لإنشاء فضائك"},
    "err_unverified": {"fr": "Confirmez d'abord votre adresse e-mail avec le code reçu",
                       "en": "First confirm your email address with the code you received",
                       "ar": "أكّد أولًا بريدك الإلكتروني بالرمز الذي وصلك"},
    "err_code_wrong": {"fr": "Code incorrect. Essais restants : {n}", "en": "Incorrect code. Attempts left: {n}",
                       "ar": "رمز غير صحيح. المحاولات المتبقية: {n}"},
    "err_code_expired": {"fr": "Ce code a expiré : demandez-en un nouveau", "en": "This code has expired: request a new one",
                         "ar": "انتهت صلاحية هذا الرمز: اطلب رمزًا جديدًا"},
    "err_code_attempts": {"fr": "Trop d'essais : demandez un nouveau code", "en": "Too many attempts: request a new code",
                          "ar": "محاولات كثيرة: اطلب رمزًا جديدًا"},
    "err_code_none": {"fr": "Aucun code en attente : demandez-en un nouveau", "en": "No pending code: request a new one",
                      "ar": "لا يوجد رمز قيد الانتظار: اطلب رمزًا جديدًا"},
    "err_already_verified": {"fr": "Cette adresse est déjà confirmée : connectez-vous", "en": "This address is already confirmed: log in",
                             "ar": "هذا العنوان مؤكَّد بالفعل: سجّل الدخول"},
    "err_no_pending": {"fr": "Aucune inscription en attente pour cette adresse", "en": "No pending sign-up for this address",
                       "ar": "لا يوجد تسجيل قيد الانتظار لهذا العنوان"},
    "err_resend_wait": {"fr": "Patientez {n} s avant de demander un nouveau code", "en": "Wait {n} s before requesting a new code",
                        "ar": "انتظر {n} ثانية قبل طلب رمز جديد"},
    # ------------------------------------------------------------------ comptes et administration
    "err_account_inactive": {"fr": "Ce compte n'est pas actif : contactez l'administrateur",
                             "en": "This account is not active: contact the administrator",
                             "ar": "هذا الحساب غير مفعّل: اتصل بالمسؤول"},
    "err_admin_only": {"fr": "Accès réservé à l'administrateur : reconnectez-vous", "en": "Administrator access only: log in again",
                       "ar": "الدخول مخصص للمسؤول: أعد تسجيل الدخول"},
    "err_admin_login": {"fr": "E-mail ou mot de passe administrateur incorrect", "en": "Incorrect administrator email or password",
                        "ar": "البريد الإلكتروني أو كلمة مرور المسؤول غير صحيحة"},
    "err_pending": {"fr": "Votre demande est en cours d'examen : vous recevrez un e-mail dès l'activation de votre compte",
                    "en": "Your request is being reviewed: you will receive an email as soon as your account is activated",
                    "ar": "طلبك قيد الدراسة: ستصلك رسالة فور تفعيل حسابك"},
    "err_rejected": {"fr": "Votre demande a été refusée. Motif : {motif}", "en": "Your request was declined. Reason: {motif}",
                     "ar": "تم رفض طلبك. السبب: {motif}"},
    "err_suspended": {"fr": "Votre compte est suspendu. Motif : {motif}", "en": "Your account is suspended. Reason: {motif}",
                      "ar": "حسابك معلّق. السبب: {motif}"},
    "no_reason": {"fr": "non précisé", "en": "not specified", "ar": "غير محدد"},
    "err_document_required": {"fr": "Joignez votre registre de commerce (PDF, JPG, PNG ou WEBP)",
                              "en": "Attach your trade register extract (PDF, JPG, PNG or WEBP)",
                              "ar": "أرفق مستخرج السجل التجاري (PDF أو JPG أو PNG أو WEBP)"},
    "err_document_type": {"fr": "Format accepté : PDF, JPG, PNG ou WEBP", "en": "Accepted formats: PDF, JPG, PNG or WEBP",
                          "ar": "الصيغ المقبولة: PDF أو JPG أو PNG أو WEBP"},
    "err_document_size": {"fr": "Le document ne doit pas dépasser 8 Mo", "en": "The document must not exceed 8 MB",
                          "ar": "يجب ألا يتجاوز المستند 8 ميغابايت"},
    "err_document_content": {"fr": "Le contenu du fichier ne correspond pas à son format", "en": "The file content does not match its format",
                             "ar": "محتوى الملف لا يطابق صيغته"},
    "err_google_register": {"fr": "Aucun compte n'est lié à cette adresse Google : inscrivez-vous avec le formulaire pour joindre votre registre de commerce",
                            "en": "No account is linked to this Google address: sign up with the form to attach your trade register",
                            "ar": "لا يوجد حساب مرتبط بعنوان Google هذا: سجّل عبر الاستمارة لإرفاق سجلك التجاري"},
    "err_merchant_not_found": {"fr": "Commerçant introuvable", "en": "Merchant not found", "ar": "التاجر غير موجود"},
    "err_already_decided": {"fr": "Cette demande a déjà été traitée", "en": "This request has already been processed",
                            "ar": "تمت معالجة هذا الطلب مسبقًا"},
    "err_reason_required": {"fr": "Indiquez le motif", "en": "Enter the reason", "ar": "اذكر السبب"},
    "err_credit_subscription": {"fr": "Activez l'essai gratuit ou l'abonnement Merchant Pay Crédit pour accéder à votre score.",
                                "en": "Start the free trial or the Merchant Pay Credit subscription to see your score.",
                                "ar": "فعّل التجربة المجانية أو اشتراك Merchant Pay Crédit للاطلاع على نقطتك."},
    "err_trial_used": {"fr": "L'essai gratuit a déjà été utilisé pour ce commerce.", "en": "The free trial has already been used for this business.",
                       "ar": "سبق استعمال التجربة المجانية لهذا المحل."},
    "err_credit_pending": {"fr": "Une demande de financement est déjà en cours d'étude.", "en": "A financing request is already under review.",
                           "ar": "يوجد طلب تمويل قيد الدراسة بالفعل."},
    "err_credit_history": {"fr": "Historique trop court pour calculer un score : revenez après 30 jours de paiements.",
                           "en": "History too short to compute a score: come back after 30 days of payments.",
                           "ar": "السجل قصير جدًا لحساب النقطة: عد بعد 30 يومًا من المدفوعات."},
    "err_not_found": {"fr": "Élément introuvable", "en": "Item not found", "ar": "العنصر غير موجود"},
    "err_credit_decided": {"fr": "Cette demande a déjà été traitée.", "en": "This request has already been handled.", "ar": "تمت معالجة هذا الطلب بالفعل."},
    "err_bad_action": {"fr": "Action invalide", "en": "Invalid action", "ar": "إجراء غير صالح"},
    "err_not_verified_yet": {"fr": "Le commerçant n'a pas encore confirmé son adresse e-mail",
                             "en": "The merchant has not confirmed their email address yet",
                             "ar": "لم يؤكد التاجر بريده الإلكتروني بعد"},
    "err_no_document": {"fr": "Aucun document déposé", "en": "No document uploaded", "ar": "لم يتم إيداع أي مستند"},
    # ------------------------------------------------------------------ score de santé
    "hs_dynamique": {"fr": "Dynamique des ventes", "en": "Sales momentum", "ar": "ديناميكية المبيعات"},
    "hs_qualite": {"fr": "Qualité des paiements", "en": "Payment quality", "ar": "جودة المدفوعات"},
    "hs_regularite": {"fr": "Régularité de l'activité", "en": "Activity regularity", "ar": "انتظام النشاط"},
    "hs_objectif": {"fr": "Rythme de l'objectif", "en": "Goal pace", "ar": "وتيرة الهدف"},
    "hs_canaux": {"fr": "Diversité des canaux", "en": "Channel diversity", "ar": "تنوع القنوات"},
    "hs_val_growth": {"fr": "{v7} sur 7 jours, {v30} sur 30 jours", "en": "{v7} over 7 days, {v30} over 30 days",
                      "ar": "{v7} على 7 أيام، {v30} على 30 يومًا"},
    "hs_val_rej": {"fr": "{v7} de rejets sur 7 jours, {v30} sur 30 jours", "en": "{v7} declined over 7 days, {v30} over 30 days",
                   "ar": "{v7} مرفوضة على 7 أيام، {v30} على 30 يومًا"},
    "hs_val_days": {"fr": "{n} jours avec des ventes sur 30", "en": "{n} days with sales out of 30", "ar": "{n} يومًا بمبيعات من أصل 30"},
    "hs_val_goal": {"fr": "{v} du rythme attendu", "en": "{v} of the expected pace", "ar": "{v} من الوتيرة المنتظرة"},
    "hs_val_chan": {"fr": "{canal} : {v} des paiements", "en": "{canal}: {v} of payments", "ar": "{canal}: {v} من المدفوعات"},
    "hs_tip_dynamique": {"fr": "Relancez les ventes : offre ciblée sur vos jours creux, rappel aux clients fidèles.",
                         "en": "Boost sales: a targeted offer on your quiet days, a reminder to loyal customers.",
                         "ar": "أنعش المبيعات: عرض موجّه في أيامك الهادئة وتذكير لزبائنك الأوفياء."},
    "hs_tip_qualite": {"fr": "Trop de paiements rejetés : vérifiez le terminal, la connexion et le plafond des cartes.",
                       "en": "Too many declined payments: check the terminal, the connection and card limits.",
                       "ar": "مدفوعات مرفوضة كثيرة: تحقق من الجهاز والاتصال وسقف البطاقات."},
    "hs_tip_regularite": {"fr": "Des jours sans aucune vente électronique : rendez le paiement par carte visible en caisse.",
                          "en": "Days without any electronic sale: make card payment visible at the till.",
                          "ar": "أيام بلا أي بيع إلكتروني: اجعل الدفع بالبطاقة ظاهرًا عند الصندوق."},
    "hs_tip_objectif": {"fr": "Vous êtes en retard sur l'objectif : le simulateur indique l'effort nécessaire.",
                        "en": "You are behind your goal: the simulator shows the effort needed.",
                        "ar": "أنت متأخر عن هدفك: يبيّن المحاكي الجهد اللازم."},
    "hs_tip_canaux": {"fr": "Vos ventes dépendent d'un seul canal : proposez le paiement mobile ou sans contact.",
                      "en": "Your sales depend on one channel: offer mobile or contactless payment.",
                      "ar": "مبيعاتك تعتمد على قناة واحدة: اقترح الدفع عبر الهاتف أو اللاتلامسي."},
    "hs_band_excellent": {"fr": "Excellente santé", "en": "Excellent health", "ar": "صحة ممتازة"},
    "hs_band_bon": {"fr": "Bonne santé", "en": "Good health", "ar": "صحة جيدة"},
    "hs_band_surveiller": {"fr": "À surveiller", "en": "Needs attention", "ar": "تحتاج إلى متابعة"},
    "hs_band_fragile": {"fr": "Fragile", "en": "Fragile", "ar": "هشّة"},
    "hs_band_none": {"fr": "Pas encore de données", "en": "No data yet", "ar": "لا توجد بيانات بعد"},
    "hs_summary_none": {"fr": "Le score apparaîtra dès les premières transactions.", "en": "The score appears with the first transactions.",
                        "ar": "تظهر النتيجة مع أولى المعاملات."},
    "hs_summary": {"fr": "Point à travailler en priorité : {facteur}.", "en": "Priority to work on: {facteur}.",
                   "ar": "النقطة ذات الأولوية: {facteur}."},
    "hs_summary_ok": {"fr": "Tous les facteurs sont au vert.", "en": "All factors are green.", "ar": "كل العوامل في المستوى الجيد."},
    # ------------------------------------------------------------------ mot de passe, Google
    "err_google_ticket": {"fr": "La connexion Google a expiré : cliquez de nouveau sur « Continuer avec Google »",
                          "en": "The Google sign-in expired: click “Continue with Google” again",
                          "ar": "انتهت صلاحية تسجيل الدخول عبر Google: انقر مجددًا على « المتابعة عبر Google »"},
    "msg_reset_sent": {"fr": "Si un compte existe pour cette adresse, un code vient d'y être envoyé.",
                       "en": "If an account exists for this address, a code has just been sent to it.",
                       "ar": "إذا كان هناك حساب بهذا العنوان، فقد أُرسل إليه رمز للتو."},
    "msg_password_reset": {"fr": "Mot de passe changé. Vous pouvez vous connecter.", "en": "Password changed. You can log in.",
                           "ar": "تم تغيير كلمة المرور. يمكنك تسجيل الدخول."},
    "err_pw_current": {"fr": "Le mot de passe actuel est incorrect", "en": "The current password is incorrect",
                       "ar": "كلمة المرور الحالية غير صحيحة"},
    "msg_password_changed": {"fr": "Mot de passe modifié", "en": "Password changed", "ar": "تم تغيير كلمة المرور"},
    # ------------------------------------------------------------------ caisses
    "caisse_default": {"fr": "Caisse {n}", "en": "Till {n}", "ar": "الصندوق {n}"},
    "caisse_online": {"fr": "Vente en ligne", "en": "Online sales", "ar": "البيع عبر الإنترنت"},
    "caisse_type_comptoir": {"fr": "Comptoir (TPE)", "en": "Counter (POS)", "ar": "شبّاك (جهاز الدفع)"},
    "caisse_type_en_ligne": {"fr": "En ligne", "en": "Online", "ar": "عبر الإنترنت"},
    "err_caisse_max": {"fr": "12 caisses au plus", "en": "12 tills at most", "ar": "12 صندوقًا على الأكثر"},
    "err_caisse_online_exists": {"fr": "La caisse de vente en ligne existe déjà", "en": "The online sales till already exists",
                                 "ar": "صندوق البيع عبر الإنترنت موجود بالفعل"},
    "err_caisse_last": {"fr": "Gardez au moins une caisse de comptoir active", "en": "Keep at least one active counter till",
                        "ar": "احتفظ بصندوق شبّاك واحد مفعّل على الأقل"},
    "err_caisse_not_found": {"fr": "Caisse introuvable", "en": "Till not found", "ar": "الصندوق غير موجود"},
    # ------------------------------------------------------------------ messages
    "err_message_short": {"fr": "Votre message est trop court (10 caractères au moins)", "en": "Your message is too short (at least 10 characters)",
                          "ar": "رسالتك قصيرة جدًا (10 أحرف على الأقل)"},
    "err_message_name": {"fr": "Indiquez votre nom", "en": "Enter your name", "ar": "أدخل اسمك"},
    "err_message_rate": {"fr": "Trop de messages envoyés : réessayez dans une heure", "en": "Too many messages sent: try again in an hour",
                         "ar": "أرسلت رسائل كثيرة: أعد المحاولة بعد ساعة"},
    "msg_contact_sent": {"fr": "Merci ! Votre message a bien été transmis.", "en": "Thank you! Your message has been sent.",
                         "ar": "شكرًا! تم إرسال رسالتك."},
    "msg_suggestion_sent": {"fr": "Merci ! Votre idée a été transmise à l'équipe.", "en": "Thank you! Your idea has been sent to the team.",
                            "ar": "شكرًا! تم إرسال فكرتك إلى الفريق."},
    "kind_contact": {"fr": "contact", "en": "contact", "ar": "تواصل"},
    "kind_suggestion": {"fr": "boîte à idées", "en": "idea box", "ar": "صندوق الأفكار"},
    "err_message_not_found": {"fr": "Message introuvable", "en": "Message not found", "ar": "الرسالة غير موجودة"},
    # ------------------------------------------------------------------ notifications
    "notif_ok_title": {"fr": "Aucune alerte en cours", "en": "No current alert", "ar": "لا توجد تنبيهات حالية"},
    "notif_ok_msg": {"fr": "Tout va bien : vous serez prévenu par e-mail dès qu'une alerte apparaîtra.",
                     "en": "All is well: you will be told by email as soon as an alert appears.",
                     "ar": "كل شيء على ما يرام: ستصلك رسالة فور ظهور أي تنبيه."},
    "msg_notif_sent": {"fr": "E-mail envoyé à {email}", "en": "Email sent to {email}", "ar": "أُرسلت الرسالة إلى {email}"},
    "msg_alerts_sent": {"fr": "Alertes activées : {n} alerte(s) en cours envoyée(s) à {email}",
                        "en": "Alerts on: {n} current alert(s) sent to {email}",
                        "ar": "تم تفعيل التنبيهات: أُرسل {n} تنبيه(ات) حالي(ة) إلى {email}"},
    "msg_alerts_none": {"fr": "Alertes activées pour {email} : aucune nouvelle alerte à envoyer pour l'instant. Les prochaines partiront dès leur apparition ; « Envoyer un test » vérifie la réception.",
                        "en": "Alerts on for {email}: no new alert to send right now. The next ones will be sent as soon as they appear; “Send a test” checks delivery.",
                        "ar": "تم تفعيل التنبيهات لـ {email}: لا يوجد تنبيه جديد لإرساله الآن. ستُرسل التنبيهات القادمة فور ظهورها، و«إرسال تجربة» يتحقق من الاستلام."},
    "msg_notif_console": {"fr": "Aucun serveur d'e-mails configuré : le message s'affiche dans le terminal du serveur",
                          "en": "No email server configured: the message is shown in the server terminal",
                          "ar": "لم يتم إعداد خادم بريد: تظهر الرسالة في نافذة الخادم"},
    "msg_notif_demo": {"fr": "{email} est une adresse de démonstration : le message s'affiche dans le terminal du serveur. Indiquez votre adresse dans « Adresse de réception » pour le recevoir.",
                       "en": "{email} is a demo address: the message is shown in the server terminal. Enter your address in “Receiving address” to get it.",
                       "ar": "{email} عنوان تجريبي: تظهر الرسالة في نافذة الخادم. أدخل عنوانك في « عنوان الاستلام » لتستلمها."},
    "err_notif_failed": {"fr": "L'e-mail n'a pas pu partir : vérifiez la configuration du serveur d'e-mails",
                         "en": "The email could not be sent: check the email server settings",
                         "ar": "تعذر إرسال الرسالة: تحقق من إعدادات خادم البريد"},
    # ------------------------------------------------------------------ diagnostic des rejets
    "diag_caisse": {"fr": "Les rejets viennent surtout de {caisse} : {part} des refus, pour {part_tx} des paiements.",
                    "en": "Declines come mostly from {caisse}: {part} of declines for {part_tx} of payments.",
                    "ar": "تأتي معظم حالات الرفض من {caisse}: {part} من الرفض مقابل {part_tx} من المدفوعات."},
    "diag_caisse_act": {"fr": "Vérifiez le terminal de cette caisse : connexion, redémarrage, mise à jour. Si cela continue, appelez votre banque.",
                        "en": "Check this till's terminal: connection, restart, update. If it continues, call your bank.",
                        "ar": "تحقق من جهاز هذا الصندوق: الاتصال، إعادة التشغيل، التحديث. وإن استمر الأمر، اتصل بمصرفك."},
    "diag_ecom": {"fr": "Le paiement en ligne concentre {part} des refus (taux de rejet de {taux}).",
                  "en": "Online payment accounts for {part} of declines (decline rate {taux}).",
                  "ar": "يستحوذ الدفع عبر الإنترنت على {part} من حالات الرفض (نسبة رفض {taux})."},
    "diag_ecom_act": {"fr": "Cause fréquente : carte non activée pour Internet ou code SMS non reçu. Rappelez aux clients d'activer le paiement en ligne auprès de leur banque ou d'Algérie Poste.",
                      "en": "Frequent cause: card not enabled for online use or SMS code not received. Remind customers to enable online payment with their bank or Algérie Poste.",
                      "ar": "سبب شائع: بطاقة غير مفعّلة للدفع عبر الإنترنت أو رمز SMS لم يصل. ذكّر الزبائن بتفعيل الدفع الإلكتروني لدى مصرفهم أو بريد الجزائر."},
    "diag_heure": {"fr": "Les refus se concentrent entre {debut} h et {fin} h ({part} des refus).",
                   "en": "Declines cluster between {debut}:00 and {fin}:00 ({part} of declines).",
                   "ar": "تتركز حالات الرفض بين الساعة {debut} والساعة {fin} ({part} من الرفض)."},
    "diag_heure_act": {"fr": "Aux heures de pointe, le réseau peut saturer : ne relancez pas le paiement plusieurs fois et gardez un autre moyen de paiement prêt.",
                       "en": "At peak times the network can saturate: do not retry the payment several times and keep another payment method ready.",
                       "ar": "في أوقات الذروة قد تتشبع الشبكة: لا تكرر محاولة الدفع عدة مرات وجهّز وسيلة دفع أخرى."},
    "diag_fin_mois": {"fr": "Les refus sont plus fréquents en fin de mois ({fin} contre {reste} le reste du mois).",
                      "en": "Declines are more frequent at month end ({fin} against {reste} the rest of the month).",
                      "ar": "يكثر الرفض في آخر الشهر ({fin} مقابل {reste} في بقية الشهر)."},
    "diag_fin_mois_act": {"fr": "Soldes ou plafonds atteints chez les clients : proposez le paiement mobile, un acompte ou un règlement en deux fois.",
                          "en": "Customers' balances or limits are reached: offer mobile payment, a deposit or payment in two instalments.",
                          "ar": "أرصدة الزبائن أو سقوفهم مستنفدة: اقترح الدفع عبر الهاتف أو عربونًا أو الدفع على مرحلتين."},
    "diag_montant": {"fr": "Les gros montants sont plus souvent refusés ({taux} de rejet au-dessus de {seuil}).",
                     "en": "Large amounts are declined more often ({taux} declined above {seuil}).",
                     "ar": "تُرفض المبالغ الكبيرة أكثر ({taux} رفض فوق {seuil})."},
    "diag_montant_act": {"fr": "Plafond des cartes atteint : proposez de régler en deux fois ou par virement.",
                         "en": "Card limit reached: offer to pay in two instalments or by transfer.",
                         "ar": "سقف البطاقة مستنفد: اقترح الدفع على مرحلتين أو بالتحويل."},
    "diag_none": {"fr": "Aucune cause dominante : les refus sont répartis entre caisses, canaux et heures.",
                  "en": "No dominant cause: declines are spread across tills, channels and hours.",
                  "ar": "لا يوجد سبب غالب: حالات الرفض موزعة بين الصناديق والقنوات والساعات."},
    "diag_none_act": {"fr": "Surveillez l'évolution sur quelques jours ; si le taux reste élevé, contactez votre banque.",
                      "en": "Watch the trend for a few days; if the rate stays high, contact your bank.",
                      "ar": "راقب التطور لبضعة أيام؛ وإن بقيت النسبة مرتفعة فاتصل بمصرفك."},
    "diag_recovery": {"fr": "En ramenant les rejets à {cible}, vous récupéreriez environ {montant} par mois.",
                      "en": "Bringing declines back to {cible} would recover about {montant} a month.",
                      "ar": "بإرجاع نسبة الرفض إلى {cible} تسترجع نحو {montant} شهريًا."},
    # ------------------------------------------------------------------ trésorerie
    "treso_title": {"fr": "Trésorerie tendue en fin de mois", "en": "Tight cash at month end", "ar": "سيولة متوترة في آخر الشهر"},
    "treso_msg": {"fr": "Risque de {proba} que vos encaissements de {mois} ne couvrent pas vos charges ({charges}).",
                  "en": "{proba} risk that your {mois} collections will not cover your costs ({charges}).",
                  "ar": "احتمال {proba} ألا تغطي تحصيلات {mois} أعباءك ({charges})."},
    "treso_detail": {"fr": "Projection médiane : {p50}, soit un manque d'environ {manque}.",
                     "en": "Median projection: {p50}, a shortfall of about {manque}.",
                     "ar": "الإسقاط الوسيط: {p50}، أي نقص بنحو {manque}."},
    "reco_treso_title": {"fr": "Sécuriser la fin du mois", "en": "Secure the end of the month", "ar": "تأمين آخر الشهر"},
    "reco_treso_msg": {"fr": "Il manquerait environ {manque} : relancez vos clients fidèles, avancez une offre sur vos jours creux et réduisez les rejets.",
                       "en": "About {manque} would be missing: reach out to loyal customers, bring forward an offer on quiet days and cut declines.",
                       "ar": "سينقص نحو {manque}: تواصل مع زبائنك الأوفياء، وقدّم عرضًا في أيامك الهادئة، وقلّل حالات الرفض."},
    "reco_treso_why": {"fr": "Probabilité de ne pas couvrir les charges : {proba}.", "en": "Probability of not covering costs: {proba}.",
                       "ar": "احتمال عدم تغطية الأعباء: {proba}."},
    # ------------------------------------------------------------------ calendrier algérien
    "cal_explained": {"fr": "Une partie de la baisse s'explique par : {evenements}.", "en": "Part of the drop is explained by: {evenements}.",
                      "ar": "يُفسَّر جزء من الانخفاض بـ: {evenements}."},
    "cal_measured": {"fr": "La dernière fois ({date}), votre encaissé a varié de {pct} par rapport à un jour habituel.",
                     "en": "Last time ({date}), your collections changed by {pct} compared with a usual day.",
                     "ar": "في المرة السابقة ({date})، تغيّر تحصيلك بنسبة {pct} مقارنة بيوم عادي."},
    "ev_new_year": {"fr": "Nouvel An", "en": "New Year", "ar": "رأس السنة الميلادية"},
    "ev_yennayer": {"fr": "Yennayer", "en": "Yennayer", "ar": "يناير (رأس السنة الأمازيغية)"},
    "ev_ramadan": {"fr": "Début du Ramadan", "en": "Start of Ramadan", "ar": "بداية رمضان"},
    "ev_aid_fitr": {"fr": "Aïd el-Fitr", "en": "Eid al-Fitr", "ar": "عيد الفطر"},
    "ev_labour": {"fr": "Fête du Travail", "en": "Labour Day", "ar": "عيد العمال"},
    "ev_aid_adha": {"fr": "Aïd el-Adha", "en": "Eid al-Adha", "ar": "عيد الأضحى"},
    "ev_muharram": {"fr": "Awal Moharram", "en": "Islamic New Year", "ar": "أول محرم"},
    "ev_achoura": {"fr": "Achoura", "en": "Ashura", "ar": "عاشوراء"},
    "ev_independence": {"fr": "Fête de l'Indépendance", "en": "Independence Day", "ar": "عيد الاستقلال"},
    "ev_rentree": {"fr": "Rentrée scolaire", "en": "Back to school", "ar": "الدخول المدرسي"},
    "ev_mawlid": {"fr": "Mawlid Ennabaoui", "en": "Mawlid", "ar": "المولد النبوي الشريف"},
    "ev_revolution": {"fr": "Anniversaire de la Révolution", "en": "Revolution Day", "ar": "عيد اندلاع الثورة"},
    "adv_ramadan_food": {"fr": "Les ventes se déplacent après le ftour : prévoyez personnel et stock de 19 h à minuit.",
                         "en": "Sales move after iftar: plan staff and stock from 7 pm to midnight.",
                         "ar": "تنتقل المبيعات إلى ما بعد الإفطار: جهّز العمال والمخزون من السابعة مساءً إلى منتصف الليل."},
    "adv_ramadan_other": {"fr": "Horaires décalés pendant le Ramadan : affichez vos nouveaux horaires et préparez l'Aïd dès la 3e semaine.",
                          "en": "Shifted hours during Ramadan: show your new hours and prepare for Eid from the third week.",
                          "ar": "مواقيت مختلفة في رمضان: أعلن مواقيتك الجديدة وحضّر للعيد بدءًا من الأسبوع الثالث."},
    "adv_aid": {"fr": "Pic d'achats les jours d'avant, puis activité réduite : anticipez le stock et vérifiez vos TPE avant l'affluence.",
                "en": "A buying peak in the days before, then reduced activity: plan stock and check your terminals before the rush.",
                "ar": "ذروة شراء في الأيام السابقة ثم نشاط منخفض: استبق المخزون وتحقق من أجهزة الدفع قبل الازدحام."},
    "adv_holiday": {"fr": "Jour férié : activité réduite attendue. Une offre la veille peut compenser.",
                    "en": "Public holiday: reduced activity expected. An offer the day before can make up for it.",
                    "ar": "يوم عطلة: نشاط منخفض متوقع. يمكن لعرض في اليوم السابق أن يعوّض ذلك."},
    "adv_rentree": {"fr": "Forte demande en fournitures, habillement et services : mettez en avant le paiement par carte.",
                    "en": "Strong demand for supplies, clothing and services: put card payment forward.",
                    "ar": "طلب قوي على الأدوات والملابس والخدمات: أبرز الدفع بالبطاقة."},
    "adv_yennayer": {"fr": "Repas et cadeaux de Yennayer : un temps fort pour l'alimentation et la restauration.",
                     "en": "Yennayer meals and gifts: a strong moment for food shops and restaurants.",
                     "ar": "وجبات وهدايا يناير: موسم قوي للمواد الغذائية والإطعام."},
    "adv_new_year": {"fr": "Achats de fin d'année : vérifiez la capacité de vos caisses et le réseau de paiement.",
                     "en": "Year-end shopping: check your tills' capacity and the payment network.",
                     "ar": "مشتريات آخر السنة: تحقق من قدرة صناديقك وشبكة الدفع."},
    "msg_pending": {"fr": "Adresse confirmée. Votre demande est transmise à l'administrateur, qui vérifie votre registre de commerce. Vous recevrez un e-mail dès l'activation de votre compte.",
                    "en": "Address confirmed. Your request has been sent to the administrator, who checks your trade register. You will receive an email as soon as your account is activated.",
                    "ar": "تم تأكيد العنوان. أُرسل طلبك إلى المسؤول الذي يتحقق من سجلك التجاري. ستصلك رسالة فور تفعيل حسابك."},
}


def tr(lang: str, key: str, **kw) -> str:
    entry = T[key]
    return entry.get(lang, entry[DEFAULT]).format(**kw)


def caisse_label(nom: str | None, kind: str | None, rang: int | None, lang: str = DEFAULT) -> str:
    """Nom affiché d'une caisse : celui choisi par le commerçant, sinon « Caisse n » ou « Vente en ligne » traduits."""
    if nom:
        return nom
    if kind == "en_ligne":
        return tr(lang, "caisse_online")
    return tr(lang, "caisse_default", n=rang or 1)
