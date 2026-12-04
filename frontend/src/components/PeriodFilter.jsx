import { useMemo, useState } from 'react'
import { useT } from '../i18n'
import { addDays, isoDay, monthStart } from '../format'

const PRESETS = [
  { id: '7', key: 'period.7' },
  { id: '30', key: 'period.30' },
  { id: '90', key: 'period.90' },
  { id: 'mois', key: 'period.month' },
  { id: 'tout', key: 'period.all' },
  { id: 'perso', key: 'period.custom' },
]

/** Période relative à la date de référence des données (« aujourd'hui » pour l'application). */
export function usePeriod(asOf, initial = '30', firstDate = null) {
  const today = isoDay(asOf || new Date().toISOString())
  const [preset, setPreset] = useState(initial)
  const [custom, setCustom] = useState({ debut: addDays(today, -29), fin: today })
  const params = useMemo(() => {
    if (preset === 'perso') return { date_debut: custom.debut, date_fin: custom.fin }
    if (preset === 'mois') return { date_debut: monthStart(today), date_fin: today }
    if (preset === 'tout') return { date_debut: firstDate ? isoDay(firstDate) : addDays(today, -364), date_fin: today }
    return { date_debut: addDays(today, -(Number(preset) - 1)), date_fin: today }
  }, [preset, custom, today, firstDate])
  return { preset, setPreset, custom, setCustom, params, today }
}

export function PeriodFilter({ period, children }) {
  const t = useT()
  const { preset, setPreset, custom, setCustom, today } = period
  return (
    <div className="filters">
      <div className="segmented" role="group" aria-label={t('period.label')}>
        {PRESETS.map((p) => (
          <button key={p.id} type="button" aria-pressed={preset === p.id} onClick={() => setPreset(p.id)}>{t(p.key)}</button>
        ))}
      </div>
      {preset === 'perso' && (
        <span className="date-pair">
          <label className="sr-only" htmlFor="pf-debut">{t('period.from')}</label>
          <input id="pf-debut" className="input" type="date" value={custom.debut} max={custom.fin}
            onChange={(e) => e.target.value && setCustom((c) => ({ ...c, debut: e.target.value }))} />
          <span className="muted">{t('period.to')}</span>
          <label className="sr-only" htmlFor="pf-fin">{t('period.to')}</label>
          <input id="pf-fin" className="input" type="date" value={custom.fin} min={custom.debut} max={today}
            onChange={(e) => e.target.value && setCustom((c) => ({ ...c, fin: e.target.value }))} />
        </span>
      )}
      {children}
    </div>
  )
}
