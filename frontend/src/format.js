import { getLang } from './i18n'

/* Formats selon la langue : fr « 1 234 567 DA », en « 1,234,567 DZD », ar « 1.234.567 دج » (chiffres latins). */
const LOCALE = { fr: 'fr-FR', en: 'en-US', ar: 'ar-DZ' }
const CURRENCY = { fr: 'DA', en: 'DZD', ar: 'دج' }
const MINUS = '−'
const cache = {}
const nf = (opts) => {
  const lang = getLang()
  const key = lang + JSON.stringify(opts)
  if (!cache[key]) cache[key] = new Intl.NumberFormat(LOCALE[lang] || 'fr-FR', opts)
  return cache[key]
}

export const currency = () => CURRENCY[getLang()] || 'DA'
export const num = (v, d = 0) => nf({ minimumFractionDigits: d, maximumFractionDigits: d }).format(v ?? 0)
export const da = (v) => `${num(Math.round(v ?? 0))} ${currency()}`
export const daCompact = (v) => `${nf({ notation: 'compact', maximumFractionDigits: 1 }).format(v ?? 0)} ${currency()}`
// Graduations d'axe courtes (en arabe : format court latin pour rester lisible dans les graphiques)
export const axisCompact = (v) => (getLang() === 'ar'
  ? new Intl.NumberFormat('fr-FR', { notation: 'compact', maximumFractionDigits: 1 }).format(v ?? 0)
  : nf({ notation: 'compact', maximumFractionDigits: 1 }).format(v ?? 0))

const pctText = (value) => (getLang() === 'en' ? `${value}%` : `${value}\u00a0%`)
export const pct = (v, d = 0) => (v == null ? '—' : pctText(num(v * 100, d)))
const sign = (v) => (v > 0 ? '+' : v < 0 ? MINUS : '')
export const signedPct = (v, d = 0) => (v == null ? '—' : `${sign(v)}${pctText(num(Math.abs(v * 100), d))}`)
export const signedPts = (v, d = 1) => {
  if (v == null) return '—'
  const unit = { fr: 'pt', en: 'pt', ar: 'نقطة' }[getLang()] || 'pt'
  return `${sign(v)}${num(Math.abs(v * 100), d)} ${unit}`
}
export const signedDa = (v) => `${sign(v)}${num(Math.abs(Math.round(v ?? 0)))} ${currency()}`
export const signedNum = (v, d = 0) => `${sign(v)}${num(Math.abs(v ?? 0), d)}`

export function daysLabel(n) {
  const lang = getLang()
  if (lang === 'en') return n === 1 ? '1 day' : `${n} days`
  if (lang === 'ar') {
    if (n === 1) return 'يوم واحد'
    if (n === 2) return 'يومين'
    return n >= 3 && n <= 10 ? `${n} أيام` : `${n} يومًا`
  }
  return n === 1 ? '1 jour' : `${n} jours`
}

export function monthsLabel(n) {
  const lang = getLang()
  if (lang === 'en') return n === 1 ? '1 month' : `${n} months`
  if (lang === 'ar') {
    if (n === 1) return 'شهر واحد'
    if (n === 2) return 'شهرين'
    return n >= 3 && n <= 10 ? `${n} أشهر` : `${n} شهرًا`
  }
  return `${n} mois`
}

// Dates ISO (« 2026-11-22 » ou « 2026-11-22 23:56:00 ») lues sans conversion de fuseau
const parts = (iso) => {
  const [d, t = '00:00:00'] = String(iso).replace('T', ' ').split(' ')
  const [y, m, day] = d.split('-').map(Number)
  const [h, mi] = t.split(':').map(Number)
  return { y, m, day, h, mi }
}
const pad = (n) => String(n).padStart(2, '0')
const MONTHS = {
  fr: ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
  ar: ['جانفي', 'فيفري', 'مارس', 'أفريل', 'ماي', 'جوان', 'جويلية', 'أوت', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'],
}
const WEEKDAYS = {
  fr: ['dimanche', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi'],
  en: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
  ar: ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'],
}
const AT = { fr: 'à', en: 'at', ar: 'على الساعة' }

export const date = (iso) => { const p = parts(iso); return `${pad(p.day)}/${pad(p.m)}/${p.y}` }
export const dateShort = (iso) => { const p = parts(iso); return `${pad(p.day)}/${pad(p.m)}` }
export const time = (iso) => { const p = parts(iso); return `${pad(p.h)}:${pad(p.mi)}` }
export const dateTime = (iso) => `${date(iso)} ${AT[getLang()] || 'à'} ${time(iso)}`
export const dateLong = (iso) => {
  const p = parts(iso)
  const lang = getLang()
  const wd = new Date(Date.UTC(p.y, p.m - 1, p.day)).getUTCDay()
  return `${(WEEKDAYS[lang] || WEEKDAYS.fr)[wd]} ${p.day} ${(MONTHS[lang] || MONTHS.fr)[p.m - 1]} ${p.y}`
}
export const isoDay = (iso) => String(iso).slice(0, 10)
export const addDays = (iso, n) => {
  const p = parts(iso)
  return new Date(Date.UTC(p.y, p.m - 1, p.day + n)).toISOString().slice(0, 10)
}
export const monthStart = (iso) => `${isoDay(iso).slice(0, 8)}01`

/** Assemble des morceaux de texte avec la virgule de la langue (، en arabe). Les morceaux vides sont ignorés. */
export const listSep = () => (getLang() === 'ar' ? '، ' : ', ')
export const joinParts = (...parts) => parts.filter((x) => x !== null && x !== undefined && x !== '').join(listSep())

const MONTHS_SHORT = {
  fr: ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
  ar: ['جانفي', 'فيفري', 'مارس', 'أفريل', 'ماي', 'جوان', 'جويلية', 'أوت', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'],
}
/** « 2026-12 » -> « déc. 26 » (axe des graphiques mensuels) */
export const monthShort = (ym) => {
  const [y, m] = String(ym).split('-').map(Number)
  return `${(MONTHS_SHORT[getLang()] || MONTHS_SHORT.fr)[m - 1]} ${String(y).slice(2)}`
}
