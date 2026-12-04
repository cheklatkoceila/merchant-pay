import { useId } from 'react'
import { Link } from 'react-router-dom'
import { useT } from '../i18n'

/** Logo Merchant Pay : l'étoile à huit branches du zellige (deux carrés entrelacés : le commerçant et le paiement),
 *  traversée d'une courbe qui monte en dessinant un M, et une pièce d'or au sommet. */
export function Logo({ size = 36, className = 'logo' }) {
  const id = useId().replace(/:/g, '')
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#2bc493" />
          <stop offset="1" stopColor="#0b5d45" />
        </linearGradient>
      </defs>
      <g transform="translate(32 32)">
        <rect x="-20" y="-20" width="40" height="40" rx="8" fill={`url(#g${id})`} />
        <rect x="-20" y="-20" width="40" height="40" rx="8" fill={`url(#g${id})`} transform="rotate(45)" />
        <path d="M-13 9 L-7 -4 L-1 5 L6 -9 L11 -9" fill="none" stroke="#fff" strokeWidth="4.4" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="13.5" cy="-9" r="4" fill="#f5b83d" stroke="#0b5d45" strokeWidth="1.2" />
      </g>
    </svg>
  )
}

/** Les trois mots du slogan (« Encaissez. Comprenez. Décidez. »), chacun dans sa couleur. */
export function SloganWords({ className = 'slogan' }) {
  const t = useT()
  const words = t('app.slogan').split(/(?<=[.!؟])\s+/)
  return (
    <span className={className}>
      {words.map((w, i) => (
        <span key={w} className={`w${i}`}>{w}{i < words.length - 1 ? ' ' : ''}</span>
      ))}
    </span>
  )
}

/** Logo + nom + slogan. large : version de l'en-tête de l'accueil et du pied de page (logo et texte plus grands). */
export function Brand({ to = '/', slogan = true, size = 38, large = false }) {
  return (
    <Link to={to} className={`brand ${large ? 'brand-lg' : ''}`}>
      <Logo size={size} />
      <span className="brand-text">
        <span className="wordmark">Merchant <span>Pay</span></span>
        {slogan && <SloganWords />}
      </span>
    </Link>
  )
}

/** Anneau de progression (objectif du mois, score de santé). value entre 0 et 1. */
export function Ring({ value, size = 96, stroke = 9, color = '#f5b83d', track = 'rgba(255,255,255,0.16)', children, label }) {
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const v = Math.max(0, Math.min(1, value || 0))
  return (
    <div className="ring" style={{ width: size, height: size }} role="img" aria-label={label}>
      <svg width={size} height={size}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={track} strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={`${c * v} ${c}`} />
      </svg>
      <div className="ring-label">{children}</div>
    </div>
  )
}

export const BAND_COLOR = { excellent: '#0ca30c', bon: '#2bc493', surveiller: '#f5b83d', fragile: '#ff6b6b', sans_donnees: '#9aa8a2' }
