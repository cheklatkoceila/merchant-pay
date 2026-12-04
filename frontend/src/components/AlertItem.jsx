import { Activity, Clock, Landmark, ShieldAlert, Target, TrendingDown, TrendingUp, Trophy } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useT } from '../i18n'
import { date } from '../format'

export const ICONS = {
  tresorerie: Landmark,
  baisse_activite: TrendingDown,
  hausse_activite: TrendingUp,
  hausse_rejets: ShieldAlert,
  inactivite: Clock,
  objectif_atteint: Trophy,
  objectif_en_danger: Target,
  anomalie: Activity,
}
const ACTIONS = { transactions: 'al.seeTx', encaissements: 'al.seeColl', simulateur: 'al.openSim' }

export function linkTo(lien) {
  if (!lien) return null
  const page = { transactions: '/transactions', encaissements: '/encaissements', simulateur: '/simulateur' }[lien.page]
  if (!page) return null
  const qs = new URLSearchParams(lien.filtres || {}).toString()
  return qs ? `${page}?${qs}` : page
}

export default function AlertItem({ alert, compact = false }) {
  const t = useT()
  const navigate = useNavigate()
  const Icon = ICONS[alert.type] || Activity
  const href = linkTo(alert.lien)
  return (
    <article className="alert-item">
      <span className={`alert-icon ${alert.niveau}`}><Icon size={17} aria-hidden="true" /></span>
      <div>
        <h3>
          {alert.titre}
          <span className={`level ${alert.niveau}`}>{t(`level.${alert.niveau}`)}</span>
          {!compact && <span className="when">{alert.en_cours ? t('common.ongoing') : t('common.onDate', { date: date(alert.date) })}</span>}
        </h3>
        <p>{alert.message}</p>
        {alert.detail && !compact && <p className="detail">{alert.detail}</p>}
        {href && !compact && (
          <div className="actions">
            <button className="btn btn-small" onClick={() => navigate(href)}>{t(ACTIONS[alert.lien.page])}</button>
          </div>
        )}
      </div>
    </article>
  )
}
