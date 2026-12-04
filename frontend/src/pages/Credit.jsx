import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BookOpenCheck, CalendarClock, CalendarDays, CheckCircle2, CircleAlert, CreditCard, FileText, Gauge, HandCoins, LineChart, ListChecks,
  LoaderCircle, Printer, ReceiptText, RefreshCw, ScanSearch, ShieldQuestion, SlidersHorizontal, Sparkles, Target,
} from 'lucide-react'
import { api, refreshAll, toast, useApi } from '../api'
import { useLang } from '../i18n'
import { useTheme } from '../theme'
import { CreditHistoryChart, SegmentationScatter } from '../components/charts'
import { AvisPill, CreditDial, ExplainList, FlagList, bandOf, fmtIndicator } from '../components/CreditKit'
import SubscribeDialog from '../components/SubscribeDialog'
import SummaryButton from '../components/Summary'
import { ErrorBox, Loading, PageHead, Panel, Trans } from '../components/ui'
import { currency, da, date, dateShort, dateTime, daysLabel, monthsLabel, num, pct } from '../format'

/* Module complémentaire « Merchant Pay Crédit » côté commerçant.
   Sans abonnement : l'offre (essai gratuit, prix mensuel, ce que comprend l'abonnement, comment le score est calculé).
   Avec l'abonnement ou l'essai : un bouton « Calculer ma probabilité d'obtenir un crédit ». Le calcul lit en arrière-plan
   les transactions des 5 derniers mois (les mêmes données que pour l'entraînement du modèle) et affiche la probabilité,
   pourquoi, nos conseils, les données utilisées, la méthode (étiquette K-Means), la simulation, le financement indicatif
   et l'historique des calculs. */

const ADV_ICON = { score: Gauge, explications: ScanSearch, simulation: SlidersHorizontal, historique: LineChart, dossier: FileText, financement: HandCoins }

/** Sans accès : présentation de l'offre, essai gratuit et abonnement. */
function Offer({ data, reload }) {
  const { t } = useLang()
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState(false)
  const sub = data.abonnement
  const m = data.modele || {}
  const trial = async () => {
    setBusy(true)
    try { await api('/abonnement/essai', { method: 'POST' }); toast(t('cr.activated')); reload(); refreshAll() } catch (e) { toast(e.message) } finally { setBusy(false) }
  }
  return (
    <>
      <PageHead title={t('cr.title')} text={t('cr.text')} />
      <section className="credit-offer">
        <div className="co-main">
          <span className="co-badge"><Sparkles size={14} aria-hidden="true" /> {t('cr.product')}</span>
          <h2>{t('cr.t.title')}</h2>
          <p className="co-lead">{t('cr.t.text')}</p>
          <ul className="co-bullets">
            {['b1', 'b2', 'b3'].map((k) => <li key={k}><CheckCircle2 size={18} aria-hidden="true" /> {t(`cr.t.${k}`)}</li>)}
          </ul>
          <div className="co-price">
            <strong className="num">{da(sub.prix)}</strong>
            <span>{t('cr.t.month')}</span>
          </div>
          <p className="co-note">{sub.essai_disponible ? t('cr.t.trialNote', { n: sub.essai_jours }) : t('cr.t.trialUsed')}</p>
          <div className="co-actions">
            {sub.essai_disponible && (
              <button type="button" className="btn btn-gold btn-lg" onClick={trial} disabled={busy}>{t('cr.t.trial', { n: sub.essai_jours })}</button>
            )}
            <button type="button" className={`btn btn-lg ${sub.essai_disponible ? 'btn-on-dark' : 'btn-gold'}`} onClick={() => setConfirm(true)} disabled={busy}>
              {t('cr.t.subscribe')}
            </button>
          </div>
          <p className="co-demo">{t('cr.t.priceNote')} {t('cr.t.demo')}</p>
        </div>
        <div className="co-visual" aria-hidden="true">
          <CreditDial score={78} tone="dark" size={250} caption={t('cr.t.example')} />
          <div className="co-sample">
            <span><i className="co-dot is-lever" /> {t('cr.t.sampleLever')}</span>
            <span><i className="co-dot is-strength" /> {t('cr.t.sampleStrength')}</span>
          </div>
        </div>
      </section>

      <Panel title={t('cr.t.what')}>
      <div className="adv-grid">
        {data.offre.avantages.map((k) => {
          const Icon = ADV_ICON[k] || Sparkles
          return (
            <div className="adv" key={k}>
              <span className="adv-ic" aria-hidden="true"><Icon size={20} /></span>
              <h3>{t(`cr.adv.${k}`)}</h3>
              <p>{t(`cr.adv.${k}.p`)}</p>
            </div>
          )
        })}
      </div>
      </Panel>

      <Panel title={t('cr.how.title')} className="credit-how">
        <div className="how-cols">
          <div className="stack" style={{ gap: 10 }}>
            <p>{t('cr.how.p1')}</p>
            <p>{t('cr.how.p2', { modele: t(`cr.mn.${m.modele}`) })}</p>
            {m.test && (
              <p>{t('cr.how.p3', { n: m.jeu?.test ?? 75, acc: pct(m.test.exactitude), auc: num(m.test.auc, 2) })}</p>
            )}
            <p className="muted small">{t('cr.how.limits')}</p>
          </div>
          {m.test && (
            <dl className="how-metrics">
              <div><dt>{t('adm.cr.m.acc')}</dt><dd className="num">{pct(m.test.exactitude)}</dd></div>
              <div><dt>{t('adm.cr.m.prec')}</dt><dd className="num">{pct(m.test.precision)}</dd></div>
              <div><dt>{t('adm.cr.m.rec')}</dt><dd className="num">{pct(m.test.rappel)}</dd></div>
              <div><dt>{t('adm.cr.m.auc')}</dt><dd className="num">{num(m.test.auc, 2)}</dd></div>
            </dl>
          )}
        </div>
      </Panel>
      {confirm && <SubscribeDialog sub={sub} onClose={() => setConfirm(false)} onDone={() => { reload(); refreshAll() }} />}
    </>
  )
}

function useDebounced(value, ms = 300) {
  const [v, setV] = useState(value)
  useEffect(() => { const id = setTimeout(() => setV(value), ms); return () => clearTimeout(id) }, [value, ms])
  return v
}

function RangeField({ id, label, value, onChange, min, max, step = 1, unit, display }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="slider-row">
        <input id={id} type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))}
          aria-valuetext={display} />
        <span className="slider-value">
          <input className="input num" type="number" min={min} max={max} step={step} dir="ltr" value={value} aria-label={label}
            onChange={(e) => { const n = Number(e.target.value); if (!Number.isNaN(n)) onChange(Math.max(min, Math.min(max, n))) }} />
          {unit}
        </span>
      </div>
    </div>
  )
}

/** Simulation : trois curseurs, le modèle recalcule le score (réponse du serveur, envoyée une fois le curseur posé). */
function Simulation({ c }) {
  const { t, lang } = useLang()
  const r = c.resume || {}
  const base = useMemo(() => ({
    rej: Math.round((r.taux_rejet || 0) * 1000) / 10,
    days: Math.round(((r.jours_actifs || 0) / Math.max(1, r.jours || 1)) * 30),
    growth: 0,
  }), [r.taux_rejet, r.jours_actifs, r.jours])
  const [rej, setRej] = useState(base.rej)
  const [days, setDays] = useState(base.days)
  const [growth, setGrowth] = useState(base.growth)
  const [res, setRes] = useState(null)
  const [error, setError] = useState(null)
  const key = useDebounced(`${rej}|${days}|${growth}|${lang}`)
  const changed = rej !== base.rej || days !== base.days || growth !== base.growth
  useEffect(() => {
    const [a, b, g] = key.split('|').map(Number)
    if (a === base.rej && b === base.days && g === base.growth) { setRes(null); return undefined }
    let alive = true
    api('/credit/simulation', {
      method: 'POST',
      body: {
        taux_rejet: a !== base.rej ? a / 100 : null,
        jours_actifs_mois: b !== base.days ? b : null,
        hausse_ca_pct: g !== base.growth ? g : null,
      },
    }).then((d) => { if (alive) { setRes(d); setError(null) } }).catch((e) => alive && setError(e))
    return () => { alive = false }
  }, [key, base])
  const score = res && changed ? res.score : c.score
  const diff = res && changed ? res.ecart : 0
  const reset = () => { setRej(base.rej); setDays(base.days); setGrowth(base.growth) }
  const unitDays = t('cr.sim.daysUnit')
  return (
    <Panel title={t('cr.sim.title')} subtitle={t('cr.sim.sub')} className="credit-sim" id="simulation">
      <div className="csim-cols">
        <div className="stack" style={{ gap: 14 }}>
          <RangeField id="sim-rej" label={t('cr.sim.reject')} value={rej} onChange={setRej} min={0} max={40} step={0.5} unit="%" display={pct(rej / 100, 1)} />
          <RangeField id="sim-days" label={t('cr.sim.days')} value={days} onChange={setDays} min={0} max={30} unit={unitDays} display={`${days} ${unitDays}`} />
          <RangeField id="sim-growth" label={t('cr.sim.growth')} value={growth} onChange={setGrowth} min={-50} max={100} step={5} unit="%" display={`${growth} %`} />
          <ErrorBox error={error} />
        </div>
        <div className="csim-result" aria-live="polite">
          <span className="csim-label">{t('cr.sim.result')}</span>
          <CreditDial score={score} tone="light" size={190} animate={false} caption={t(`cr.band.${bandOf(score)}`)} />
          <span className={`csim-delta ${diff > 0 ? 'up' : diff < 0 ? 'down' : ''}`}>
            {changed ? t('cr.sim.delta', { d: `${diff > 0 ? '+' : diff < 0 ? '−' : ''}${Math.abs(diff)} ${t('cr.ptsUnit')}` }) : t('cr.sim.today')}
          </span>
          {changed && res && (res.credit_accorde ? 1 : 0) !== (c.credit_accorde ? 1 : 0) && (
            <span className="csim-flip">{t(res.credit_accorde ? 'cr.sim.flipUp' : 'cr.sim.flipDown')}</span>
          )}
          {changed && <button type="button" className="link-btn" onClick={reset}>{t('cr.sim.reset')}</button>}
        </div>
      </div>
    </Panel>
  )
}

const DURATIONS = [3, 6, 9, 12, 18, 24, 36, 48, 60]

/** Financement indicatif et demande transmise à la banque, avec la liste des demandes et leur réponse. */
function Financing({ c, demandes, reload }) {
  const { t } = useLang()
  const f = c.financement
  const pending = (demandes || []).find((d) => d.status === 'en_attente')
  const [montant, setMontant] = useState(f?.montant || 500_000)
  const [duree, setDuree] = useState(() => DURATIONS.find((d) => d >= (f?.duree_mois || 12)) || 12)
  const [objet, setObjet] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const valid = montant >= 50_000 && montant <= 50_000_000
  const send = async (e) => {
    e.preventDefault()
    if (!valid) { setError(new Error(t('cr.req.range', { min: da(50_000), max: da(50_000_000) }))); return }
    setBusy(true)
    setError(null)
    try {
      await api('/credit/demandes', { method: 'POST', body: { montant: Math.round(montant), duree_mois: duree, objet } })
      toast(t('cr.req.sent'))
      setObjet('')
      reload()
    } catch (err) { setError(err) } finally { setBusy(false) }
  }
  const cancel = async (id) => {
    setBusy(true)
    try { await api(`/credit/demandes/${id}/annuler`, { method: 'POST' }); reload() } catch (err) { toast(err.message) } finally { setBusy(false) }
  }
  return (
    <Panel title={t('cr.fin.title')} id="financement" className="credit-fin">
      {f ? (
        <div className="fin-offer">
          <p><Trans k="cr.fin.text" vars={{ montant: <strong className="num">{da(f.montant)}</strong>, part: pct(f.part_prelevee), duree: monthsLabel(f.duree_mois) }} /></p>
          <p className="small muted">{t('cr.fin.note', { encaisse: da(f.encaisse_mensuel) })}</p>
        </div>
      ) : <p className="muted">{t('cr.fin.none')}</p>}

      <h3 className="sub-h">{t('cr.req.title')}</h3>
      <p className="small muted" style={{ marginBottom: 12 }}>{t('cr.req.sub')}</p>
      {pending ? (
        <div className="req-pending">
          <CalendarClock size={18} aria-hidden="true" />
          <div>
            <strong>{t('cr.req.pending')}</strong>
            <span>{t('cr.req.line', { montant: da(pending.amount_da), duree: monthsLabel(pending.duration_months) })}</span>
          </div>
          <button type="button" className="btn btn-small" onClick={() => cancel(pending.id)} disabled={busy}>{t('cr.req.cancel')}</button>
        </div>
      ) : (
        <form className="req-form" onSubmit={send} noValidate>
          <div className="field">
            <label htmlFor="req-amount">{t('cr.req.amount', { cur: currency() })}</label>
            <input id="req-amount" className="input num" type="number" dir="ltr" min={50000} max={50000000} step={10000}
              value={montant} onChange={(e) => setMontant(Number(e.target.value))} aria-invalid={!valid} />
          </div>
          <div className="field">
            <label htmlFor="req-duration">{t('cr.req.duration')}</label>
            <select id="req-duration" className="input" value={duree} onChange={(e) => setDuree(Number(e.target.value))}>
              {DURATIONS.map((d) => <option key={d} value={d}>{monthsLabel(d)}</option>)}
            </select>
          </div>
          <div className="field span-2">
            <label htmlFor="req-purpose">{t('cr.req.purpose')}</label>
            <input id="req-purpose" className="input" maxLength={300} value={objet} placeholder={t('cr.req.purposePh')} onChange={(e) => setObjet(e.target.value)} />
          </div>
          {c.avis !== 'favorable' && <p className="req-warn span-2"><CircleAlert size={16} aria-hidden="true" /> {t(c.avis === 'verification' ? 'cr.req.warnCheck' : 'cr.req.warnLow')}</p>}
          <ErrorBox error={error} />
          <div className="span-2">
            <button type="submit" className="btn btn-primary" disabled={busy}><HandCoins size={16} aria-hidden="true" /> {t('cr.req.send')}</button>
          </div>
        </form>
      )}

      {demandes?.length > 0 && (
        <>
          <h3 className="sub-h">{t('cr.req.list')}</h3>
          <ul className="req-list">
            {demandes.map((d) => (
              <li key={d.id}>
                <div className="req-main">
                  <strong className="num">{t('cr.req.line', { montant: da(d.amount_da), duree: monthsLabel(d.duration_months) })}</strong>
                  <span className={`req-status st-${d.status}`}>{t(`cr.req.st.${d.status}`)}</span>
                </div>
                <span className="small muted">{dateTime(d.created_at)}{d.purpose ? ` — ${d.purpose}` : ''}</span>
                {d.admin_note && <span className="req-note">{t('cr.req.note', { note: d.admin_note })}</span>}
              </li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  )
}


const reducedMotion = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
const STEPS = ['collecte', 'agregation', 'normalisation', 'modele']

/** Les quatre étapes du calcul, avec les vrais chiffres lus dans la base (nombre de transactions, période…). */
function Steps({ step, collecte, credit, dark = true }) {
  const { t } = useLang()
  const detail = (k) => {
    if (!collecte) return t(`calc.s.${k}.idle`)
    if (k === 'collecte') return t('calc.s.collecte.d', { n: num(collecte.transactions), a: date(collecte.debut), b: date(collecte.fin) })
    if (k === 'agregation') return t('calc.s.agregation.d', { n: collecte.indicateurs, j: num(collecte.jours_actifs), d: num(collecte.jours) })
    if (k === 'normalisation') return t('calc.s.normalisation.d', { n: num(collecte.reference.commercants), c: num(collecte.reference.categorie), cat: collecte.categorie })
    return credit?.score == null ? t('calc.s.modele.none') : t('calc.s.modele.d', { p: `${credit.score} %` })
  }
  return (
    <ol className={`calc-steps ${dark ? 'on-dark' : ''}`}>
      {STEPS.map((k, i) => {
        const state = step > i ? 'done' : step === i ? 'running' : 'todo'
        return (
          <li key={k} className={`is-${state}`}>
            <span className="cs-ic" aria-hidden="true">
              {state === 'done' ? <CheckCircle2 size={18} /> : state === 'running' ? <LoaderCircle size={18} className="spin" /> : <span className="cs-n">{i + 1}</span>}
            </span>
            <span className="cs-text">
              <strong>{t(`calc.s.${k}`)}</strong>
              <span>{state === 'todo' && !collecte ? t(`calc.s.${k}.idle`) : state === 'running' && !collecte ? t('calc.reading') : detail(k)}</span>
            </span>
            <span className="sr-only">{t(`calc.state.${state}`)}</span>
          </li>
        )
      })}
    </ol>
  )
}

/** Bandeau principal : le bouton de calcul, les étapes pendant le calcul, puis la probabilité et l'étiquette. */
function CalcHero({ cur, phase, step, onRun, stale }) {
  const { t } = useLang()
  const c = cur?.credit
  const col = cur?.collecte
  const calc = cur?.calcul
  const showResult = phase === 'done' && c && c.score != null
  const running = phase === 'running'
  return (
    <section className={`hero-card calc-hero ${showResult ? 'has-result' : ''}`} id="resultat" aria-labelledby="calc-title" aria-busy={running}>
      <div className="calc-cols">
        <div className="calc-main">
          {!showResult ? (
            <>
              <span className="calc-kicker"><Sparkles size={14} aria-hidden="true" /> {t('calc.kicker')}</span>
              <h2 id="calc-title">{t('calc.title')}</h2>
              <p className="calc-lead">{t('calc.lead')}</p>
              <ul className="calc-reads">
                {[['tx', ReceiptText], ['status', ListChecks], ['days', CalendarDays], ['channels', CreditCard]].map(([k, Icon]) => (
                  <li key={k}><Icon size={15} aria-hidden="true" /> {t(`calc.reads.${k}`)}</li>
                ))}
              </ul>
              <button type="button" className="btn btn-gold btn-lg calc-btn" onClick={onRun} disabled={running}>
                {running ? <LoaderCircle size={18} className="spin" aria-hidden="true" /> : <Gauge size={18} aria-hidden="true" />}
                {running ? t('calc.running') : t('calc.btn')}
              </button>
              <p className="calc-note">{t('calc.note')}</p>
            </>
          ) : (
            <div className="calc-result">
              <CreditDial score={c.score} tone="dark" size={236} unit="pct" caption={t(`cr.band.${c.tranche}`)} />
              <div className="calc-verdict">
                <span className="calc-kicker">{t('calc.res.prob')}</span>
                <h2 id="calc-title">{t(`cr.avis.${c.avis}`)}</h2>
                <p className="calc-label">
                  <code>credit_accorde = {c.credit_accorde}</code>
                  <span>{t(c.credit_accorde ? 'calc.res.l1' : 'calc.res.l0')}</span>
                </p>
                <p className="calc-on">{t('calc.res.on', { d: dateTime(calc.date), n: num(col?.transactions ?? calc.transactions), a: date(col?.debut || c.fenetre[0]), b: date(col?.fin || c.fenetre[1]) })}</p>
                {stale > 0 && <p className="calc-stale"><CircleAlert size={15} aria-hidden="true" /> {t('calc.res.stale', { n: num(stale) })}</p>}
                <div className="ch-actions">
                  <button type="button" className="btn btn-gold" onClick={onRun}><RefreshCw size={16} aria-hidden="true" /> {t('calc.again')}</button>
                  <Link className="btn btn-on-dark" to="/impression/credit"><Printer size={16} aria-hidden="true" /> {t('cr.print')}</Link>
                  {c.avis === 'favorable' && <a className="btn btn-on-dark" href="#financement"><HandCoins size={16} aria-hidden="true" /> {t('cr.req.title')}</a>}
                </div>
              </div>
            </div>
          )}
        </div>
        <div className="calc-side">
          <h3 className="calc-side-h">{showResult ? t('calc.done') : t('calc.how')}</h3>
          <Steps step={showResult ? 4 : running ? step : -1} collecte={running || showResult ? col : null} credit={c} />
        </div>
      </div>
    </section>
  )
}

/** Pourquoi ce résultat : la phrase d'explication, ce qui freine et ce qui soutient la probabilité. */
function Why({ c }) {
  const { t } = useLang()
  const e = c.explications || { leviers: [], forces: [], vigilance: [] }
  const top = (l) => l.slice(0, 2).map((x) => t(`cr.f.${x.indicateur}`).toLowerCase()).join(t('calc.and'))
  const sentence = c.avis === 'verification' ? t('calc.why.verif')
    : c.credit_accorde ? t('calc.why.fav', { forces: e.forces.length ? top(e.forces) : t('calc.why.overall') })
      : t('calc.why.def', { leviers: e.leviers.length ? top(e.leviers) : t('calc.why.overall') })
  return (
    <Panel title={t('calc.why')} subtitle={t('calc.whySub')} id="pourquoi">
      <p className="why-lead">{sentence}</p>
      {c.verification && <FlagList alertes={c.alertes.filter((a) => a === 'montants_ronds' || a === 'activite_nocturne')} long />}
      <div className="grid grid-2 why-cols" style={{ alignItems: 'start' }}>
        <div>
          <h3 className="sub-h">{t('cr.levers')}</h3>
          <p className="small muted">{t('cr.leversSub')}</p>
          {e.leviers.length ? <ExplainList items={e.leviers} kind="lever" /> : <p className="muted small">{t('cr.noLevers')}</p>}
        </div>
        <div>
          <h3 className="sub-h">{t('cr.strengths')}</h3>
          <p className="small muted">{t('cr.strengthsSub')}</p>
          {e.forces.length ? <ExplainList items={e.forces} kind="strength" /> : <p className="muted small">{t('cr.noStrengths')}</p>}
        </div>
      </div>
    </Panel>
  )
}

/** Nos conseils : un plan d'action ordonné selon le gain attendu, adapté au niveau de probabilité. */
function Advice({ c }) {
  const { t } = useLang()
  const e = c.explications || { leviers: [], forces: [], vigilance: [] }
  const plan = c.plan
  const tier = c.score < 50 ? 'low' : c.score < 60 ? 'mid' : 'high'
  const steps = tier === 'high' ? e.vigilance : e.leviers.slice(0, 3)
  return (
    <Panel title={t('calc.adv')} subtitle={t(`calc.adv.${tier}.sub`)} id="conseils" className={`advice tier-${tier}`}>
      <div className="adv-head">
        <span className="adv-head-ic" aria-hidden="true"><Target size={20} /></span>
        <div>
          <strong>{t(`calc.adv.${tier}.title`)}</strong>
          <p>
            {plan && plan.gain > 0 && tier !== 'high'
              ? t('calc.adv.plan', { n: plan.indicateurs.length, a: `${c.score} %`, b: `${plan.score} %` })
              : t(`calc.adv.${tier}.text`)}
          </p>
        </div>
      </div>
      {steps.length > 0 && (
        <ol className="adv-steps">
          {steps.map((x) => (
            <li key={x.indicateur}>
              <div className="as-top">
                <strong>{t(`cr.f.${x.indicateur}`)}</strong>
                {x.points != null && <span className="as-gain num">{t('cr.pts', { n: x.points })}</span>}
              </div>
              <p className="as-vals">
                <span>{t('calc.adv.today', { v: fmtIndicator(x.indicateur, x.valeur, t) })}</span>
                <span>{t('calc.adv.target', { v: fmtIndicator(x.indicateur, x.repere, t) })}</span>
              </p>
              <p className="as-tip">{t(`cr.tip.${x.indicateur}`)}</p>
            </li>
          ))}
        </ol>
      )}
      {tier === 'high' && e.forces.length > 0 && (
        <p className="adv-keep"><CheckCircle2 size={16} aria-hidden="true" /> {t('calc.adv.keep', { list: e.forces.slice(0, 3).map((x) => t(`cr.f.${x.indicateur}`).toLowerCase()).join(', ') })}</p>
      )}
      <ul className="adv-extra">
        {c.statut === 'provisoire' && <li><CalendarClock size={16} aria-hidden="true" /> {t('calc.adv.prov')}</li>}
        {c.verification && <li><ShieldQuestion size={16} aria-hidden="true" /> {t('calc.adv.verif')}</li>}
        {c.financement && <li><HandCoins size={16} aria-hidden="true" /> <span>{t('calc.adv.fin', { montant: da(c.financement.montant) })} <a href="#financement">{t('calc.adv.finLink')}</a></span></li>}
        <li><SlidersHorizontal size={16} aria-hidden="true" /> <span>{t('calc.adv.sim')} <a href="#simulation">{t('calc.adv.simLink')}</a></span></li>
        {['g1', 'g2', 'g3'].map((k) => <li key={k}><ListChecks size={16} aria-hidden="true" /> {t(`calc.adv.${k}`)}</li>)}
      </ul>
    </Panel>
  )
}

const THEMES = ['volume', 'qualite', 'regularite', 'recent', 'canaux', 'controle']
const STATUS_ORDER = ['Accepted', 'Declined', 'Cancelled', 'Refunded']

function PosTrack({ x }) {
  const { t } = useLang()
  if (x.theme === 'controle') {
    return x.etat === 'alerte'
      ? <span className="pos-flag is-alert"><CircleAlert size={14} aria-hidden="true" /> {t('calc.pos.alert')}</span>
      : <span className="pos-flag"><CheckCircle2 size={14} aria-hidden="true" /> {t('calc.pos.control')}</span>
  }
  if (x.position == null) return <span className="muted small">{t(x.etat === 'egal' ? 'calc.pos.same' : 'calc.pos.none')}</span>
  const left = ((x.position + 0.5) / 2) * 100
  return (
    <span className={`pos-track st-${x.etat}`} role="img" aria-label={t('calc.pos.aria', { etat: t(`calc.etat.${x.etat}`) })}>
      <i className="m-ko" /><i className="m-ok" /><b style={{ left: `${left}%` }} />
    </span>
  )
}

/** Les données utilisées : ce que le calcul a lu, puis les 20 indicateurs comparés aux deux profils médians. */
function DataUsed({ c, col }) {
  const { t } = useLang()
  const { status, channel } = useTheme()
  const rows = c.donnees || []
  const maxImp = Math.max(1e-9, ...rows.map((x) => Math.max(0, x.importance || 0)))
  const total = col?.transactions || 0
  return (
    <Panel title={t('calc.data')} subtitle={t('calc.dataSub', { n: rows.length })} id="donnees">
      {col && (
        <div className="read-grid">
          <div className="read-cell"><span>{t('calc.data.period')}</span><strong>{t('calc.data.periodV', { a: dateShort(col.debut), b: date(col.fin) })}</strong><small>{daysLabel(col.jours)}</small></div>
          <div className="read-cell"><span>{t('calc.data.tx')}</span><strong className="num">{num(col.transactions)}</strong><small>{t('calc.data.days', { n: num(col.jours_actifs) })}</small></div>
          <div className="read-cell"><span>{t('calc.data.collected')}</span><strong className="num">{da(col.statuts.Accepted.montant)}</strong><small>{t('calc.data.accepted', { n: num(col.statuts.Accepted.nb) })}</small></div>
          <div className="read-cell"><span>{t('calc.data.ref')}</span><strong className="num">{num(col.reference.commercants)}</strong><small>{t('calc.data.refCat', { n: num(col.reference.categorie), cat: col.categorie })}</small></div>
          <div className="read-cell span-2">
            <span>{t('calc.data.status')}</span>
            <div className="seg-bar" role="img" aria-label={STATUS_ORDER.map((k) => `${t(`calc.st.${k}`)} ${num(col.statuts[k].nb)}`).join(', ')}>
              {STATUS_ORDER.filter((k) => col.statuts[k].nb > 0).map((k) => <i key={k} style={{ flexGrow: col.statuts[k].nb, background: status(k)?.color }} />)}
            </div>
            <ul className="seg-legend">
              {STATUS_ORDER.map((k) => <li key={k}><i style={{ background: status(k)?.color }} aria-hidden="true" />{t(`calc.st.${k}`)} <strong className="num">{num(col.statuts[k].nb)}</strong><small>{pct(total ? col.statuts[k].nb / total : 0, 1)}</small></li>)}
            </ul>
          </div>
          <div className="read-cell span-2">
            <span>{t('calc.data.channels')}</span>
            <div className="seg-bar" role="img" aria-label={col.canaux.map((x) => `${x.libelle} ${pct(x.part)}`).join(', ')}>
              {col.canaux.map((x) => <i key={x.canal} style={{ flexGrow: x.nb, background: channel(x.canal) }} />)}
            </div>
            <ul className="seg-legend">
              {col.canaux.map((x) => <li key={x.canal}><i style={{ background: channel(x.canal) }} aria-hidden="true" />{x.libelle} <strong className="num">{pct(x.part)}</strong></li>)}
            </ul>
          </div>
        </div>
      )}
      <div className="table-wrap">
        <table className="table data-table">
          <thead>
            <tr>
              <th>{t('calc.th.ind')}</th>
              <th className="amount">{t('calc.th.you')}</th>
              <th className="amount">{t('calc.th.fav')}</th>
              <th className="amount">{t('calc.th.unfav')}</th>
              <th>{t('calc.th.pos')}</th>
              <th>{t('calc.th.weight')}</th>
            </tr>
          </thead>
          {THEMES.map((th) => {
            const list = rows.filter((x) => x.theme === th)
            if (!list.length) return null
            return (
              <tbody key={th}>
                <tr className="theme-row"><th colSpan={6} scope="colgroup">{t(`calc.theme.${th}`)}</th></tr>
                {list.map((x) => (
                  <tr key={x.indicateur}>
                    <td>
                      <span className="dt-name">{t(`cr.f.${x.indicateur}`)}</span>
                      {x.kmeans && <span className="km-tag" title={t('calc.kmeansHelp')}>{t('calc.kmeansTag')}</span>}
                    </td>
                    <td className="amount num" data-label={t('calc.th.you')}><strong>{fmtIndicator(x.indicateur, x.valeur, t)}</strong></td>
                    <td className="amount num muted" data-label={t('calc.th.fav')}>{fmtIndicator(x.indicateur, x.repere, t)}</td>
                    <td className="amount num muted" data-label={t('calc.th.unfav')}>{fmtIndicator(x.indicateur, x.repere_refuse, t)}</td>
                    <td data-label={t('calc.th.pos')}><PosTrack x={x} /></td>
                    <td data-label={t('calc.th.weight')}>
                      <span className="imp-bar" role="img" aria-label={t('calc.weightAria', { n: pct(Math.max(0, x.importance || 0) / maxImp) })}>
                        <i style={{ width: `${(Math.max(0, x.importance || 0) / maxImp) * 100}%` }} />
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            )
          })}
        </table>
      </div>
      <p className="pos-legend small muted">
        <span className="pl-key"><i className="m-ko" aria-hidden="true" /> {t('calc.legend.ko')}</span>
        <span className="pl-key"><i className="m-ok" aria-hidden="true" /> {t('calc.legend.ok')}</span>
        <span className="pl-key"><b aria-hidden="true" /> {t('calc.legend.you')}</span>
        <span>{t('calc.legend.weight')}</span>
      </p>
    </Panel>
  )
}

const PAIRS = [['ca_mensuel_rel', 'taux_rejet_rel'], ['ca_mensuel_rel', 'jours_actifs_rel'], ['jours_actifs_rel', 'taux_rejet_rel']]

/** Comment « credit_accorde » est obtenu : les trois étapes de l'étiquette, le nuage K-Means et la place du commerçant. */
function Method({ c, model }) {
  const { t } = useLang()
  const { data: seg } = useApi('/credit/segmentation')
  const [pair, setPair] = useState(0)
  const you = c.segmentation
  const [x, y] = PAIRS[pair]
  const differ = you && you.etiquette !== c.credit_accorde
  return (
    <Panel title={t('calc.how.title')} subtitle={t('calc.how.sub')} id="methode">
      <ol className="method-steps">
        {['h1', 'h2', 'h3', 'h4'].map((k) => (
          <li key={k}><strong>{t(`calc.${k}.t`)}</strong><p>{t(`calc.${k}.p`, { n: seg?.commercants ?? 300 })}</p></li>
        ))}
      </ol>
      <div className="method-cols">
        <div className="method-chart">
          <div className="segmented small" role="group" aria-label={t('calc.seg.axes')}>
            {PAIRS.map(([a, b], i) => (
              <button key={a + b} type="button" aria-pressed={pair === i} onClick={() => setPair(i)}>{t(`calc.seg.short.${a}`)} × {t(`calc.seg.short.${b}`)}</button>
            ))}
          </div>
          {seg?.disponible ? <SegmentationScatter seg={seg} you={you} x={x} y={y} /> : <Loading />}
        </div>
        <div className="method-side">
          {you && (
            <div className={`seg-you g-${you.groupe}`}>
              <strong>{t('calc.seg.place', { g: t(`calc.seg.${you.groupe}`) })}</strong>
              <p>{t(differ ? 'calc.seg.differ' : 'calc.seg.agree')}</p>
            </div>
          )}
          {seg?.disponible && (
            <p className="small muted">{t('calc.seg.stats', { n: num(seg.commercants), acc: pct(seg.accord_kmeans) })}</p>
          )}
          {model?.test && (
            <dl className="how-metrics compact">
              <div><dt>{t('adm.cr.m.acc')}</dt><dd className="num">{pct(model.test.exactitude)}</dd></div>
              <div><dt>{t('adm.cr.m.auc')}</dt><dd className="num">{num(model.test.auc, 2)}</dd></div>
            </dl>
          )}
          {model?.test && <p className="small muted">{t('calc.modelLine', { nom: t(`cr.mn.${model.modele}`), n: model.jeu?.test ?? 75 })}</p>}
        </div>
      </div>
    </Panel>
  )
}

/** Évolution mensuelle et liste des derniers calculs. */
function History({ c, calcs }) {
  const { t } = useLang()
  return (
    <Panel title={t('cr.history')} subtitle={t('cr.historySub')} id="historique">
      {c.historique?.length > 1 ? <CreditHistoryChart points={c.historique} /> : (
        <div className="hist-empty"><LineChart size={26} aria-hidden="true" /><p>{t('cr.historyShort')}</p></div>
      )}
      {calcs?.length > 0 && (
        <>
          <h3 className="sub-h">{t('calc.hist.list')}</h3>
          <ul className="calc-list">
            {calcs.map((k) => (
              <li key={k.id}>
                <span className="cl-date">{dateTime(k.date)}</span>
                <strong className="num">{k.score == null ? '—' : `${k.score} %`}</strong>
                <AvisPill avis={k.avis} statut={k.statut} score={k.score} />
                <span className="small muted">{t('calc.hist.tx', { n: num(k.transactions) })}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  )
}

/** État de l'abonnement dans l'en-tête de la page (jours d'essai restants ou abonnement actif). */
function SubChip({ sub }) {
  const { t } = useLang()
  const text = sub.statut === 'essai' ? t('cr.trialLeft', { n: sub.jours_restants ?? 0 })
    : sub.statut === 'resilie' ? t('cr.endsOn', { d: date(sub.fin_acces || sub.fin_periode || sub.fin_essai) })
      : t('cr.active')
  return (
    <>
      <span className={`sub-chip st-${sub.statut}`}><Sparkles size={14} aria-hidden="true" /> {text}</span>
      <Link className="btn btn-small" to="/profil#abonnement">{t('cr.manage')}</Link>
    </>
  )
}

/** Résumé du dernier calcul, rédigé avec les libellés de la page (langue de l'interface). */
export function creditSummary(t, cur) {
  const base = { titre: t('sum.cr.title'), points_titre: t('sum.cr.points') }
  const c = cur?.credit
  if (!c) return { ...base, sous_titre: '', paragraphes: [t('sum.cr.none')], points: [] }
  const col = cur.collecte || {}
  if (c.score == null) return { ...base, sous_titre: dateTime(cur.calcul.date), paragraphes: [t('sum.cr.wait', { n: daysLabel(c.jours_manquants ?? 30) })], points: [] }
  const e = c.explications || {}
  const names = (l) => l.slice(0, 3).map((x) => t(`cr.f.${x.indicateur}`).toLowerCase()).join(', ')
  const paras = [t('sum.cr.main', {
    d: date(cur.calcul.date), p: `${c.score} %`, avis: t(`sum.cr.avis.${c.avis}`), n: num(col.transactions ?? cur.calcul.transactions),
    a: date(col.debut || c.fenetre[0]), b: date(col.fin || c.fenetre[1]),
  })]
  paras.push(t(c.credit_accorde ? 'sum.cr.label1' : 'sum.cr.label0'))
  if (c.statut === 'provisoire') paras.push(t('sum.cr.prov'))
  if (e.forces?.length) paras.push(t('sum.cr.helps', { list: names(e.forces) }))
  if (e.leviers?.length) paras.push(t('sum.cr.holds', { list: names(e.leviers) }))
  if (c.plan?.gain > 0) paras.push(t('sum.cr.plan', { p: `${c.plan.score} %` }))
  if (c.financement) paras.push(t('sum.cr.fin', { montant: da(c.financement.montant), n: monthsLabel(c.financement.duree_mois) }))
  paras.push(t('sum.cr.disclaimer'))
  const points = [...(e.leviers || []).slice(0, 3), ...(e.vigilance || []).slice(0, 2)].map((x) => t(`cr.tip.${x.indicateur}`))
  return { ...base, sous_titre: dateTime(cur.calcul.date), paragraphes: paras, points: [...new Set(points)].length ? [...new Set(points)] : [t('sum.cr.keep')] }
}

const NAV = ['resultat', 'conseils', 'donnees', 'methode', 'simulation', 'financement', 'historique']

function Score({ data, reload }) {
  const { t } = useLang()
  const [result, setResult] = useState(null)
  const [phase, setPhase] = useState(data.credit ? 'done' : 'idle')
  const [step, setStep] = useState(0)
  const timers = useRef([])
  useEffect(() => () => timers.current.forEach(clearTimeout), [])
  const stored = data.credit ? { calcul: data.dernier_calcul, credit: data.credit, collecte: data.collecte } : null
  const live = result || (phase === 'done' ? stored : null)
  const cur = phase === 'running' ? (result || null) : live
  const run = async () => {
    timers.current.forEach(clearTimeout)
    timers.current = []
    setResult(null)
    setPhase('running')
    setStep(0)
    try {
      const r = await api('/credit/calcul', { method: 'POST' })
      setResult(r)
      if (reducedMotion()) { setStep(4); setPhase('done'); reload(); return }
      // Les étapes se cochent une à une avec les vrais chiffres, puis le résultat s'affiche
      ;[1, 2, 3, 4].forEach((k, i) => {
        timers.current.push(setTimeout(() => {
          setStep(k)
          if (k === 4) { setPhase('done'); reload(); document.getElementById('resultat')?.focus?.() }
        }, 420 * (i + 1)))
      })
    } catch (e) {
      setPhase(data.credit ? 'done' : 'idle')
      toast(e.message)
    }
  }
  const c = live?.credit
  const ready = phase === 'done' && c && c.score != null && c.statut !== 'insuffisant'
  const m = data.modele || {}
  const calcs = result?.calculs || data.calculs
  return (
    <>
      <PageHead title={t('cr.title')} text={t('cr.text')}>
        <div className="ph-actions">
          <SubChip sub={data.abonnement} />
          {phase === 'done' && c && <SummaryButton build={() => creditSummary(t, live)} />}
        </div>
      </PageHead>
      <div className="stack credit-page">
        <CalcHero cur={cur} phase={phase} step={step} onRun={run} stale={result ? 0 : data.nouvelles_transactions} />
        {phase === 'done' && c && (c.score == null || c.statut === 'insuffisant') && (
          <div className="panel empty credit-wait">
            <CalendarClock size={28} aria-hidden="true" />
            <h2>{t('cr.insufficient.title')}</h2>
            <p>{t('cr.insufficient.text', { n: daysLabel(c?.jours_manquants ?? 30) })}</p>
          </div>
        )}
        {ready && (
          <>
            <nav className="credit-subnav" aria-label={t('calc.nav.label')}>
              {NAV.map((k) => <a key={k} href={`#${k}`}>{t(`calc.nav.${k}`)}</a>)}
            </nav>
            {c.verification && (
              <div className="credit-alert is-verif" role="note">
                <ShieldQuestion size={20} aria-hidden="true" />
                <div><strong>{t('cr.avis.verification')}</strong><p>{t('cr.verifText')}</p></div>
              </div>
            )}
            {c.statut === 'provisoire' && (
              <div className="credit-alert is-prov" role="note">
                <CalendarClock size={20} aria-hidden="true" />
                <div><strong>{t('cr.rel.moyenne')}</strong><FlagList alertes={c.alertes.filter((a) => a === 'historique_court' || a === 'peu_de_transactions')} long /></div>
              </div>
            )}
            <div className="grid grid-2" style={{ alignItems: 'start' }}>
              <Why c={c} />
              <Advice c={c} />
            </div>
            <DataUsed c={c} col={live.collecte} />
            <Method c={c} model={m} />
            <div className="grid grid-2" style={{ alignItems: 'start' }}>
              <Simulation c={c} />
              <Financing c={c} demandes={data.demandes} reload={reload} />
            </div>
            <div className="grid grid-main-side" style={{ alignItems: 'start' }}>
              <History c={c} calcs={calcs} />
              <Panel title={t('cr.lim.title')} actions={<BookOpenCheck size={20} aria-hidden="true" style={{ color: 'var(--brand)' }} />}>
                <ul className="lim-list">{[1, 2, 3, 4].map((i) => <li key={i}>{t(`cr.lim.${i}`)}</li>)}</ul>
                <p className="small muted" style={{ marginTop: 12 }}>
                  {t('cr.model', { nom: t(`cr.mn.${m.modele}`), v: m.version, d: dateTime(m.entraine_le) })}
                </p>
              </Panel>
            </div>
          </>
        )}
      </div>
    </>
  )
}

export default function Credit() {
  const { data, error, loading, reload } = useApi('/credit')
  if (!data) return loading ? <Loading /> : <ErrorBox error={error} />
  return data.abonnement.acces ? <Score data={data} reload={reload} /> : <Offer data={data} reload={reload} />
}
