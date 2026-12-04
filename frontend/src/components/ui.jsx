import { Fragment, useEffect } from 'react'
import { LoaderCircle, X } from 'lucide-react'
import { translate, useLang, useT } from '../i18n'
import { useTheme } from '../theme'
import { signedPct, signedPts } from '../format'

export function Panel({ title, subtitle, actions, children, className = '', ...rest }) {
  return (
    <section className={`panel ${className}`} {...rest}>
      {(title || actions) && (
        <div className="panel-head">
          <div>
            {title && <h2>{title}</h2>}
            {subtitle && <p>{subtitle}</p>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  )
}

export function PageHead({ title, text, children }) {
  return (
    <header className="page-head">
      <div>
        <h1>{title}</h1>
        {text && <p>{text}</p>}
      </div>
      {children}
    </header>
  )
}

/** Variation colorée selon le sens ET selon que la hausse est souhaitable. */
export function Delta({ value, rate = false, goodWhen = 'up' }) {
  if (value == null || Number.isNaN(value)) return <span className="muted">—</span>
  const dir = value > 0 ? 'up' : value < 0 ? 'down' : null
  const good = dir && dir === goodWhen
  const cls = dir && goodWhen !== 'neutral' ? `delta-${dir}-${good ? 'good' : 'bad'}` : ''
  return <span className={`num ${cls}`}>{rate ? signedPts(value) : signedPct(value)}</span>
}

export function StatTile({ label, value, delta, rate, goodWhen = 'up', hasPrev = true, icon: Icon }) {
  const t = useT()
  return (
    <div className="stat">
      <div className="label">{label}</div>
      {Icon && <span className="kpi-icon"><Icon size={19} aria-hidden="true" /></span>}
      <div className="value num">{value}</div>
      <div className="delta">
        {hasPrev
          ? <><Delta value={delta} rate={rate} goodWhen={goodWhen} /> <span className="muted">{t('common.vsPrev')}</span></>
          : <span className="muted">{t('common.noPrev')}</span>}
      </div>
    </div>
  )
}

export function StatusBadge({ status, label }) {
  const { status: style } = useTheme()
  const s = style(status)
  if (!s) return label || status
  const Icon = s.icon
  return (
    <span className="badge" style={{ color: s.ink }}>
      <Icon size={15} color={s.color} aria-hidden="true" />
      {label || status}
    </span>
  )
}

export function ChannelTag({ channel, label }) {
  const { channel: color } = useTheme()
  return (
    <span className="channel">
      <i className="swatch" style={{ background: color(channel) }} aria-hidden="true" />
      {label || channel}
    </span>
  )
}

export function Meter({ value, done, label }) {
  const w = Math.max(0, Math.min(1, value || 0)) * 100
  return (
    <div className={`meter ${done ? 'is-done' : ''}`} role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(w)}>
      <div style={{ width: `${w}%` }} />
    </div>
  )
}

export function ReceiptRow({ label, value, total }) {
  return (
    <div className={`receipt-row ${total ? 'total' : ''}`}>
      <span>{label}</span>
      <span className="dots" aria-hidden="true" />
      <span className="v">{value}</span>
    </div>
  )
}

export function Loading({ text }) {
  const t = useT()
  return (
    <div className="loading" role="status">
      <LoaderCircle size={18} style={{ verticalAlign: '-3px', marginInlineEnd: 8 }} aria-hidden="true" />
      {text || t('common.loading')}
    </div>
  )
}

export function ErrorBox({ error }) {
  if (!error) return null
  return <div className="error-box" role="alert">{error.message || String(error)}</div>
}

export function Empty({ title, text, action }) {
  return (
    <div className="panel empty">
      <h2>{title}</h2>
      {text && <p>{text}</p>}
      {action}
    </div>
  )
}

/** Fenêtre de dialogue : fermeture par Échap, par le fond ou par le bouton. */
export function Modal({ title, onClose, children, actions, labelledBy = 'modal-title' }) {
  const t = useT()
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose?.() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby={labelledBy} onClick={(e) => e.stopPropagation()}>
        <div className="drawer-head" style={{ marginBottom: 6 }}>
          <h2 id={labelledBy} style={{ marginBottom: 0 }}>{title}</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label={t('common.close')}><X size={18} aria-hidden="true" /></button>
        </div>
        {children}
        {actions && <div className="modal-actions">{actions}</div>}
      </div>
    </div>
  )
}

/** Texte traduit dont certaines valeurs sont des éléments (gras, liens…) : <Trans k="cle" vars={{ montant: <strong>…</strong> }} /> */
export function Trans({ k, vars = {} }) {
  const { lang } = useLang()
  const parts = translate(lang, k).split(/\{(\w+)\}/)
  return <>{parts.map((p, i) => (i % 2 ? <Fragment key={i}>{vars[p] ?? `{${p}}`}</Fragment> : p))}</>
}
