"""Envoi du code de vérification par e-mail (SMTP), dans la langue de l'utilisateur.

Sans serveur SMTP configuré (MP_SMTP_USER vide), le code est affiché dans le terminal du serveur :
la démonstration reste possible hors connexion. Avec Gmail, il suffit de MP_SMTP_USER (adresse Gmail)
et de MP_SMTP_PASSWORD (mot de passe d'application Google).
"""
from __future__ import annotations

import html
import logging
import smtplib
import ssl
import time
from email.message import EmailMessage
from email.utils import formataddr

try:  # certificats racines fournis avec Python (évite CERTIFICATE_VERIFY_FAILED sur certains Mac)
    import certifi
except ImportError:  # pragma: no cover
    certifi = None

from . import config

log = logging.getLogger("merchant_pay.mail")

TEXTS = {
    "fr": {
        "subject": "{code} est votre code Merchant Pay",
        "hello": "Bonjour {name},",
        "intro": "Pour confirmer votre adresse e-mail et activer votre espace Merchant Pay, saisissez ce code :",
        "validity": "Ce code est valable {minutes} minutes.",
        "ignore": "Si vous n'avez pas créé de compte Merchant Pay, ignorez cet e-mail.",
        "footer": "Merchant Pay – Challenge FINOVIA – ENSM × SATIM",
        "reset_subject": "{code} : code pour choisir un nouveau mot de passe Merchant Pay",
        "reset_intro": "Vous avez demandé à changer votre mot de passe. Saisissez ce code dans Merchant Pay :",
        "reset_ignore": "Si vous n'êtes pas à l'origine de cette demande, ignorez cet e-mail : votre mot de passe reste inchangé.",
        "alerts_subject": "Merchant Pay : {n} nouvelles alertes pour {name}",
        "alerts_subject_one": "Merchant Pay : {titre} ({name})",
        "alerts_intro": "Voici ce qui demande votre attention :",
        "alerts_open": "Ouvrez Merchant Pay pour voir le détail et les recommandations.",
        "alerts_cta": "Voir mes alertes",
        "alerts_when": "Alerte détectée le {date}.",
        "alerts_why": "Vous recevez cet e-mail car les alertes par e-mail sont activées dans « Mon commerce ». Vous pouvez les désactiver ou changer d’adresse au même endroit.",
        "level_critique": "Critique", "level_attention": "Attention", "level_info": "Information", "level_succes": "Tout va bien",
    },
    "en": {
        "subject": "{code} is your Merchant Pay code",
        "hello": "Hello {name},",
        "intro": "To confirm your email address and activate your Merchant Pay space, enter this code:",
        "validity": "This code is valid for {minutes} minutes.",
        "ignore": "If you did not create a Merchant Pay account, ignore this email.",
        "footer": "Merchant Pay – FINOVIA challenge – ENSM × SATIM",
        "reset_subject": "{code}: code to choose a new Merchant Pay password",
        "reset_intro": "You asked to change your password. Enter this code in Merchant Pay:",
        "reset_ignore": "If you did not make this request, ignore this email: your password stays the same.",
        "alerts_subject": "Merchant Pay: {n} new alerts for {name}",
        "alerts_subject_one": "Merchant Pay: {titre} ({name})",
        "alerts_intro": "Here is what needs your attention:",
        "alerts_open": "Open Merchant Pay to see the details and recommendations.",
        "alerts_cta": "See my alerts",
        "alerts_when": "Alert detected on {date}.",
        "alerts_why": "You receive this email because email alerts are on in “My business”. You can turn them off or change the address there.",
        "level_critique": "Critical", "level_attention": "Warning", "level_info": "Information", "level_succes": "All good",
    },
    "ar": {
        "subject": "{code} هو رمز التحقق الخاص بك في Merchant Pay",
        "hello": "مرحبًا {name}،",
        "intro": "لتأكيد بريدك الإلكتروني وتفعيل فضائك في Merchant Pay، أدخل هذا الرمز:",
        "validity": "هذا الرمز صالح لمدة {minutes} دقائق.",
        "ignore": "إذا لم تقم بإنشاء حساب في Merchant Pay، تجاهل هذه الرسالة.",
        "footer": "Merchant Pay – تحدي FINOVIA – ENSM × SATIM",
        "reset_subject": "{code}: رمز اختيار كلمة مرور جديدة في Merchant Pay",
        "reset_intro": "طلبت تغيير كلمة المرور. أدخل هذا الرمز في Merchant Pay:",
        "reset_ignore": "إذا لم تكن صاحب هذا الطلب، تجاهل هذه الرسالة: تبقى كلمة مرورك دون تغيير.",
        "alerts_subject": "Merchant Pay: {n} تنبيهات جديدة لـ {name}",
        "alerts_subject_one": "Merchant Pay: {titre} ({name})",
        "alerts_intro": "إليك ما يستحق انتباهك:",
        "alerts_open": "افتح Merchant Pay للاطلاع على التفاصيل والتوصيات.",
        "alerts_cta": "الاطلاع على تنبيهاتي",
        "alerts_when": "تم رصد التنبيه في {date}.",
        "alerts_why": "تصلك هذه الرسالة لأن التنبيهات عبر البريد مفعّلة في « متجري ». يمكنك إيقافها أو تغيير العنوان من هناك.",
        "level_critique": "حرج", "level_attention": "انتباه", "level_info": "معلومة", "level_succes": "كل شيء على ما يرام",
    },
}


SLOGANS = {"fr": "Encaissez. Comprenez. Décidez.", "en": "Collect. Understand. Decide.", "ar": "حصِّل. افهم. قرِّر."}


def _header(lang: str) -> str:
    return ('<div style="background:#0b3d2e;color:#ffffff;padding:16px 24px">'
            '<div style="font-size:18px;font-weight:bold">Merchant Pay</div>'
            f'<div style="font-size:13px;color:#f5b83d;margin-top:2px">{html.escape(SLOGANS.get(lang, SLOGANS["fr"]))}</div></div>')


def da_text(amount: float, lang: str) -> str:
    """Montant lisible dans un e-mail : 1 250 000 DA, 1,250,000 DZD ou 1.250.000 دج."""
    n = f"{int(round(amount)):,}"
    if lang == "fr":
        return n.replace(",", "\u202f") + " DA"
    if lang == "ar":
        return n.replace(",", ".") + " دج"
    return n + " DZD"


def smtp_configured() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_USER and config.SMTP_PASSWORD)


RESERVED_TLDS = (".test", ".example", ".invalid", ".localhost", ".local")


def deliverable(email: str) -> bool:
    """Faux pour les adresses de démonstration (domaines réservés .test, .example…) : rien n'est envoyé, le message
    s'affiche dans le terminal. Évite des e-mails « adresse introuvable » dans la boîte de l'expéditeur."""
    domain = (email or "").rsplit("@", 1)[-1].lower()
    return bool(domain) and not domain.endswith(RESERVED_TLDS) and domain not in ("example.com", "example.org", "example.net")


def render(code: str, lang: str, name: str, kind: str = "verify") -> tuple[str, str, str]:
    """E-mail contenant un code : confirmation de l'adresse (verify) ou nouveau mot de passe (reset)."""
    t = dict(TEXTS.get(lang, TEXTS["fr"]))
    if kind == "reset":
        t.update(subject=t["reset_subject"], intro=t["reset_intro"], ignore=t["reset_ignore"])
    minutes = config.CODE_MINUTES
    subject = t["subject"].format(code=code)
    text = "\n\n".join([t["hello"].format(name=name), t["intro"], code, t["validity"].format(minutes=minutes),
                        t["ignore"], t["footer"]])
    direction = "rtl" if lang == "ar" else "ltr"
    e = html.escape
    body = f"""<!doctype html>
<html lang="{lang}" dir="{direction}"><body style="margin:0;padding:24px;background:#eef4f1;font-family:Arial,Helvetica,sans-serif;color:#13241d">
  <div style="max-width:480px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;border:1px solid #d6e5de">
    {_header(lang)}
    <div style="padding:24px">
      <p style="margin:0 0 12px">{e(t["hello"].format(name=name))}</p>
      <p style="margin:0 0 18px;color:#47584f">{e(t["intro"])}</p>
      <p dir="ltr" style="margin:0 0 18px;font-size:34px;font-weight:bold;letter-spacing:8px;text-align:center;font-family:'Courier New',monospace;color:#0f7b5f">{e(code)}</p>
      <p style="margin:0 0 8px;color:#47584f">{e(t["validity"].format(minutes=minutes))}</p>
      <p style="margin:0;color:#66766e;font-size:13px">{e(t["ignore"])}</p>
    </div>
    <div style="padding:12px 24px;border-top:1px solid #d6e5de;color:#66766e;font-size:12px">{e(t["footer"])}</div>
  </div>
</body></html>"""
    return subject, text, body


def print_console(to_email: str, code: str, reason: str = "aucun serveur SMTP configuré") -> None:
    banner = "=" * 64
    print(f"\n{banner}\n  Merchant Pay : code de vérification ({reason})\n"
          f"  Destinataire : {to_email}\n  Code : {code}   (valable {config.CODE_MINUTES} minutes)\n{banner}\n", flush=True)


def send_code(to_email: str, code: str, lang: str, name: str, kind: str = "verify") -> str:
    """Envoie le code. Renvoie « email » (envoyé par SMTP) ou « console » (affiché dans le terminal)."""
    subject, text, body = render(code, lang, name or to_email, kind)
    if not smtp_configured() or not deliverable(to_email):
        why = "aucun serveur SMTP configuré" if not smtp_configured() else "adresse de démonstration"
        print_console(to_email, code, why if kind == "verify" else f"nouveau mot de passe, {why}")
        return "console"
    _send(to_email, subject, text, body)
    log.info("Code de vérification envoyé à %s", to_email)
    return "email"


# --------------------------------------------------------------------------- e-mails de suivi du compte
NOTICES = {
    "credit_accordee": {
        "fr": ("Votre demande de financement est acceptée", "Bonne nouvelle : votre banque a accepté votre demande de {montant} sur {duree} mois.",
               "Message de votre conseiller : {motif}. Retrouvez le détail dans Merchant Pay, rubrique Score crédit."),
        "en": ("Your financing request is approved", "Good news: your bank approved your request for {montant} over {duree} months.",
               "Message from your adviser: {motif}. See the details in Merchant Pay, Credit score."),
        "ar": ("تمت الموافقة على طلب التمويل", "خبر سار: وافق بنكك على طلبك بمبلغ {montant} على مدى {duree} شهرًا.",
               "رسالة مستشارك: {motif}. اطّلع على التفاصيل في Merchant Pay، قسم نقطة الائتمان."),
    },
    "credit_refusee": {
        "fr": ("Votre demande de financement", "Votre demande de {montant} sur {duree} mois n'a pas été acceptée pour le moment.",
               "Motif : {motif}. Les leviers de la page Score crédit indiquent ce qui améliorera votre dossier."),
        "en": ("Your financing request", "Your request for {montant} over {duree} months was not approved for now.",
               "Reason: {motif}. The levers on the Credit score page show what will strengthen your file."),
        "ar": ("طلب التمويل الخاص بك", "لم تتم الموافقة على طلبك بمبلغ {montant} على مدى {duree} شهرًا في الوقت الحالي.",
               "السبب: {motif}. تبيّن روافع صفحة نقطة الائتمان ما يحسّن ملفك."),
    },
    "approved": {
        "fr": ("Votre espace Merchant Pay est activé", "Bonne nouvelle : l'administrateur a validé votre registre de commerce.",
               "Vous pouvez maintenant vous connecter et suivre vos encaissements."),
        "en": ("Your Merchant Pay space is active", "Good news: the administrator approved your trade register.",
               "You can now log in and follow your collections."),
        "ar": ("تم تفعيل فضائك في Merchant Pay", "خبر سار: صادق المسؤول على سجلك التجاري.",
               "يمكنك الآن تسجيل الدخول ومتابعة تحصيلاتك."),
    },
    "rejected": {
        "fr": ("Votre demande Merchant Pay", "Votre demande d'ouverture de compte n'a pas été acceptée.", "Motif : {motif}"),
        "en": ("Your Merchant Pay request", "Your account request was not accepted.", "Reason: {motif}"),
        "ar": ("طلبك في Merchant Pay", "لم يتم قبول طلب فتح حسابك.", "السبب: {motif}"),
    },
    "suspended": {
        "fr": ("Votre compte Merchant Pay est suspendu", "L'administrateur a suspendu l'accès à votre espace.", "Motif : {motif}"),
        "en": ("Your Merchant Pay account is suspended", "The administrator suspended access to your space.", "Reason: {motif}"),
        "ar": ("تم تعليق حسابك في Merchant Pay", "علّق المسؤول الوصول إلى فضائك.", "السبب: {motif}"),
    },
    "reactivated": {
        "fr": ("Votre compte Merchant Pay est réactivé", "L'accès à votre espace est de nouveau ouvert.", "Vous pouvez vous reconnecter."),
        "en": ("Your Merchant Pay account is active again", "Access to your space is open again.", "You can log in again."),
        "ar": ("أُعيد تفعيل حسابك في Merchant Pay", "أصبح الوصول إلى فضائك متاحًا من جديد.", "يمكنك تسجيل الدخول مجددًا."),
    },
    "new_message": {
        "fr": ("Nouveau message ({type}) : {name}", "{name} ({email}) a écrit : « {extrait} »",
               "Ouvrez l'espace administrateur, rubrique Messages, pour le lire en entier."),
        "en": ("New message ({type}): {name}", "{name} ({email}) wrote: “{extrait}”",
               "Open the administrator space, Messages, to read it in full."),
        "ar": ("رسالة جديدة ({type}): {name}", "كتب {name} ({email}): « {extrait} »",
               "افتح فضاء المسؤول، قسم الرسائل، لقراءتها كاملة."),
    },
    "password_changed": {
        "fr": ("Votre mot de passe Merchant Pay a été changé", "Le mot de passe de votre espace vient d'être modifié.",
               "Si ce n'est pas vous, choisissez-en un nouveau avec « Mot de passe oublié » et prévenez l'administrateur."),
        "en": ("Your Merchant Pay password was changed", "The password of your space has just been changed.",
               "If this was not you, choose a new one with “Forgot password” and tell the administrator."),
        "ar": ("تم تغيير كلمة مرورك في Merchant Pay", "تم للتو تغيير كلمة مرور فضائك.",
               "إذا لم تكن أنت، اختر كلمة جديدة عبر « نسيت كلمة المرور » وأبلغ المسؤول."),
    },
    "new_request": {
        "fr": ("Nouvelle demande de compte : {name}", "{name} ({email}) a confirmé son adresse et attend la validation de son registre de commerce.",
               "Ouvrez l'espace administrateur pour examiner la demande."),
        "en": ("New account request: {name}", "{name} ({email}) confirmed their address and is waiting for trade register approval.",
               "Open the administrator space to review the request."),
        "ar": ("طلب حساب جديد: {name}", "أكد {name} ({email}) عنوانه وينتظر المصادقة على سجله التجاري.",
               "افتح فضاء المسؤول لدراسة الطلب."),
    },
}


def render_notice(kind: str, lang: str, **values) -> tuple[str, str, str]:
    subject, line1, line2 = (x.format(**values) for x in NOTICES[kind].get(lang, NOTICES[kind]["fr"]))
    footer = TEXTS.get(lang, TEXTS["fr"])["footer"]
    direction = "rtl" if lang == "ar" else "ltr"
    e = html.escape
    text = "\n\n".join([line1, line2, footer])
    body = f"""<!doctype html>
<html lang="{lang}" dir="{direction}"><body style="margin:0;padding:24px;background:#eef4f1;font-family:Arial,Helvetica,sans-serif;color:#13241d">
  <div style="max-width:480px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;border:1px solid #d6e5de">
    {_header(lang)}
    <div style="padding:24px"><p style="margin:0 0 12px;font-size:16px">{e(line1)}</p><p style="margin:0;color:#47584f">{e(line2)}</p></div>
    <div style="padding:12px 24px;border-top:1px solid #d6e5de;color:#66766e;font-size:12px">{e(footer)}</div>
  </div>
</body></html>"""
    return subject, text, body


def send_notice(to_email: str, kind: str, lang: str = "fr", **values) -> str:
    """E-mail de suivi (validation, refus, suspension…). Ne bloque jamais l'action de l'administrateur."""
    subject, text, body = render_notice(kind, lang, **values)
    if not smtp_configured() or not deliverable(to_email):
        why = "aucun serveur SMTP configuré" if not smtp_configured() else "adresse de démonstration"
        print(f"\nMerchant Pay : e-mail « {subject} » pour {to_email} ({why})\n", flush=True)
        return "console"
    try:
        _send(to_email, subject, text, body)
        return "email"
    except Exception as exc:
        log.warning("Échec de l'envoi de « %s » à %s : %s", subject, to_email, explain(exc))
        print(f"\nMerchant Pay : e-mail « {subject} » non envoyé à {to_email} : {explain(exc)}\n", flush=True)
        return "echec"


LEVEL_COLORS = {"critique": "#c62828", "attention": "#b26a00", "info": "#0f6fae", "succes": "#0f7b5f"}


def render_alerts(lang: str, name: str, alerts: list[dict], business: str | None = None) -> tuple[str, str, str]:
    """Récapitulatif des nouvelles alertes d'un commerçant : niveau, titre, message, détail, et un bouton vers l'application.
    L'objet nomme le commerce concerné (utile quand un titulaire a plusieurs activités)."""
    t = TEXTS.get(lang, TEXTS["fr"])
    e = html.escape
    real = [a for a in alerts if a.get("id")]
    where = business or name
    subject = (t["alerts_subject_one"].format(titre=alerts[0]["titre"], name=where) if len(alerts) == 1
               else t["alerts_subject"].format(n=len(alerts), name=where))
    link = f"{config.APP_URL}/alertes"
    lines = [t["hello"].format(name=name), t["alerts_intro"]]
    items = []
    for a in alerts:
        level = a.get("niveau") or "info"
        lines.append(f"- [{t.get('level_' + level, level)}] {a['titre']} : {a['message']}" + (f" ({a['detail']})" if a.get("detail") else ""))
        color = LEVEL_COLORS.get(level, "#0f7b5f")
        detail = f'<div style="margin-top:4px;color:#47584f;font-size:13px">{e(a["detail"])}</div>' if a.get("detail") else ""
        tag = (f'<span style="display:inline-block;font-size:11px;font-weight:bold;color:{color};border:1px solid {color};'
               f'border-radius:999px;padding:1px 8px;margin-bottom:4px">{e(t.get("level_" + level, level))}</span>')
        items.append(f'<div style="border-inline-start:4px solid {color};padding:10px 12px;margin:0 0 10px;background:#f6faf8;border-radius:6px">'
                     f'{tag}<div style="font-weight:bold">{e(a["titre"])}</div><div style="margin-top:2px">{e(a["message"])}</div>{detail}</div>')
    lines += [t["alerts_open"], link, t["alerts_why"], t["footer"]]
    direction = "rtl" if lang == "ar" else "ltr"
    button = (f'<a href="{e(link)}" style="display:inline-block;background:#0f7b5f;color:#ffffff;text-decoration:none;font-weight:bold;'
              f'padding:12px 20px;border-radius:10px">{e(t["alerts_cta"])}</a>')
    body = f"""<!doctype html>
<html lang="{lang}" dir="{direction}"><body style="margin:0;padding:24px;background:#eef4f1;font-family:Arial,Helvetica,sans-serif;color:#13241d">
  <div style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;border:1px solid #d6e5de">
    {_header(lang)}
    <div style="padding:24px">
      <p style="margin:0 0 12px">{e(t["hello"].format(name=name))}</p>
      <p style="margin:0 0 14px;color:#47584f">{e(t["alerts_intro"])}</p>
      {''.join(items)}
      <p style="margin:16px 0 18px;color:#47584f">{e(t["alerts_open"])}</p>
      {button if real or alerts else ''}
    </div>
    <div style="padding:12px 24px;border-top:1px solid #d6e5de;color:#66766e;font-size:12px">{e(t["alerts_why"])}<br>{e(t["footer"])}</div>
  </div>
</body></html>"""
    return subject, "\n\n".join(lines), body


def send_alerts(to_email: str, lang: str, name: str, alerts: list[dict], business: str | None = None) -> str:
    """« email » : envoyé ; « console » : pas de serveur SMTP ; « demo » : adresse de démonstration ; « echec » : refusé."""
    subject, text, body = render_alerts(lang, name, alerts, business)
    if not smtp_configured() or not deliverable(to_email):
        why = "aucun serveur SMTP configuré" if not smtp_configured() else "adresse de démonstration"
        print(f"\nMerchant Pay : e-mail « {subject} » pour {to_email} ({why})\n", flush=True)
        return "console" if not smtp_configured() else "demo"
    try:
        _send(to_email, subject, text, body)
        return "email"
    except Exception as exc:
        print(f"\nMerchant Pay : alertes non envoyées à {to_email} : {explain(exc)}\n", flush=True)
        return "echec"


TRANSIENT = (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, TimeoutError, ConnectionResetError)


def _send(to_email: str, subject: str, text: str, body: str) -> None:
    """Envoi avec un second essai automatique si la connexion est coupée (réseau instable)."""
    try:
        _send_once(to_email, subject, text, body)
    except TRANSIENT:
        time.sleep(1.5)
        _send_once(to_email, subject, text, body)


def _send_once(to_email: str, subject: str, text: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr(("Merchant Pay", config.SMTP_FROM))
    msg["To"] = to_email
    msg.set_content(text)
    msg.add_alternative(body, subtype="html")
    with _connect() as s:
        s.send_message(msg)


def _ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()


def _connect(timeout: int = 20):
    """Connexion authentifiée au serveur SMTP : SSL direct sur le port 465, STARTTLS sinon (587)."""
    if config.SMTP_PORT == 465:
        s = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=timeout, context=_ssl_context())
    else:
        s = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=timeout)
        s.starttls(context=_ssl_context())
    try:
        s.login(config.SMTP_USER, config.SMTP_PASSWORD)
    except BaseException:
        s.close()
        raise
    return s


def explain(exc: BaseException) -> str:
    """Cause probable d'un échec d'envoi, en clair, pour le terminal du serveur."""
    gmail = config.SMTP_HOST == "smtp.gmail.com"
    if isinstance(exc, smtplib.SMTPAuthenticationError) or (gmail and isinstance(exc, smtplib.SMTPServerDisconnected)):
        if gmail:
            return ("Gmail refuse la connexion : la validation en deux étapes doit être activée sur le compte, "
                    "et MP_SMTP_PASSWORD doit être un mot de passe d'application de 16 lettres "
                    "(https://myaccount.google.com/apppasswords), pas le mot de passe habituel.")
        return "le serveur d'e-mails refuse l'identifiant ou le mot de passe (MP_SMTP_USER, MP_SMTP_PASSWORD)."
    if isinstance(exc, ssl.SSLCertVerificationError):
        return "certificat non vérifié : installez les certificats de Python (pip install certifi)."
    if isinstance(exc, smtplib.SMTPException):
        return f"le serveur d'e-mails a refusé l'envoi ({exc})."
    if isinstance(exc, OSError):
        return (f"serveur {config.SMTP_HOST}:{config.SMTP_PORT} injoignable : le réseau bloque peut-être l'envoi d'e-mails. "
                "Essayez MP_SMTP_PORT=465, ou un autre réseau (partage de connexion du téléphone).")
    return f"{type(exc).__name__} : {exc}"


def check_connection() -> tuple[bool, str]:
    """Vérifie l'identification auprès du serveur d'e-mails, sans rien envoyer."""
    try:
        with _connect(timeout=12):
            pass
        return True, f"connexion au serveur d'e-mails réussie ({config.SMTP_HOST}:{config.SMTP_PORT})"
    except Exception as exc:  # noqa: BLE001 — on veut un message clair, quelle que soit l'erreur
        return False, explain(exc)
