import { Link } from 'react-router-dom'
import { useApi } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import { Sparkline } from '../components/charts'
import { PeriodFilter, usePeriod } from '../components/PeriodFilter'
import { Delta, ErrorBox, Loading, Meter, PageHead } from '../components/ui'
import { da, date, num, pct } from '../format'

/* Indicateurs de gestion : chaque indicateur a sa carte (valeur, variation, tendance, définition, formule),
   regroupés en quatre chapitres. */

const fmt = (unite, v) => (v == null ? '—' : unite === 'da' ? da(v) : unite === 'nb' ? num(v) : pct(v, 1))
const GOOD = { haut: 'up', bas: 'down', neutre: 'neutral' }

function Indicator({ it, weeks, hasPrev }) {
  const t = useT()
  const name = t(`ind.${it.cle}.name`)
  const points = weeks.map(({ i, semaine }) => ({ semaine, v: it.serie[i] })).filter((p) => p.v != null)
  const isGoal = ['progression_objectif', 'projection_fin_mois', 'probabilite_objectif', 'necessaire_par_jour'].includes(it.cle)

  let value = fmt(it.unite, it.valeur)
  let sub = null
  if (it.cle === 'canal_principal') {
    value = it.canal_libelle || '—'
    sub = t('ind.shareOfTx', { pct: pct(it.valeur, 1) })
  } else if (it.cle === 'progression_objectif') {
    sub = it.atteint_le ? t('ind.reachedOn', { date: date(it.atteint_le) }) : t('ind.goal', { v: da(it.objectif) })
  } else if (it.cle === 'projection_fin_mois') {
    sub = t('ind.range', { bas: da(it.bas), haut: da(it.haut) })
  } else if (it.cle === 'necessaire_par_jour') {
    if (!it.valeur) value = t('ind.goalReachedValue')
    sub = t('ind.currentPace', { v: da(it.rythme_actuel) })
  }

  return (
    <article className="ind" aria-labelledby={`ind-${it.cle}`}>
      <h3 id={`ind-${it.cle}`}>{name}</h3>
      <div className="ind-value num">{value}</div>
      {it.cle === 'progression_objectif' && <Meter value={it.valeur} done={Boolean(it.atteint_le)} label={name} />}
      {sub && <div className="ind-sub">{sub}</div>}
      {!isGoal && (
        <div className="ind-sub">
          {hasPrev && it.precedent != null
            ? <>
                <Delta value={it.unite === 'pct' ? it.ecart : it.variation_pct} rate={it.unite === 'pct'} goodWhen={GOOD[it.meilleur_si]} />
                {' '}{t('ind.prev', { v: it.cle === 'canal_principal' ? pct(it.precedent, 1) : fmt(it.unite, it.precedent) })}
              </>
            : t('common.noPrev')}
        </div>
      )}
      {points.length >= 2 && (
        <div>
          <div className="ind-sub">{t('ind.trend')}</div>
          <Sparkline points={points} format={(v) => fmt(it.unite, v)} label={`${name} : ${t('ind.trend')}`} />
        </div>
      )}
      <p className="ind-def">{t(`ind.${it.cle}.def`)}</p>
      <div className="ind-formula"><b>{t('ind.formula')}</b>{t(`ind.${it.cle}.formula`)}</div>
      {it.meilleur_si !== 'neutre' && (
        <div className="ind-foot"><span>{it.meilleur_si === 'haut' ? t('ind.betterUp') : t('ind.betterDown')}</span></div>
      )}
    </article>
  )
}

export default function Indicateurs() {
  const t = useT()
  const { merchant } = useAuth()
  const period = usePeriod(merchant?.date_reference, '30', merchant?.statistiques?.premiere)
  const { data: d, loading, error } = useApi('/indicateurs', period.params)
  const weeks = d ? d.semaines.map((semaine, i) => ({ semaine, i })).filter(({ i }) => d.jours_semaines?.[i] === 7) : []
  const hasPrev = Boolean(d?.periode_precedente)

  return (
    <>
      <PageHead title={t('ind.title')} text={t('ind.text')} />
      <PeriodFilter period={period} />
      <ErrorBox error={error} />
      {!d ? <Loading /> : (
        <div className={loading ? 'is-refreshing' : ''}>
          <nav className="chapter-nav" aria-label={t('ind.jump')}>
            {d.chapitres.map((c) => <a key={c.cle} href={`#ch-${c.cle}`}>{t(`ind.ch.${c.cle}`)}</a>)}
          </nav>
          {weeks.length < 2 && <p className="small muted" style={{ marginBottom: 8 }}>{t('ind.noTrend')}</p>}
          {d.chapitres.map((c) => (
            <section className="chapter" key={c.cle} id={`ch-${c.cle}`} aria-labelledby={`chh-${c.cle}`}>
              <div className="chapter-head">
                <h2 id={`chh-${c.cle}`}>{t(`ind.ch.${c.cle}`)}</h2>
                <p>{t(`ind.chd.${c.cle}`, { mois: c.mois || '' })}</p>
                {c.cle !== 'objectif' && weeks.length >= 2 && <p className="small muted" style={{ marginTop: 8 }}>{t('ind.trendNote')}</p>}
              </div>
              {c.cle === 'objectif' && !d.objectif ? (
                <div className="ind">
                  <p className="ind-def">{t('ind.noGoal')}</p>
                  <div><Link className="btn btn-small" to="/profil">{t('dash.setGoal')}</Link></div>
                </div>
              ) : (
                <div className="ind-grid">
                  {c.indicateurs.map((it) => <Indicator key={it.cle} it={it} weeks={weeks} hasPrev={hasPrev} />)}
                </div>
              )}
            </section>
          ))}
        </div>
      )}
    </>
  )
}
