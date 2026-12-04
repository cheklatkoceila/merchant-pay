import { Link } from 'react-router-dom'
import { CalendarDays, Search, Wrench } from 'lucide-react'
import { useApi } from '../api'
import { useT } from '../i18n'
import AlertItem from '../components/AlertItem'
import SettingsForm, { ALERT_FIELDS } from '../components/SettingsForm'
import { ErrorBox, Loading, PageHead, Panel } from '../components/ui'
import { date, dateTime, daysLabel, pct } from '../format'

/** Pourquoi les refus augmentent : causes probables classées, action à mener et montant récupérable. */
function Diagnostic({ d }) {
  const t = useT()
  if (!d || !d.refus) return null
  const real = d.causes.filter((c) => c.cause !== 'aucune')
  return (
    <Panel title={t('diag.title')} subtitle={t('diag.sub', { n: d.refus, taux: pct(d.taux, 1), ref: d.taux_reference == null ? '—' : pct(d.taux_reference, 1) })}>
      <ol className="diag-list">
        {d.causes.map((c, i) => (
          <li key={c.cause + i} className={c.cause === 'aucune' ? 'none' : ''}>
            <span className="diag-rank" aria-hidden="true">{c.cause === 'aucune' ? <Search size={15} /> : i + 1}</span>
            <div>
              <strong>{c.message}</strong>
              <p><Wrench size={14} aria-hidden="true" /> {c.action}</p>
              {c.cause === 'caisse' && c.valeurs?.caisse_id && (
                <Link className="small strong-link" to={`/transactions?caisse=${encodeURIComponent(c.valeurs.caisse_id)}&statut=Declined`}>{t('diag.seeTill')}</Link>
              )}
            </div>
          </li>
        ))}
      </ol>
      {d.recuperation && real.length > 0 && <p className="diag-recovery">{d.recuperation}</p>}
    </Panel>
  )
}

/** Fêtes et événements à venir : l'effet attendu sur l'activité et quoi préparer. */
function Calendrier({ events }) {
  const t = useT()
  if (!events?.length) return null
  return (
    <Panel title={t('cal.title')} subtitle={t('cal.sub')}>
      <ul className="cal-list">
        {events.map((e) => (
          <li key={e.cle + e.date}>
            <span className="cal-date" aria-hidden="true"><CalendarDays size={16} /><b>{date(e.date).slice(0, 5)}</b></span>
            <div>
              <strong>{e.nom}</strong>
              <span className="small muted">
                {e.dans_jours === 0 ? t('cal.now') : t('cal.inDays', { jours: daysLabel(e.dans_jours) })}
                {e.jours > 1 ? ` · ${t('cal.duration', { jours: daysLabel(e.jours) })}` : ''}{e.approximative ? ` · ${t('cal.approx')}` : ''}
              </span>
              <p>{e.conseil}</p>
              {e.observe && <p className="small muted">{e.observe}</p>}
            </div>
          </li>
        ))}
      </ul>
    </Panel>
  )
}

export default function Alertes() {
  const t = useT()
  const { data, loading, error } = useApi('/alertes')
  const current = data?.alertes.filter((a) => a.en_cours) || []
  const past = data?.alertes.filter((a) => !a.en_cours) || []
  return (
    <>
      <PageHead title={t('al.title')} text={t('al.text')} />
      <ErrorBox error={error} />
      {!data ? <Loading /> : (
        <div className={`grid grid-main-side ${loading ? 'is-refreshing' : ''}`}>
          <div className="stack">
            <Panel title={t('al.current')} subtitle={t('al.computedAt', { date: dateTime(data.date_reference) })}
              actions={(
                <div className="summary-chips">
                  {Object.entries(data.resume).filter(([, n]) => n > 0).map(([lvl, n]) => (
                    <span key={lvl} className={`level ${lvl}`}>{n} × {t(`level.${lvl}`)}</span>
                  ))}
                </div>
              )}>
              {current.length === 0
                ? <p className="muted">{t('al.none')}</p>
                : <div className="alert-list">{current.map((a) => <AlertItem key={a.id} alert={a} />)}</div>}
            </Panel>
            <Panel title={t('al.history')} subtitle={t('al.historySub')}>
              {past.length === 0
                ? <p className="muted">{t('al.historyNone')}</p>
                : <div className="alert-list">{past.map((a) => <AlertItem key={a.id} alert={a} />)}</div>}
            </Panel>
          </div>
          <div className="stack">
            <Diagnostic d={data.diagnostic_rejets} />
            <Panel title={t('al.recos')} subtitle={t('al.recosSub')}>
              {data.recommandations.map((r) => (
                <div className="reco" key={r.id}>
                  <h3>{r.titre}</h3>
                  <p>{r.message}</p>
                  <p className="why">{t('al.why', { v: r.pourquoi })}</p>
                </div>
              ))}
            </Panel>
            <Calendrier events={data.calendrier} />
            <Panel title={t('al.thresholds')} className="narrow">
              <SettingsForm fields={ALERT_FIELDS} submitLabel={t('al.saveThresholds')} />
            </Panel>
          </div>
        </div>
      )}
    </>
  )
}
