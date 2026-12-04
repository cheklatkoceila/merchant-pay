import { useEffect, useState } from 'react'
import { AlertTriangle, ShieldCheck, ShieldQuestion, ShieldX, TrendingUp } from 'lucide-react'
import { useLang } from '../i18n'
import { da, daysLabel, num, pct, signedPct, signedPts } from '../format'

/* Éléments partagés du module « Merchant Pay Crédit » : cadran du score, formats des indicateurs, listes
   d'explications (leviers, atouts, points de vigilance) et pastilles d'avis. Utilisés par la page du commerçant,
   le dossier imprimable et l'espace administrateur. */

/** Tranches du score (mêmes seuils que le serveur) et couleurs, sur fond sombre (bandeau) ou clair (panneau). */
export const BANDS = [
  { key: 'defavorable', from: 0, to: 40 },
  { key: 'a_etudier', from: 40, to: 60 },
  { key: 'favorable', from: 60, to: 80 },
  { key: 'tres_favorable', from: 80, to: 100 },
]
const BAND_TONE = {
  dark: { defavorable: '#ff8a8a', a_etudier: '#f5b83d', favorable: '#7be3a8', tres_favorable: '#4cd24c' },
  light: { defavorable: '#d03b3b', a_etudier: '#e0a100', favorable: '#19a67e', tres_favorable: '#0ca30c' },
}
BAND_TONE.print = BAND_TONE.light
export const bandOf = (score) => (score >= 80 ? 'tres_favorable' : score >= 60 ? 'favorable' : score >= 40 ? 'a_etudier' : 'defavorable')

const reducedMotion = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

/** Cadran en demi-cercle : les quatre tranches en liseré, l'aiguille de 0 au score, le seuil d'accord à 50. */
export function CreditDial({ score, size = 240, tone = 'dark', caption, animate = true, unit = 'score' }) {
  const { t } = useLang()
  const [shown, setShown] = useState(animate && !reducedMotion() ? 0 : score ?? 0)
  useEffect(() => {
    if (!animate || reducedMotion()) { setShown(score ?? 0); return undefined }
    const id = requestAnimationFrame(() => setShown(score ?? 0))
    return () => cancelAnimationFrame(id)
  }, [score, animate])
  const colors = BAND_TONE[tone]
  const cx = 100
  const cy = 100
  const r = 80
  const R = r + 13
  const at = (v, rad) => {
    const a = Math.PI * (1 - v / 100)
    return [cx + rad * Math.cos(a), cy - rad * Math.sin(a)]
  }
  const arc = (from, to, rad) => {
    const [x1, y1] = at(from, rad)
    const [x2, y2] = at(to, rad)
    return `M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${rad} ${rad} 0 0 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`
  }
  const band = score == null ? null : bandOf(score)
  const color = band ? colors[band] : 'currentColor'
  const [tx1, ty1] = at(50, r - 12)
  const [tx2, ty2] = at(50, r + 9)
  const label = score == null ? t('cr.dialNone')
    : unit === 'pct' ? t('calc.dialAria', { n: score, band: t(`cr.band.${band}`) }) : t('cr.dialAria', { n: score, band: t(`cr.band.${band}`) })
  return (
    <figure className={`credit-dial tone-${tone}`} style={{ width: size }}>
      <svg viewBox="0 0 200 124" role="img" aria-label={label}>
        {BANDS.map((b) => (
          <path key={b.key} d={arc(b.from + (b.from ? 0.8 : 0), b.to - (b.to < 100 ? 0.8 : 0), R)} fill="none"
            stroke={colors[b.key]} strokeWidth={4} strokeLinecap="butt" opacity={band === b.key ? 1 : 0.42} />
        ))}
        <path d={arc(0, 100, r)} fill="none" className="dial-track" strokeWidth={15} strokeLinecap="round" />
        {score != null && (
          <path d={arc(0, 100, r)} fill="none" stroke={color} strokeWidth={15} strokeLinecap="round"
            pathLength={100} strokeDasharray="100 200" strokeDashoffset={100 - Math.max(0.5, shown)} className="dial-value" />
        )}
        <line x1={tx1} y1={ty1} x2={tx2} y2={ty2} className="dial-tick" strokeWidth={2} />
        <text x={cx - r} y={cy + 20} textAnchor="middle" className="dial-scale">0</text>
        <text x={cx + r} y={cy + 20} textAnchor="middle" className="dial-scale">100</text>
        <text x={cx} y={cy - 12} textAnchor="middle" className="dial-num">{score == null ? '—' : score}{unit === 'pct' && score != null && <tspan className="dial-pct" dx="2">%</tspan>}</text>
        <text x={cx} y={cy + 9} textAnchor="middle" className="dial-out">{unit === 'pct' ? t('calc.dialOut') : t('cr.outOf')}</text>
      </svg>
      {caption && <figcaption style={{ color: tone === 'dark' ? color : undefined }}>{caption}</figcaption>}
    </figure>
  )
}

/** Valeur lisible d'un indicateur, dans l'unité où le commerçant la comprend. */
export function fmtIndicator(key, v, t) {
  if (v == null || Number.isNaN(v)) return '—'
  switch (key) {
    case 'ca_mensuel_rel': case 'panier_rel': return da(v)
    case 'jours_actifs_rel': case 'actifs_30j_rel': return t('cr.unit.daysMonth', { n: num(v, v >= 29.95 || Number.isInteger(v) ? 0 : 1) })
    case 'tendance_30j': return signedPct(v)
    case 'tendance': return t('cr.unit.perWeek', { v: signedPct(v, 1) })
    case 'evolution_rejets': return signedPts(v)
    case 'inactivite_max': case 'anciennete': return daysLabel(Math.round(v))
    case 'concentration_pic': return t('cr.unit.times', { n: num(v, 1) })
    case 'diversite_canaux': return t('cr.unit.channels', { n: num(v, 1) })
    default: return pct(v, 1)
  }
}

const KIND = {
  lever: { icon: TrendingUp, cls: 'is-lever' },
  strength: { icon: ShieldCheck, cls: 'is-strength' },
  watch: { icon: AlertTriangle, cls: 'is-watch' },
}

/** Liste d'explications : nom de l'indicateur, points en jeu (barre proportionnelle), votre valeur et le repère. */
export function ExplainList({ items, kind = 'lever', tips = false }) {
  const { t } = useLang()
  const { icon: Icon, cls } = KIND[kind]
  const max = Math.max(1, ...items.map((x) => x.points || 0))
  return (
    <ul className={`explain-list ${cls}`}>
      {items.map((x) => (
        <li key={x.indicateur}>
          <span className="ex-ic" aria-hidden="true"><Icon size={16} /></span>
          <div className="ex-body">
            <div className="ex-top">
              <strong>{t(`cr.f.${x.indicateur}`)}</strong>
              {x.points != null && <span className="ex-pts num">{kind === 'lever' ? t('cr.pts', { n: x.points }) : t('cr.ptsAt', { n: x.points })}</span>}
            </div>
            {x.points != null && <span className="ex-bar" aria-hidden="true"><i style={{ width: `${(x.points / max) * 100}%` }} /></span>}
            <div className="ex-vals">
              <span>{t('cr.you', { v: fmtIndicator(x.indicateur, x.valeur, t) })}</span>
              <span>{t(kind === 'strength' ? 'cr.refLow' : 'cr.ref', { v: fmtIndicator(x.indicateur, x.repere, t) })}</span>
            </div>
            {tips && kind !== 'strength' && <p className="ex-tip">{t(`cr.tip.${x.indicateur}`)}</p>}
          </div>
        </li>
      ))}
    </ul>
  )
}

const AVIS_ICON = { favorable: ShieldCheck, defavorable: ShieldX, verification: ShieldQuestion }

/** Pastille de l'avis du modèle (favorable, défavorable, à vérifier), avec une icône : jamais la couleur seule. */
export function AvisPill({ avis, statut, score }) {
  const { t } = useLang()
  if (score == null || statut === 'insuffisant') return <span className="avis-pill is-none">{t('cr.fs.historique_insuffisant')}</span>
  const Icon = AVIS_ICON[avis] || ShieldQuestion
  return (
    <span className={`avis-pill is-${avis}`}>
      <Icon size={14} aria-hidden="true" /> {t(`cr.avisShort.${avis}`)}
    </span>
  )
}

/** Garde-fous déclenchés, en étiquettes courtes (espace administrateur) ou en phrases (page du commerçant). */
export function FlagList({ alertes, long = false }) {
  const { t } = useLang()
  if (!alertes?.length) return long ? null : <span className="muted">—</span>
  if (long) return <ul className="flag-list">{alertes.map((a) => <li key={a}>{t(`cr.flag.${a}`)}</li>)}</ul>
  return <span className="flag-tags">{alertes.map((a) => <span key={a} className={`flag-tag f-${a}`}>{t(`cr.fs.${a}`)}</span>)}</span>
}
