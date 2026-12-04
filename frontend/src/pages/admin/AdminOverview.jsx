import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, ClipboardCheck, Store, Wallet } from 'lucide-react'
import { useApi } from '../../api'
import { useLang } from '../../i18n'
import { useTheme } from '../../theme'
import { EvolutionChart, Legend } from '../../components/charts'
import { BAND_COLOR } from '../../components/Brand'
import { Delta, ErrorBox, Loading, PageHead, Panel, Trans } from '../../components/ui'
import { addDays, da, daCompact, joinParts, num, pct, signedPct } from '../../format'
import NetworkMap from '../../components/NetworkMap'
import MerchantDrawer, { ScoreBadge } from './MerchantDrawer'

const PERIODS = [{ id: 7, key: 'period.7' }, { id: 30, key: 'period.30' }, { id: 90, key: 'period.90' }]

function Tile({ icon: Icon, label, value, sub, to }) {
  const body = (
    <div className="stat">
      <span className="label">{label}</span>
      <span className="kpi-icon"><Icon size={19} aria-hidden="true" /></span>
      <span className="value num">{value}</span>
      <span className="delta">{sub}</span>
    </div>
  )
  return to ? <Link to={to} style={{ color: 'inherit', textDecoration: 'none' }}>{body}</Link> : body
}

export function Signals({ list }) {
  const { t } = useLang()
  return <span style={{ display: 'inline-flex', gap: 4, flexWrap: 'wrap' }}>{list.map((s) => <span key={s} className={`tag-signal ${s}`}>{t(`adm.signal.${s}`)}</span>)}</span>
}

/** Vue portefeuille : activité du réseau, adoption du paiement électronique, commerçants à surveiller. */
const MODERN = ['Mobile App', 'Contactless / NFC']

/** Ce que montre le graphique d'adoption, en une phrase : la part du mobile et du sans contact, et son évolution. */
function AdoptionTakeaway({ adoption }) {
  const { lang } = useLang()
  if (!adoption || adoption.length < 2) return null
  // en français, le mois s'écrit en minuscule au milieu d'une phrase
  const inSentence = (s) => (lang === 'fr' ? s.charAt(0).toLowerCase() + s.slice(1) : s)
  const share = (m) => MODERN.reduce((a, c) => a + (m.parts[c] || 0), 0)
  const first = adoption[0]
  const last = adoption[adoption.length - 1]
  return (
    <p className="panel-foot">
      <Trans k="adm.adoptionTakeaway" vars={{
        part: <strong className="num">{pct(share(last))}</strong>, mois: inSentence(last.libelle),
        delta: <Delta value={share(last) - share(first)} rate />, debut: inSentence(first.libelle),
      }} />
    </p>
  )
}

export default function AdminOverview() {
  const { t, lang } = useLang()
  const { channel } = useTheme()
  const [days, setDays] = useState(30)
  const [open, setOpen] = useState(null)
  const base = useApi('/admin/vue-ensemble')
  const end = base.data?.date_reference?.slice(0, 10)
  const { data: d, error, loading } = useApi(end ? '/admin/vue-ensemble' : null, end ? { date_debut: addDays(end, -(days - 1)), date_fin: end } : undefined)
  const data = d || base.data
  const v = data?.variations
  const maxCat = data ? Math.max(...data.par_categorie.map((c) => c.encaisse), 1) : 1
  const maxCity = data ? Math.max(...data.par_ville.map((c) => c.encaisse), 1) : 1
  const channels = data?.canaux?.map((c) => ({ key: c.canal, label: c.libelle })) || []

  return (
    <>
      <PageHead title={t('adm.overviewTitle')} text={t('adm.overviewText')}>
        <div className="segmented" role="group" aria-label={t('period.label')}>
          {PERIODS.map((p) => <button key={p.id} type="button" aria-pressed={days === p.id} onClick={() => setDays(p.id)}>{t(p.key)}</button>)}
        </div>
      </PageHead>
      <ErrorBox error={error || base.error} />
      {!data ? <Loading /> : (
        <div className={`stack ${loading ? 'is-refreshing' : ''}`}>
          <div className="stats">
            <Tile icon={Store} label={t('adm.activeMerchants')} value={num(data.comptes.approved)} sub={t('adm.activeOnPeriod', { n: data.comptes.actifs_sur_periode })} to="/admin/commercants" />
            <Tile icon={ClipboardCheck} label={t('adm.toReview')} value={num(data.comptes.a_valider)}
              sub={[
                data.comptes.a_valider ? t('adm.reviewNow') : null,
                data.comptes.email_non_confirme ? t('adm.unconfirmed', { n: data.comptes.email_non_confirme }) : null,
              ].filter(Boolean).join(lang === 'ar' ? '، ' : ', ') || t('adm.noneWaiting')} to="/admin/demandes" />
            <Tile icon={Wallet} label={t('adm.networkCollected')} value={daCompact(data.indicateurs.montant_encaisse)}
              sub={<><Delta value={v.montant_encaisse.variation_pct} /> {t('common.vsPrev')}</>} />
            <Tile icon={AlertTriangle} label={t('adm.networkRejects')} value={pct(data.indicateurs.taux_rejet, 1)}
              sub={<><Delta value={v.taux_rejet.ecart} rate goodWhen="down" /> {t('common.vsPrev')}</>} />
          </div>

          <div className="grid grid-main-side">
            <Panel title={t('adm.evolution')} subtitle={t('adm.evolutionSub')}>
              <EvolutionChart current={data.evolution} previous={[]} />
            </Panel>
            <Panel title={t('adm.health')} subtitle={t('adm.healthSub')}>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, marginBottom: 12 }}>
                <span style={{ fontSize: 34, fontWeight: 800 }} className="num">{data.sante.moyenne ?? '—'}<span style={{ fontSize: 16, color: 'var(--ink-3)' }}>/100</span></span><span className="muted">{t('adm.avgScore')}</span>
              </div>
              <div className="mini-bars">
                {['excellent', 'bon', 'surveiller', 'fragile'].map((b) => {
                  const n = data.sante.repartition[b]
                  const total = Object.values(data.sante.repartition).reduce((a, x) => a + x, 0) || 1
                  return (
                    <div className="row" key={b}>
                      <span>{t(`hs.band.${b}`)}</span>
                      <span className="track"><i style={{ width: `${(n / total) * 100}%`, background: BAND_COLOR[b] }} /></span>
                      <strong className="num">{n}</strong>
                    </div>
                  )
                })}
              </div>
            </Panel>
          </div>

          <Panel title={t('adm.risk')} subtitle={t('adm.riskSub')}>
            {data.a_risque.length === 0 ? <p className="muted">{t('adm.noRisk')}</p> : (
              <div className="table-wrap">
                <table className="table clickable">
                  <thead><tr><th>{t('adm.col.merchant')}</th><th>{t('adm.col.score')}</th><th>{t('adm.col.signals')}</th><th className="amount">{t('adm.col.collected30')}</th><th className="amount">{t('adm.col.var7')}</th></tr></thead>
                  <tbody>
                    {data.a_risque.map((m) => (
                      <tr key={m.merchant_id} onClick={() => setOpen(m.merchant_id)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && setOpen(m.merchant_id)}>
                        <td className="cell-main"><strong>{m.business_name}</strong><span>{joinParts(m.categorie_libelle, m.city)}</span></td>
                        <td><ScoreBadge score={m.score} niveau={m.niveau} /></td>
                        <td><Signals list={m.signaux} /></td>
                        <td className="amount">{da(m.encaisse_30j)}</td>
                        <td className="amount">{m.variation_7j == null ? '—' : signedPct(m.variation_7j)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          {data.carte?.length > 0 && (
            <Panel title={t('map.title')} subtitle={t('map.sub', { n: data.carte.length })}>
              <NetworkMap points={data.carte} />
              <div className="legend" style={{ marginTop: 10, marginBottom: 0 }}>
                <span><i className="dot-key" style={{ background: 'var(--brand)' }} />{t('map.legendOk')}</span>
                <span><i className="dot-key" style={{ background: 'var(--critical)' }} />{t('map.legendHigh')}</span>
                <span className="muted">{t('map.legendSize')}</span>
              </div>
            </Panel>
          )}

          <div className="grid grid-2">
            <Panel title={t('adm.adoption')} subtitle={t('adm.adoptionSub')}>
              <Legend items={channels.map((c) => ({ label: c.label, color: channel(c.key) }))} />
              <div className="stack" style={{ gap: 10 }}>
                {data.adoption.map((m) => (
                  <div key={m.mois} style={{ display: 'grid', gridTemplateColumns: '112px 1fr', gap: 10, alignItems: 'center' }}>
                    <span className="small muted">{m.libelle}</span>
                    <div className="stack-bar" title={channels.map((c) => `${c.label} ${pct(m.parts[c.key] || 0)}`).join(', ')}>
                      {channels.map((c) => <i key={c.key} style={{ width: `${(m.parts[c.key] || 0) * 100}%`, background: channel(c.key) }} />)}
                    </div>
                  </div>
                ))}
              </div>
              <AdoptionTakeaway adoption={data.adoption} />
            </Panel>
            <Panel title={t('adm.byCategory')}>
              <div className="mini-bars">
                {data.par_categorie.map((c) => (
                  <div className="row" key={c.categorie}>
                    <span>{c.libelle} <span className="muted small">({c.commercants})</span></span>
                    <span className="track"><i style={{ width: `${(c.encaisse / maxCat) * 100}%` }} /></span>
                    <strong className="num">{daCompact(c.encaisse)}</strong>
                  </div>
                ))}
              </div>
              <h3 style={{ fontSize: 14.5, fontWeight: 800, margin: '18px 0 10px' }}>{t('adm.byCity')}</h3>
              <div className="mini-bars">
                {data.par_ville.map((c) => (
                  <div className="row" key={c.ville}>
                    <span>{c.ville} <span className="muted small">({c.commercants})</span></span>
                    <span className="track"><i style={{ width: `${(c.encaisse / maxCity) * 100}%`, background: 'var(--gold)' }} /></span>
                    <strong className="num">{daCompact(c.encaisse)}</strong>
                  </div>
                ))}
              </div>
            </Panel>
          </div>
        </div>
      )}
      {open && <MerchantDrawer id={open} onClose={() => setOpen(null)} />}
    </>
  )
}
