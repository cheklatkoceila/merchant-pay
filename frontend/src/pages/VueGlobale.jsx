import { useNavigate } from 'react-router-dom'
import { ArrowRight, BellRing, Layers, Plus, Receipt, ShoppingBasket, TrendingDown, TrendingUp, Trophy } from 'lucide-react'
import { switchActivity, toast, useApi } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { useTheme } from '../theme'
import { ActivityMonthChart } from '../components/charts'
import { activityColor, initials, openAddActivity, useActivities } from '../components/Activities'
import { PeriodFilter, usePeriod } from '../components/PeriodFilter'
import SummaryButton from '../components/Summary'
import { ErrorBox, Loading, PageHead, Panel } from '../components/ui'
import { currency, da, date, dateShort, num, pct, signedPct } from '../format'

/* Vue globale : toutes les activités du compte réunies (total, part de chacune, évolution, alertes, score de crédit)
   sur la période choisie, et l'encaissé des six derniers mois par activité. */

function Variation({ v }) {
  if (v == null) return <span className="muted">—</span>
  const up = v >= 0
  return <span className={`gv-var ${up ? 'up' : 'down'}`}>{up ? <TrendingUp size={14} aria-hidden="true" /> : <TrendingDown size={14} aria-hidden="true" />} {signedPct(v)}</span>
}

function ShareBar({ items, colorOf }) {
  const { t } = useLang()
  const shown = items.filter((x) => x.part > 0)
  return (
    <div className="gv-share">
      <div className="gv-share-bar" role="img" aria-label={t('gv.shareAria', { list: shown.map((x) => `${x.business_name} ${pct(x.part)}`).join(', ') })}>
        {shown.map((x) => <i key={x.merchant_id} style={{ flexGrow: x.part, background: colorOf(x.merchant_id) }} />)}
      </div>
      <ul className="gv-share-legend">
        {items.map((x) => (
          <li key={x.merchant_id}><i style={{ background: colorOf(x.merchant_id) }} aria-hidden="true" /><span>{x.business_name}</span><strong className="num">{pct(x.part)}</strong></li>
        ))}
      </ul>
    </div>
  )
}

export default function VueGlobale() {
  const { t } = useLang()
  const { merchant } = useAuth()
  const { theme } = useTheme()
  const navigate = useNavigate()
  const period = usePeriod(merchant?.date_reference, '30')
  const acts = useActivities()
  const { data: d, error, loading } = useApi('/activites/synthese', period.params)
  const all = acts.data?.activites || []
  const colorOf = (id) => activityColor(theme, Math.max(0, all.findIndex((a) => a.merchant_id === id)))
  const open = (x) => {
    switchActivity(x.principal ? null : x.merchant_id)
    toast(t('act.switched', { nom: x.business_name }))
    navigate('/')
  }
  const items = d?.activites || []
  const byId = Object.fromEntries(items.map((x) => [x.merchant_id, x]))
  const tot = d?.total
  return (
    <>
      <PageHead title={t('gv.title')} text={t('gv.text')}>
        <div className="ph-actions">
          {d && items.length > 0 && <SummaryButton url="/resume" params={{ contexte: 'global', ...period.params }} />}
          <button type="button" className="btn btn-small btn-primary" onClick={openAddActivity}><Plus size={15} aria-hidden="true" /> {t('act.add')}</button>
        </div>
      </PageHead>
      <PeriodFilter period={period} />
      <ErrorBox error={error} />
      {!d ? <Loading /> : (
        <div className={`stack ${loading ? 'is-refreshing' : ''}`}>
          {items.length < 2 && (
            <div className="gv-single">
              <Layers size={22} aria-hidden="true" />
              <div><strong>{t('gv.single.title')}</strong><p>{t('gv.single.text')}</p></div>
              <button type="button" className="btn btn-primary btn-small" onClick={openAddActivity}><Plus size={15} aria-hidden="true" /> {t('act.add')}</button>
            </div>
          )}
          <div className="grid grid-hero">
            <section className="hero-card gv-hero" aria-labelledby="gv-total">
              <div className="hero-top">
                <span>{t('gv.periodLine', { a: dateShort(d.periode.debut), b: date(d.periode.fin), n: items.length })}</span>
              </div>
              <div className="gv-total">
                <span id="gv-total" className="gv-total-label">{t('gv.total')}</span>
                <div className="hero-amount num">{num(tot.montant_encaisse)}<small>{currency()}</small></div>
                {tot.variation != null
                  ? <span className={`pill ${tot.variation >= 0 ? 'pill-up' : 'pill-down'}`}>{signedPct(tot.variation)} <span style={{ fontWeight: 500 }}>{t('dash.vsPrevShort', { montant: da(tot.precedent) })}</span></span>
                  : <span className="pill pill-neutral">{t('dash.noPrevData')}</span>}
              </div>
              <div className="hero-chips">
                <div className="hero-chip"><span>{t('gv.tx')}</span><strong className="num">{num(tot.nb_transactions)}</strong></div>
                <div className="hero-chip"><span>{t('dash.basket')}</span><strong className="num">{da(tot.panier_moyen)}</strong></div>
                <div className="hero-chip"><span>{t('kpi.rejectRate')}</span><strong className="num">{pct(tot.taux_rejet, 1)}</strong></div>
                <div className="hero-chip"><span>{t('gv.alerts')}</span><strong className="num">{num(tot.alertes)}</strong></div>
              </div>
            </section>
            <Panel title={t('gv.share')} subtitle={t('gv.shareSub')}>
              <ShareBar items={items} colorOf={colorOf} />
              <ul className="gv-facts">
                {d.meilleure && items.length > 1 && (
                  <li><Trophy size={16} aria-hidden="true" /><span>{t('gv.best')}</span><strong>{byId[d.meilleure]?.business_name}</strong></li>
                )}
                {d.plus_forte_hausse && byId[d.plus_forte_hausse]?.variation > 0 && (
                  <li><TrendingUp size={16} aria-hidden="true" /><span>{t('gv.up')}</span><strong>{byId[d.plus_forte_hausse].business_name} <Variation v={byId[d.plus_forte_hausse].variation} /></strong></li>
                )}
                {d.plus_forte_baisse && (
                  <li><TrendingDown size={16} aria-hidden="true" /><span>{t('gv.down')}</span><strong>{byId[d.plus_forte_baisse].business_name} <Variation v={byId[d.plus_forte_baisse].variation} /></strong></li>
                )}
              </ul>
            </Panel>
          </div>

          <Panel title={t('gv.byAct')} subtitle={t('gv.byActSub')}>
            <div className="table-wrap">
              <table className="table gv-table">
                <thead>
                  <tr>
                    <th>{t('gv.col.name')}</th>
                    <th className="amount">{t('gv.col.collected')}</th>
                    <th className="amount">{t('gv.col.var')}</th>
                    <th className="amount">{t('gv.col.tx')}</th>
                    <th className="amount">{t('gv.col.reject')}</th>
                    <th className="amount">{t('gv.col.alerts')}</th>
                    <th className="amount">{t('gv.col.credit')}</th>
                    <th><span className="sr-only">{t('gv.open')}</span></th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((x) => (
                    <tr key={x.merchant_id}>
                      <td>
                        <div className="gv-name">
                          <span className="avatar sm" aria-hidden="true" style={{ boxShadow: `inset 0 -3px 0 ${colorOf(x.merchant_id)}` }}>{initials(x.business_name)}</span>
                          <span><strong>{x.business_name}</strong><small>{x.principal ? t('act.main') : x.categorie_libelle}</small></span>
                        </div>
                      </td>
                      <td className="amount num" data-label={t('gv.col.collected')}><strong>{da(x.indicateurs.montant_encaisse)}</strong><small className="gv-part">{pct(x.part)}</small></td>
                      <td className="amount num" data-label={t('gv.col.var')}><Variation v={x.variation} /></td>
                      <td className="amount num" data-label={t('gv.col.tx')}>{num(x.indicateurs.nb_transactions)}</td>
                      <td className="amount num" data-label={t('gv.col.reject')}>{pct(x.indicateurs.taux_rejet, 1)}</td>
                      <td className="amount num" data-label={t('gv.col.alerts')}>
                        {x.alertes > 0 ? <span className={`gv-alerts ${x.alertes_critiques ? 'crit' : ''}`}><BellRing size={13} aria-hidden="true" /> {num(x.alertes)}</span> : <span className="muted">0</span>}
                      </td>
                      <td className="amount num" data-label={t('gv.col.credit')}>
                        {x.credit?.probabilite != null ? <span title={date(x.credit.created_at)}>{pct(x.credit.probabilite)}</span> : <span className="muted small">{t('gv.noCalc')}</span>}
                      </td>
                      <td className="gv-go">
                        <button type="button" className="btn btn-small" onClick={() => open(x)} aria-label={t('gv.openAria', { nom: x.business_name })}>
                          {t('gv.open')} <ArrowRight size={14} aria-hidden="true" className="flip-rtl" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
                {items.length > 1 && (
                  <tfoot>
                    <tr>
                      <th scope="row">{t('gv.totalRow')}</th>
                      <td className="amount num"><strong>{da(tot.montant_encaisse)}</strong></td>
                      <td className="amount num"><Variation v={tot.variation} /></td>
                      <td className="amount num">{num(tot.nb_transactions)}</td>
                      <td className="amount num">{pct(tot.taux_rejet, 1)}</td>
                      <td className="amount num">{num(tot.alertes)}</td>
                      <td />
                      <td />
                    </tr>
                  </tfoot>
                )}
              </table>
            </div>
          </Panel>

          <div className="grid grid-main-side" style={{ alignItems: 'start' }}>
            <Panel title={t('gv.monthly')} subtitle={t('gv.monthlySub')}>
              <ActivityMonthChart months={d.mensuel} series={items.map((x) => ({ id: x.merchant_id, name: x.business_name, color: colorOf(x.merchant_id) }))} />
            </Panel>
            <Panel title={t('gv.kpis')}>
              <dl className="gv-kv">
                <div><dt><Receipt size={15} aria-hidden="true" /> {t('gv.accepted')}</dt><dd className="num">{num(tot.nb_acceptees)}</dd></div>
                <div><dt><ShoppingBasket size={15} aria-hidden="true" /> {t('dash.basket')}</dt><dd className="num">{da(tot.panier_moyen)}</dd></div>
                <div><dt>{t('gv.refunded')}</dt><dd className="num">{da(tot.montant_rembourse)}</dd></div>
                <div><dt>{t('gv.declinedAmt')}</dt><dd className="num">{da(tot.montant_rejete)}</dd></div>
                {tot.objectif > 0 && <div><dt>{t('gv.goals')}</dt><dd className="num">{da(tot.objectif)}</dd></div>}
              </dl>
              <p className="small muted" style={{ marginTop: 12 }}>{t('gv.note')}</p>
            </Panel>
          </div>
        </div>
      )}
    </>
  )
}
