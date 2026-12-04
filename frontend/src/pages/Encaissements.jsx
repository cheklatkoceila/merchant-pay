import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useApi } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import { CompareChart, StatusColumns } from '../components/charts'
import { PeriodFilter, usePeriod } from '../components/PeriodFilter'
import { ChannelTag, Delta, ErrorBox, Loading, PageHead, Panel, Trans } from '../components/ui'
import { addDays, da, date, isoDay, monthStart, num, pct, signedDa, signedNum, signedPts } from '../format'

const GRANULARITES = [{ id: 'jour', key: 'enc.byDay' }, { id: 'semaine', key: 'enc.byWeek' }, { id: 'mois', key: 'enc.byMonth' }]

function comparePresets(today) {
  const prevStart = monthStart(addDays(monthStart(today), -1))
  const day = Number(today.slice(8, 10))
  const prevEnd = addDays(monthStart(today), -1)
  const sameDay = addDays(prevStart, day - 1) > prevEnd ? prevEnd : addDays(prevStart, day - 1)
  return {
    semaine: { key: 'cmp.week', p1: [addDays(today, -6), today], p2: [addDays(today, -13), addDays(today, -7)] },
    mois: { key: 'cmp.month', p1: [monthStart(today), today], p2: [prevStart, sameDay] },
    trente: { key: 'cmp.thirty', p1: [addDays(today, -29), today], p2: [addDays(today, -59), addDays(today, -30)] },
  }
}

const ROWS = [
  { key: 'montant_encaisse', label: 'ind.montant_encaisse.name', money: true },
  { key: 'nb_transactions', label: 'kpi.nbTransactions' },
  { key: 'nb_acceptees', label: 'kpi.nbAccepted' },
  { key: 'panier_moyen', label: 'dash.basket', money: true },
  { key: 'montant_rejete', label: 'enc.declined', money: true, goodWhen: 'down' },
  { key: 'taux_rejet', label: 'kpi.rejectRate', rate: true, goodWhen: 'down' },
  { key: 'taux_remboursement', label: 'ind.taux_remboursement.name', rate: true, goodWhen: 'down' },
]

function Comparaison({ today }) {
  const t = useT()
  const presets = useMemo(() => comparePresets(today), [today])
  const [mode, setMode] = useState('semaine')
  const [custom, setCustom] = useState({ p1: presets.semaine.p1, p2: presets.semaine.p2 })
  const sel = mode === 'perso' ? custom : presets[mode]
  const { data, loading, error } = useApi('/encaissements/comparaison', {
    p1_debut: sel.p1[0], p1_fin: sel.p1[1], p2_debut: sel.p2[0], p2_fin: sel.p2[1],
  })
  const fmt = (r, v) => (r.money ? da(v) : r.rate ? pct(v, 1) : num(v))
  const setC = (p, i) => (e) => e.target.value && setCustom((c) => {
    const next = { ...c, [p]: [...c[p]] }
    next[p][i] = e.target.value
    return next
  })
  return (
    <Panel title={t('cmp.title')} subtitle={t('cmp.sub')}>
      <div className="filters" style={{ marginBottom: 12 }}>
        <div className="segmented" role="group" aria-label={t('cmp.title')}>
          {Object.entries(presets).map(([id, p]) => (
            <button key={id} type="button" aria-pressed={mode === id} onClick={() => setMode(id)}>{t(p.key)}</button>
          ))}
          <button type="button" aria-pressed={mode === 'perso'} onClick={() => setMode('perso')}>{t('cmp.custom')}</button>
        </div>
      </div>
      {mode === 'perso' && (
        <div className="form-grid" style={{ marginBottom: 14 }}>
          {[['p1', t('chart.analysed')], ['p2', t('chart.reference')]].map(([p, label]) => (
            <div className="field" key={p}>
              <span className="label">{label}</span>
              <span className="date-pair">
                <input type="date" className="input" aria-label={`${label} (${t('period.from')})`} value={custom[p][0]} max={today} onChange={setC(p, 0)} />
                <span className="muted">{t('period.to')}</span>
                <input type="date" className="input" aria-label={`${label} (${t('period.to')})`} value={custom[p][1]} max={today} onChange={setC(p, 1)} />
              </span>
            </div>
          ))}
        </div>
      )}
      <ErrorBox error={error} />
      {!data ? <Loading /> : (
        <div className={loading ? 'is-refreshing' : ''}>
          <div className="table-wrap" style={{ marginBottom: 16 }}>
            <table className="table cmp-table">
              <thead>
                <tr>
                  <th>{t('cmp.indicator')}</th>
                  <th className="num">{t('cmp.analysed')}<br /><span className="muted">{date(data.periode_1.debut)} – {date(data.periode_1.fin)}</span></th>
                  <th className="num">{t('cmp.reference')}<br /><span className="muted">{date(data.periode_2.debut)} – {date(data.periode_2.fin)}</span></th>
                  <th className="num">{t('cmp.gap')}</th>
                  <th className="num">{t('cmp.variation')}</th>
                </tr>
              </thead>
              <tbody>
                {ROWS.map((r) => {
                  const v = data.variations[r.key]
                  return (
                    <tr key={r.key}>
                      <td>{t(r.label)}</td>
                      <td className="num">{fmt(r, v.actuel)}</td>
                      <td className="num">{fmt(r, v.precedent)}</td>
                      <td className="num">{r.rate ? signedPts(v.ecart) : r.money ? signedDa(v.ecart) : signedNum(v.ecart)}</td>
                      <td className="num"><Delta value={r.rate ? v.ecart : v.variation_pct} rate={r.rate} goodWhen={r.goodWhen || 'up'} /></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <CompareChart s1={data.periode_1.serie} s2={data.periode_2.serie} label1={t('chart.analysed')} label2={t('chart.reference')} />
          <p className="panel-foot">
            <Trans k="cmp.perDay" vars={{ a: <strong className="num">{da(data.encaisse_par_jour.periode_1)}</strong>, b: da(data.encaisse_par_jour.periode_2) }} />
          </p>
        </div>
      )}
    </Panel>
  )
}

function Tile({ label, value, sub }) {
  return <div className="stat"><div className="label">{label}</div><div className="value num">{value}</div><div className="delta muted">{sub}</div></div>
}

export default function Encaissements() {
  const t = useT()
  const { merchant } = useAuth()
  const period = usePeriod(merchant?.date_reference, '90', merchant?.statistiques?.premiere)
  const [gran, setGran] = useState('semaine')
  const synth = useApi('/encaissements/synthese', period.params)
  const evo = useApi('/encaissements/evolution', { ...period.params, granularite: gran })
  const k = synth.data?.indicateurs
  const today = isoDay(merchant?.date_reference || new Date().toISOString())

  return (
    <>
      <PageHead title={t('enc.title')} text={t('enc.text')} />
      <PeriodFilter period={period}>
        <div className="segmented" role="group" aria-label={t('enc.grouping')}>
          {GRANULARITES.map((g) => (
            <button key={g.id} type="button" aria-pressed={gran === g.id} onClick={() => setGran(g.id)}>{t(g.key)}</button>
          ))}
        </div>
      </PeriodFilter>
      <ErrorBox error={synth.error || evo.error} />
      {!k ? <Loading /> : (
        <div className={`stack ${synth.loading ? 'is-refreshing' : ''}`}>
          <div className="stats">
            <Tile label={t('enc.collected')} value={da(k.montant_encaisse)} sub={t('enc.nAccepted', { n: num(k.nb_acceptees) })} />
            <Tile label={t('enc.declined')} value={da(k.montant_rejete)} sub={t('enc.nDeclined', { n: num(k.nb_rejetees), pct: pct(k.taux_rejet, 1) })} />
            <Tile label={t('enc.refunded')} value={da(k.montant_rembourse)} sub={t('enc.nRefunded', { n: num(k.nb_remboursees) })} />
            <Tile label={t('enc.cancelled')} value={da(k.montant_annule)} sub={t('enc.nCancelled', { n: num(k.nb_annulees) })} />
          </div>

          <div className="grid grid-main-side">
            <Panel title={t('enc.byPeriod')} subtitle={t('enc.byPeriodSub')}>
              {!evo.data ? <Loading /> : <StatusColumns serie={evo.data.serie} />}
            </Panel>
            <Panel title={t('enc.summary')} subtitle={t('enc.fromTo', { debut: date(synth.data.periode.debut), fin: date(synth.data.periode.fin) })}>
              <ul className="synth-list">
                {synth.data.synthese.map((l) => <li key={l}>{l}</li>)}
              </ul>
              <p className="panel-foot">{t('enc.gross', { v: da(k.ventes_brutes) })}</p>
            </Panel>
          </div>

          <Panel title={t('enc.byChannel')}>
            <div className="table-wrap">
              <table className="table cmp-table">
                <thead>
                  <tr>
                    <th>{t('tx.channel')}</th><th className="num">{t('nav.transactions')}</th><th className="num">{t('enc.colCollected')}</th>
                    <th className="num">{t('enc.colShare')}</th><th className="num">{t('kpi.rejectRate')}</th>
                  </tr>
                </thead>
                <tbody>
                  {synth.data.par_canal.map((c) => (
                    <tr key={c.canal}>
                      <td><ChannelTag channel={c.canal} label={c.libelle} /></td>
                      <td className="num">{num(c.nb)}</td>
                      <td className="num">{da(c.encaisse)}</td>
                      <td className="num">{pct(c.part_encaisse, 1)}</td>
                      <td className="num">{pct(c.taux_rejet, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          {synth.data.par_caisse?.length > 0 && (
            <Panel title={t('enc.byTill')} subtitle={t('enc.byTillSub')}
              actions={<Link className="btn btn-small" to="/profil">{t('enc.manageTills')}</Link>}>
              <div className="table-wrap">
                <table className="table cmp-table">
                  <thead>
                    <tr>
                      <th>{t('tx.till')}</th><th className="num">{t('nav.transactions')}</th><th className="num">{t('enc.colCollected')}</th>
                      <th className="num">{t('enc.colShare')}</th><th className="num">{t('dash.basket')}</th><th className="num">{t('kpi.rejectRate')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {synth.data.par_caisse.map((c) => {
                      const high = c.nb_transactions >= 10 && c.taux_rejet >= Math.max(0.12, (k.taux_rejet || 0) * 1.5)
                      return (
                        <tr key={c.caisse_id}>
                          <td className="cell-main"><strong>{c.nom_affiche}</strong><span>{c.type_libelle}{!c.actif ? ` · ${t('cz.inactive')}` : ''}</span></td>
                          <td className="num">{num(c.nb_transactions)}</td>
                          <td className="num">{da(c.encaisse)}</td>
                          <td className="num">{pct(c.part_encaisse, 1)}</td>
                          <td className="num">{da(c.panier_moyen)}</td>
                          <td className="num">
                            <Link to={`/transactions?caisse=${encodeURIComponent(c.caisse_id)}&statut=Declined&date_debut=${synth.data.periode.debut}&date_fin=${synth.data.periode.fin}`}
                              className={high ? 'bad strong-link' : 'strong-link'} title={t('enc.seeTillRejects')}>
                              {pct(c.taux_rejet, 1)}
                            </Link>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </Panel>
          )}

          <Comparaison today={today} />
        </div>
      )}
    </>
  )
}
