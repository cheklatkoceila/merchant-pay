import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Ban, CheckCircle2, Receipt, ShoppingBasket } from 'lucide-react'
import { api, refreshAll, toast, useApi } from '../api'
import { useAuth } from '../auth'
import { useLang, useT } from '../i18n'
import AlertItem, { ICONS, linkTo } from '../components/AlertItem'
import { Ring } from '../components/Brand'
import { ChannelBars, EvolutionChart, GoalChart, Heatmap, HeroSpark, WeekdayBars } from '../components/charts'
import HealthPanel from '../components/Health'
import { PeriodFilter, usePeriod } from '../components/PeriodFilter'
import SummaryButton from '../components/Summary'
import { Empty, ErrorBox, Loading, Meter, PageHead, Panel, StatTile, Trans } from '../components/ui'
import { currency, da, date, dateShort, daysLabel, num, pct, signedPct } from '../format'

function Hero({ d }) {
  const t = useT()
  const k = d.indicateurs
  const v = d.variations.montant_encaisse
  const o = d.objectif
  const up = v.variation_pct >= 0
  return (
    <section className="hero-card" aria-label={t('dash.collectedFrom', { debut: dateShort(d.periode.debut), fin: date(d.periode.fin) })}>
      <div className="hero-top">
        <span>{t('dash.collectedFrom', { debut: dateShort(d.periode.debut), fin: date(d.periode.fin) })}</span>
        <span>{daysLabel(d.periode.jours)}</span>
      </div>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 18, flexWrap: 'wrap', alignItems: 'center' }}>
        <div style={{ minWidth: 0 }}>
          <div className="hero-amount num">{num(k.montant_encaisse)}<small>{currency()}</small></div>
          {v.precedent > 0
            ? <span className={`pill ${up ? 'pill-up' : 'pill-down'}`}>{signedPct(v.variation_pct)} <span style={{ fontWeight: 500 }}>{t('dash.vsPrevShort', { montant: da(v.precedent) })}</span></span>
            : <span className="pill pill-neutral">{t('dash.noPrevData')}</span>}
        </div>
        {o && (
          <Link to="/simulateur" className="ring-block" style={{ color: '#fff' }}>
            <Ring value={o.progression} size={104} stroke={10} color={o.atteint_le ? '#7be3a8' : '#f5b83d'} label={`${pct(o.progression)} ${t('dash.ofGoal')}`}>
              <strong>{pct(o.progression)}</strong><span>{t('dash.ofGoal')}</span>
            </Ring>
            <span className="ring-caption">{t('dash.goalTitle', { mois: o.libelle_mois })}</span>
          </Link>
        )}
      </div>
      <div className="hero-chips">
        <div className="hero-chip"><span>{t('dash.accepted')}</span><strong className="num">{num(k.nb_acceptees)}</strong></div>
        <div className="hero-chip"><span>{t('dash.basket')}</span><strong className="num">{da(k.panier_moyen)}</strong></div>
        <div className="hero-chip"><span>{t('dash.declinedShort')}</span><strong className="num">{num(k.nb_rejetees)}</strong></div>
        <div className="hero-chip"><span>{t('dash.refundedShort')}</span><strong className="num">{num(k.nb_remboursees)}</strong></div>
      </div>
      <div className="hero-trend">
        <span className="hero-trend-label">{t('dash.heroTrend')}</span>
        <HeroSpark points={d.evolution} />
      </div>
    </section>
  )
}

/** Bandeau du signal le plus important (baisse d'activité, hausse des refus…) : identifié, expliqué, et une action. */
function Signal({ a }) {
  const { t, lang } = useLang()
  const Icon = ICONS[a.type] || Ban
  const href = linkTo(a.lien) || '/alertes'
  return (
    <section className={`signal-banner ${a.niveau}`} role="status" aria-live="polite">
      <span className="signal-icon" aria-hidden="true"><Icon size={22} /></span>
      <div className="signal-body">
        <span className="signal-kicker">{t('dash.signalKicker')} · {t(`level.${a.niveau}`)}</span>
        <strong>{a.titre}</strong>
        <p>{a.message}{a.detail ? ` ${a.detail}` : ''}</p>
      </div>
      <div className="signal-actions">
        <Link className="btn btn-small btn-on-signal" to={href}>{t('dash.signalSee')}</Link>
        <Link className="btn btn-small btn-ghost" to="/alertes">{t('dash.signalWhy')} <ArrowRight size={14} aria-hidden="true" style={{ transform: lang === 'ar' ? 'scaleX(-1)' : undefined }} /></Link>
      </div>
    </section>
  )
}

function Objectif({ o }) {
  const t = useT()
  if (!o) {
    return (
      <Panel title={t('ind.ch.objectif')}>
        <p className="muted">{t('dash.noGoal')}</p>
        <Link className="btn btn-small" to="/profil" style={{ marginTop: 12 }}>{t('dash.setGoal')}</Link>
      </Panel>
    )
  }
  const done = Boolean(o.atteint_le)
  return (
    <Panel title={t('dash.goalTitle', { mois: o.libelle_mois })} subtitle={t('dash.goalToCollect', { montant: da(o.objectif) })}
      actions={<Link className="btn btn-small" to="/simulateur">{t('dash.simulate')}</Link>}>
      <Meter value={o.progression} done={done} label={t('ind.progression_objectif.name')} />
      <p style={{ marginTop: 8, fontSize: 14 }}>
        <Trans k="dash.goalProgress" vars={{ montant: <strong className="num">{da(o.encaisse_a_date)}</strong>, pct: pct(o.progression) }} />
        {done ? <span className="good">{t('dash.goalReachedOn', { date: date(o.atteint_le) })}</span> : t('dash.goalAfter', { jours: daysLabel(o.jours_ecoules) })}
      </p>
      {!done && o.jours_restants > 0 && (
        <p className="small" style={{ color: 'var(--ink-2)', marginTop: 4 }}>
          <Trans k="dash.goalPace" vars={{
            projection: <strong className="num">{da(o.projection)}</strong>, bas: da(o.p10), haut: da(o.p90),
            proba: <strong>{pct(o.probabilite_objectif)}</strong>,
          }} />
        </p>
      )}
      <div style={{ marginTop: 10 }}><GoalChart objectif={o} /></div>
    </Panel>
  )
}

function DayList({ title, days }) {
  return (
    <div>
      <h3 className="small" style={{ fontWeight: 700, marginBottom: 4 }}>{title}</h3>
      {days.map((j) => (
        <div key={j.date} className="small" style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
          <span>{j.jour} {dateShort(j.date)}</span><span className="num">{da(j.encaisse)}</span>
        </div>
      ))}
    </div>
  )
}

function Pics({ p }) {
  const t = useT()
  return (
    <Panel title={t('dash.peaks')} subtitle={t('dash.peaksSub')}>
      <WeekdayBars data={p.moyenne_par_jour_semaine} />
      <div className="grid grid-2" style={{ marginTop: 10, gap: 12 }}>
        <DayList title={t('dash.bestDays')} days={p.meilleurs_jours} />
        <DayList title={t('dash.lowDays')} days={p.jours_faibles} />
      </div>
      <p className="panel-foot">
        {t('dash.peakSlot', { debut: p.creneau_de_pointe.debut, fin: p.creneau_de_pointe.fin, part: pct(p.creneau_de_pointe.part_transactions) })}
        {p.jours_sans_vente > 0 && t('dash.noSaleDays', { n: p.jours_sans_vente })}
      </p>
    </Panel>
  )
}

function Benchmark() {
  const t = useT()
  const { data } = useApi('/benchmark')
  if (!data) return <Panel title={t('bench.title')}><Loading /></Panel>
  const fmt = (i, v) => (i.cle === 'taux_rejet' || i.cle === 'part_mobile_sans_contact' ? pct(v, 1) : da(v))
  return (
    <Panel title={t('bench.title')} subtitle={t('bench.sub', { cat: data.categorie_libelle, n: data.nb_pairs })}>
      {data.message ? <p className="muted">{data.message}</p> : (
        <div className="stack" style={{ gap: 14 }}>
          {data.indicateurs.map((i) => (
            <div key={i.cle}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10, fontSize: 14, flexWrap: 'wrap' }}>
                <span>{i.libelle}</span>
                <span className="num"><strong>{fmt(i, i.valeur)}</strong> <span className="muted">{t('bench.median')} {fmt(i, i.mediane_pairs)}</span></span>
              </div>
              <Meter value={i.position} label={i.libelle} />
              <div className="small muted" style={{ marginTop: 3 }}>{t('bench.better', { pct: pct(i.position) })}{i.meilleur_si === 'bas' ? t('bench.lowBetter') : ''}</div>
            </div>
          ))}
        </div>
      )}
    </Panel>
  )
}

export default function Dashboard() {
  const t = useT()
  const { merchant } = useAuth()
  const period = usePeriod(merchant?.date_reference, '30', merchant?.statistiques?.premiere)
  const { data: d, loading, error } = useApi(merchant?.statistiques?.n === 0 ? null : '/tableau-de-bord', period.params)
  const [seeding, setSeeding] = useState(false)
  const [channelMetric, setChannelMetric] = useState('nb')
  const hasPrev = Boolean(d) && d.variations.nb_transactions.precedent > 0
  const first = (merchant?.owner_name || '').split(/\s+/)[0]

  const seed = async () => {
    setSeeding(true)
    try {
      const r = await api('/simulation/historique', { method: 'POST' })
      toast(t('dash.seeded', { n: num(r.ajoutees) }))
      refreshAll()
    } catch (e) { toast(e.message) } finally { setSeeding(false) }
  }

  if (merchant && merchant.statistiques?.n === 0) {
    return (
      <>
        <PageHead title={first ? t('dash.hello', { nom: first }) : t('dash.title')} />
        <Empty title={t('dash.emptyTitle')} text={t('dash.emptyText')}
          action={<button className="btn btn-primary" onClick={seed} disabled={seeding}>{seeding ? t('dash.seeding') : t('dash.seed')}</button>} />
      </>
    )
  }

  const v = d?.variations
  return (
    <>
      <PageHead title={first ? t('dash.hello', { nom: first }) : t('dash.title')} text={merchant?.activite ? t('dash.textActivity', { nom: merchant.business_name }) : t('dash.text')}>
        <SummaryButton url="/resume" params={{ contexte: 'tableau', ...period.params }} />
      </PageHead>
      <PeriodFilter period={period} />
      <ErrorBox error={error} />
      {!d ? <Loading /> : (
        <div className={`stack ${loading ? 'is-refreshing' : ''}`}>
          {d.signal && <Signal a={d.signal} />}
          <div className="grid grid-hero">
            <Hero d={d} />
            <HealthPanel compact />
          </div>

          <div className="section-title">
            <h2>{t('dash.indicatorsTitle')}</h2>
            <Link className="btn btn-small" to="/indicateurs">{t('dash.allIndicators')}</Link>
          </div>
          <div className="stats">
            <StatTile icon={Receipt} label={t('kpi.nbTransactions')} value={num(d.indicateurs.nb_transactions)} hasPrev={hasPrev} delta={v.nb_transactions.variation_pct} />
            <StatTile icon={ShoppingBasket} label={t('kpi.avgAmount')} value={da(d.indicateurs.panier_moyen)} hasPrev={hasPrev} delta={v.panier_moyen.variation_pct} />
            <StatTile icon={CheckCircle2} label={t('kpi.acceptRate')} value={pct(d.indicateurs.taux_acceptation, 1)} hasPrev={hasPrev} delta={v.taux_acceptation.ecart} rate />
            <StatTile icon={Ban} label={t('kpi.rejectRate')} value={pct(d.indicateurs.taux_rejet, 1)} hasPrev={hasPrev} delta={v.taux_rejet.ecart} rate goodWhen="down" />
          </div>

          <div className="grid grid-main-side">
            <Panel title={t('dash.evolution')} subtitle={t('dash.evolutionSub')}>
              <EvolutionChart current={d.evolution} previous={d.evolution_precedente} anomalies={d.anomalies} />
              {d.anomalies?.length > 0 && (
                <ul className="anomaly-list">
                  {d.anomalies.map((a) => (
                    <li key={a.date} className={a.sens}>
                      <Link to={`/transactions?date_debut=${a.date}&date_fin=${a.date}`}>
                        <i aria-hidden="true" /><strong>{dateShort(a.date)}</strong> {a.message}
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
            <Panel title={t('dash.alerts')} actions={<Link className="btn btn-small" to="/alertes">{t('dash.allAlerts')}</Link>}>
              {d.alertes.principales.length === 0
                ? <p className="muted">{t('dash.noAlerts')}</p>
                : <div className="alert-list">{d.alertes.principales.map((a) => <AlertItem key={a.id} alert={a} compact />)}</div>}
            </Panel>
          </div>

          <div className="grid grid-2">
            <Objectif o={d.objectif} />
            <Panel title={t('dash.channels')} subtitle={channelMetric === 'nb' ? t('dash.channelsNb') : t('dash.channelsAmt')}
              actions={(
                <div className="segmented small" role="group" aria-label={t('dash.channels')}>
                  <button type="button" aria-pressed={channelMetric === 'nb'} onClick={() => setChannelMetric('nb')}>{t('dash.byCount')}</button>
                  <button type="button" aria-pressed={channelMetric === 'encaisse'} onClick={() => setChannelMetric('encaisse')}>{t('dash.byAmount')}</button>
                </div>
              )}>
              <ChannelBars canaux={d.canaux} metric={channelMetric} />
            </Panel>
          </div>

          <div className="grid grid-2">
            <Pics p={d.pics} />
            <Panel title={t('dash.heatmap')} subtitle={t('dash.heatmapSub')}>
              <Heatmap heatmap={d.heatmap} />
            </Panel>
          </div>
          <Benchmark />
        </div>
      )}
    </>
  )
}
