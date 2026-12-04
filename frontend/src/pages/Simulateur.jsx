import { useEffect, useState } from 'react'
import { api, useApi } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { useTheme } from '../theme'
import { ProjectionChart, RangeChart } from '../components/charts'
import { Delta, ErrorBox, Loading, PageHead, Panel, Trans } from '../components/ui'
import { currency, da, num, pct, signedDa, signedPct } from '../format'

const BASES = [
  { id: '30_jours', key: 'sim.b30' },
  { id: 'dernier_mois', key: 'sim.bLast' },
  { id: 'moyenne_3_mois', key: 'sim.b3m' },
]

function Slider({ id, label, value, onChange, min, max }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="slider-row">
        <input id={id} type="range" min={min} max={max} step={1} value={value} onChange={(e) => onChange(Number(e.target.value))} />
        <span className="slider-value">
          <input className="input num" type="number" min={min} max={max} dir="ltr"
            value={value} aria-label={label} onChange={(e) => onChange(Math.max(min, Math.min(max, Number(e.target.value))))} />
          %
        </span>
      </div>
    </div>
  )
}

function useDebounced(value, ms = 250) {
  const [v, setV] = useState(value)
  useEffect(() => { const id = setTimeout(() => setV(value), ms); return () => clearTimeout(id) }, [value, ms])
  return v
}

function Inverse({ base, goal }) {
  const { t } = useLang()
  const [cible, setCible] = useState(goal || 1_000_000)
  const c = useDebounced(cible, 350)
  const { data } = useApi(c > 0 ? '/simulation/objectif' : null, { cible: c, base })
  return (
    <Panel title={t('sim.inverse')} subtitle={t('sim.inverseSub')}>
      <div className="field" style={{ maxWidth: 320 }}>
        <label htmlFor="cible">{t('sim.target', { cur: currency() })}</label>
        <input id="cible" className="input num" type="number" dir="ltr" min={0} step={10000} value={cible} onChange={(e) => setCible(Number(e.target.value))} />
      </div>
      {data && data.croissance_necessaire_pct != null && (
        <p style={{ marginTop: 12 }}>
          {data.croissance_necessaire_pct <= 0
            ? t('sim.inverseDone', { v: da(data.encaisse_reference) })
            : <Trans k="sim.inverseNeed" vars={{
                pct: <strong>{signedPct(data.croissance_necessaire_pct / 100, 1)}</strong>,
                n: <strong>{num(data.transactions_acceptees_en_plus_par_mois)}</strong>,
                d: num(data.transactions_acceptees_en_plus_par_jour, 1),
                panier: da(data.panier_moyen),
              }} />}
        </p>
      )}
    </Panel>
  )
}

const signedRate = (v) => `${v >= 0 ? '+' : '−'} ${pct(Math.abs(v) / 100)}`

export default function Simulateur() {
  const { t, lang } = useLang()
  const { palette } = useTheme()
  const { merchant } = useAuth()
  const [base, setBase] = useState('30_jours')
  const [g, setG] = useState(15)
  const [b, setB] = useState(0)
  const [rejOn, setRejOn] = useState(false)
  const [rej, setRej] = useState(5)
  const [ramp, setRamp] = useState(0)
  const [res, setRes] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  // Clé texte : la requête ne part qu'une fois les curseurs stabilisés (et repart si la langue change)
  const key = useDebounced(JSON.stringify({
    evolution_transactions_pct: g, evolution_panier_pct: b, taux_rejet_cible_pct: rejOn ? rej : null, base, montee_progressive_mois: ramp, lang,
  }), 200)

  useEffect(() => {
    let alive = true
    setBusy(true)
    const { lang: _ignored, ...body } = JSON.parse(key)
    api('/simulation/scenario', { method: 'POST', body })
      .then((r) => { if (alive) { setRes(r); setError(null) } })
      .catch((e) => alive && setError(e))
      .finally(() => alive && setBusy(false))
    return () => { alive = false }
  }, [key])

  const a = res?.actuel, s = res?.simule, o = res?.objectif, mc = res?.monte_carlo
  const rows = res && [
    { label: t('sim.txPerMonth'), a: num(a.nb_transactions), s: num(s.nb_transactions) },
    { label: t('kpi.nbAccepted'), a: num(a.nb_acceptees), s: num(s.nb_acceptees) },
    { label: t('dash.basket'), a: da(a.panier_moyen), s: da(s.panier_moyen) },
    { label: t('kpi.rejectRate'), a: pct(a.taux_rejet, 1), s: pct(s.taux_rejet, 1) },
  ]
  const state = (reached) => (reached ? t('sim.reached') : t('sim.notReached'))

  return (
    <>
      <PageHead title={t('sim.title')} text={t('sim.text')} />
      <ErrorBox error={error} />
      <div className="grid grid-hero" style={{ alignItems: 'start' }}>
        <div className="stack">
        <Panel title={t('sim.assumptions')}>
          <div className="stack" style={{ gap: 18 }}>
            <div className="field">
              <span className="label">{t('sim.reference')}</span>
              <div className="segmented" role="group" aria-label={t('sim.reference')}>
                {BASES.map((x) => <button key={x.id} type="button" aria-pressed={base === x.id} onClick={() => setBase(x.id)}>{t(x.key)}</button>)}
              </div>
              {res && <span className="hint">{res.base_libelle}</span>}
            </div>
            <Slider id="sim-g" label={t('sim.growth')} value={g} onChange={setG} min={-50} max={100} />
            <Slider id="sim-b" label={t('sim.basket')} value={b} onChange={setB} min={-30} max={50} />
            <div className="field">
              <label className="check" style={{ fontWeight: 500, color: 'var(--ink)' }}>
                <input type="checkbox" checked={rejOn} onChange={(e) => setRejOn(e.target.checked)} /> <span>{t('sim.reduceRej')}</span>
              </label>
              {rejOn && <Slider id="sim-r" label={t('sim.rejTarget')} value={rej} onChange={setRej} min={0} max={30} />}
              <span className="hint">{t('sim.rejHint')}</span>
            </div>
            <div className="field">
              <span className="label">{t('sim.ramp')}</span>
              <div className="segmented" role="group" aria-label={t('sim.ramp')}>
                {[0, 3, 6].map((m) => (
                  <button key={m} type="button" aria-pressed={ramp === m} onClick={() => setRamp(m)}>{m === 0 ? t('sim.rampNow') : t('sim.rampMonths', { n: m })}</button>
                ))}
              </div>
              <span className="hint">{t('sim.rampHint')}</span>
            </div>
          </div>
        </Panel>
        <Inverse base={base} goal={merchant?.monthly_goal} />
        </div>

        {!res ? <Panel><Loading /></Panel> : (
          <Panel title={t('sim.result')} subtitle={t('sim.perMonthVs', { base: res.base_libelle })} className={busy ? 'is-refreshing' : ''}>
            <div className="table-wrap">
              <table className="table cmp-table">
                <thead><tr><th><span className="sr-only">{t('cmp.indicator')}</span></th><th className="num">{t('sim.current')}</th><th className="num">{t('sim.scenario')}</th></tr></thead>
                <tbody>
                  {rows.map((r) => <tr key={r.label}><td>{r.label}</td><td className="num">{r.a}</td><td className="num">{r.s}</td></tr>)}
                  <tr>
                    <td><strong>{t('sim.collectedPerMonth')}</strong></td>
                    <td className="num"><strong>{da(a.montant_encaisse)}</strong></td>
                    <td className="num"><strong>{da(s.montant_encaisse)}</strong></td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div style={{ margin: '16px 0 6px' }}>
              <div className="sim-delta num">
                {signedDa(res.ecart.montant_encaisse)} <span>{t('sim.perMonth')}</span>
              </div>
              <div style={{ color: 'var(--ink-2)' }}>
                <Delta value={res.ecart.montant_encaisse_pct} /> {t('sim.deltaLine', { annual: signedDa(res.ecart.annuel) })}
              </div>
            </div>
            {o.montant > 0 && (
              <p style={{ marginTop: 10, fontSize: 14 }}>
                <Trans k="sim.goalLine" vars={{
                  goal: da(o.montant),
                  now: o.atteint_actuel ? t('sim.alreadyReached') : state(false),
                  sim: <strong className={o.atteint_simule ? 'good' : 'bad'}>{state(o.atteint_simule)}</strong>,
                  gap: signedDa(o.ecart_simule ?? 0),
                }} />
                {!o.atteint_actuel && o.croissance_necessaire_pct > 0 && t('sim.needed', { pct: signedPct(o.croissance_necessaire_pct / 100, 1) })}
              </p>
            )}
            {mc && (
              <div style={{ marginTop: 18 }}>
                <h3 style={{ fontSize: 15, fontWeight: 600, marginBottom: 2 }}>{t('sim.range')}</h3>
                <p className="small muted" style={{ marginBottom: 12 }}>{t('sim.rangeText', { n: num(mc.nb_simulations) })}</p>
                <RangeChart goal={o.montant} rows={[
                  { label: t('sim.current'), color: palette.series.previous, ...mc.actuel },
                  { label: t('sim.scenario'), color: palette.series.current, ...mc.simule },
                ]} />
                {o.montant > 0 && (
                  <p style={{ marginTop: 12, fontSize: 14 }}>
                    <Trans k="sim.proba" vars={{ a: <strong>{pct(mc.probabilite_objectif_actuel)}</strong>, b: <strong>{pct(mc.probabilite_objectif_simule)}</strong> }} />
                  </p>
                )}
              </div>
            )}
            <p className="panel-foot">{t('sim.formula', { g: signedRate(g), b: signedRate(b) })}</p>
          </Panel>
        )}
      </div>
      {res?.projection_12_mois && (
        <Panel title={t('sim.projTitle')} className={busy ? 'is-refreshing' : ''} style={{ marginTop: 18 }}
          subtitle={res.projection_12_mois.montee_mois ? t('sim.projSubRamp', { n: res.projection_12_mois.montee_mois }) : t('sim.projSub')}>
          <div className="proj-summary">
            <div><span>{t('sim.projTotalCurrent')}</span><strong className="num">{da(res.projection_12_mois.total_actuel)}</strong></div>
            <div><span>{t('sim.projTotalScenario')}</span><strong className="num">{da(res.projection_12_mois.total_simule)}</strong></div>
            <div className={res.projection_12_mois.gain_cumule >= 0 ? 'good' : 'bad'}>
              <span>{t('sim.projGain')}</span><strong className="num">{signedDa(res.projection_12_mois.gain_cumule)}</strong>
            </div>
          </div>
          <ProjectionChart serie={res.projection_12_mois.serie} />
        </Panel>
      )}
    </>
  )
}
