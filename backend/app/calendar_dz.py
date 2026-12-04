"""Calendrier commercial algérien : jours fériés et temps forts qui font varier l'activité.

Les fêtes religieuses suivent le calendrier lunaire : leurs dates sont approximatives (à un jour près)
et signalées comme telles. Sert à expliquer une baisse (« Aïd el-Adha ») et à préparer les prochains
temps forts avec un conseil adapté à l'activité du commerçant."""
from __future__ import annotations

from datetime import date

import pandas as pd

from .analytics import daily_accepted
from .i18n import dmy, pct, tr

# (date, clé, durée en jours, date approximative, type de conseil)
EVENTS: list[tuple[date, str, int, bool, str]] = [
    (date(2026, 1, 1), "ev_new_year", 1, False, "adv_new_year"),
    (date(2026, 1, 12), "ev_yennayer", 1, False, "adv_yennayer"),
    (date(2026, 2, 18), "ev_ramadan", 1, True, "ramadan"),
    (date(2026, 3, 20), "ev_aid_fitr", 2, True, "adv_aid"),
    (date(2026, 5, 1), "ev_labour", 1, False, "adv_holiday"),
    (date(2026, 5, 27), "ev_aid_adha", 2, True, "adv_aid"),
    (date(2026, 6, 16), "ev_muharram", 1, True, "adv_holiday"),
    (date(2026, 6, 25), "ev_achoura", 1, True, "adv_holiday"),
    (date(2026, 7, 5), "ev_independence", 1, False, "adv_holiday"),
    (date(2026, 8, 26), "ev_mawlid", 1, True, "adv_holiday"),
    (date(2026, 9, 20), "ev_rentree", 1, True, "adv_rentree"),
    (date(2026, 11, 1), "ev_revolution", 1, False, "adv_holiday"),
    (date(2027, 1, 1), "ev_new_year", 1, False, "adv_new_year"),
    (date(2027, 1, 12), "ev_yennayer", 1, False, "adv_yennayer"),
    (date(2027, 2, 8), "ev_ramadan", 1, True, "ramadan"),
    (date(2027, 3, 10), "ev_aid_fitr", 2, True, "adv_aid"),
    (date(2027, 5, 1), "ev_labour", 1, False, "adv_holiday"),
    (date(2027, 5, 17), "ev_aid_adha", 2, True, "adv_aid"),
    (date(2027, 6, 6), "ev_muharram", 1, True, "adv_holiday"),
    (date(2027, 6, 15), "ev_achoura", 1, True, "adv_holiday"),
    (date(2027, 7, 5), "ev_independence", 1, False, "adv_holiday"),
    (date(2027, 8, 15), "ev_mawlid", 1, True, "adv_holiday"),
    (date(2027, 9, 19), "ev_rentree", 1, True, "adv_rentree"),
    (date(2027, 11, 1), "ev_revolution", 1, False, "adv_holiday"),
]
FOOD = {"Food & Dining", "Groceries & Supermarkets"}


def days_of(ev: tuple) -> list[date]:
    d0, _, n, _, _ = ev
    return [d0 + pd.Timedelta(days=i).to_pytimedelta() for i in range(n)]


def in_window(a: pd.Timestamp, b: pd.Timestamp) -> list[tuple]:
    """Événements fériés tombant dans [a, b] (hors rentrée et début de Ramadan, qui ne ferment pas les commerces)."""
    out = []
    for ev in EVENTS:
        if ev[1] in ("ev_rentree", "ev_ramadan"):
            continue
        if any(a.date() <= d <= b.date() for d in days_of(ev)):
            out.append(ev)
    return out


def _advice(kind: str, category: str, lang: str) -> str:
    if kind == "ramadan":
        return tr(lang, "adv_ramadan_food" if category in FOOD else "adv_ramadan_other")
    return tr(lang, kind)


def _measured(df: pd.DataFrame, key: str, before: date, lang: str) -> str | None:
    """Effet observé chez ce commerçant la dernière fois que l'événement a eu lieu (si l'historique le couvre)."""
    past = [ev for ev in EVENTS if ev[1] == key and ev[0] < before]
    if not past or df.empty:
        return None
    ev = past[-1]
    first = pd.Timestamp(ev[0])
    start = first - pd.Timedelta(weeks=8)
    if df.transaction_date.min() > start:
        return None
    daily = daily_accepted(df, start, first + pd.Timedelta(days=ev[2] - 1))
    if daily.empty:
        return None
    effects = []
    for d in days_of(ev):
        ts = pd.Timestamp(d)
        ref = daily[[ts - pd.Timedelta(weeks=w) for w in range(1, 9) if ts - pd.Timedelta(weeks=w) in daily.index]]
        if len(ref) >= 4 and ref.median() > 0 and ts in daily.index:
            effects.append(daily[ts] / ref.median() - 1)
    if not effects:
        return None
    change = sum(effects) / len(effects)
    signed = ("+" if change > 0 else "−") + pct(abs(change), lang)
    return tr(lang, "cal_measured", date=dmy(first), pct=signed)


def upcoming(df: pd.DataFrame, as_of: pd.Timestamp, category: str, lang: str, n: int = 4) -> list[dict]:
    today = as_of.date()
    out = []
    for ev in EVENTS:
        d0, key, length, approx, kind = ev
        end = days_of(ev)[-1]
        if end < today:
            continue
        out.append({
            "cle": key, "nom": tr(lang, key), "date": d0.isoformat(), "jours": length, "approximative": approx,
            "dans_jours": max((d0 - today).days, 0), "conseil": _advice(kind, category, lang),
            "observe": _measured(df, key, d0, lang),
        })
        if len(out) >= n:
            break
    return out
