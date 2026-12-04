import { useEffect, useMemo, useState } from 'react'
import { BadgeCheck, CheckCircle2, X, XCircle } from 'lucide-react'
import { api, refreshAll, toast, useApi } from '../../api'
import { useLang } from '../../i18n'
import { CreditHistoryChart } from '../../components/charts'
import { AvisPill, BANDS, CreditDial, ExplainList, FlagList, bandOf, fmtIndicator } from '../../components/CreditKit'
import { ErrorBox, Loading, Modal, PageHead, Panel } from '../../components/ui'
import { da, date, dateTime, monthsLabel, num, pct } from '../../format'

/* Espace administrateur (banque, SATIM) : le portefeuille noté, les demandes de financement à décider,
   les abonnements Merchant Pay Crédit et la fiche du modèle (données, étiquette K-Means, comparaison, test, contrôles). */

const BAND_FILL = { defavorable: 'var(--critical)', a_etudier: 'var(--gold)', favorable: 'var(--brand-2)', tres_favorable: 'var(--good)' }

function Kpi({ label, value, sub }) {
  return (
    <div className="stat">
      <div className="label">{label}</div>
      <div className="value num">{value}</div>
      {sub && <div className="delta">{sub}</div>}
    </div>
  )
}

function ScoreCell({ score }) {
  if (score == null) return <span className="muted">—</span>
  const band = bandOf(score)
  return (
    <span className="score-cell">
      <strong className="num">{score}</strong>
      <span className="score-bar" aria-hidden="true"><i style={{ width: `${score}%`, background: BAND_FILL[band] }} /></span>
    </span>
  )
}

/** Décision sur une demande de financement : accord (message facultatif) ou refus (motif obligatoire), envoyée par e-mail. */
function DecisionDialog({ req, decision, onClose, onDone }) {
  const { t } = useLang()
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const refuse = decision === 'refusee'
  const submit = async () => {
    if (refuse && !note.trim()) { setError(new Error(t('adm.cr.reasonPh'))); return }
    setBusy(true); setError(null)
    try {
      await api(`/admin/credit/demandes/${req.id}/decision`, { method: 'POST', body: { decision, note } })
      toast(t('adm.cr.decided'))
      onDone()
      onClose()
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  return (
    <Modal title={t(refuse ? 'adm.cr.decline' : 'adm.cr.approve')} onClose={onClose} labelledBy="decision-title" actions={(
      <>
        <button type="button" className="btn" onClick={onClose}>{t('common.cancel')}</button>
        <button type="button" className={`btn ${refuse ? 'btn-danger' : 'btn-primary'}`} onClick={submit} disabled={busy}>{t('adm.cr.confirm')}</button>
      </>
    )}>
      <p style={{ marginBottom: 12 }}>
        <strong>{req.business_name}</strong> — {t('cr.req.line', { montant: da(req.amount_da), duree: monthsLabel(req.duration_months) })}
      </p>
      <div className="field">
        <label htmlFor="decision-note">{t(refuse ? 'adm.cr.reason' : 'adm.cr.note')}</label>
        <textarea id="decision-note" className="input" rows={3} dir="auto" maxLength={500} value={note}
          placeholder={t(refuse ? 'adm.cr.reasonPh' : 'adm.cr.notePh')} onChange={(e) => setNote(e.target.value)} />
      </div>
      <ErrorBox error={error} />
    </Modal>
  )
}

function Requests({ items, onDecide, onOpen }) {
  const { t } = useLang()
  if (!items.length) return <p className="muted">{t('adm.cr.noRequests')}</p>
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>{t('adm.cr.col.merchant')}</th><th>{t('adm.cr.col.request')}</th><th>{t('adm.cr.col.score')}</th>
            <th>{t('adm.cr.col.model')}</th><th>{t('adm.cr.col.date')}</th><th>{t('adm.cr.col.status')}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((r) => (
            <tr key={r.id}>
              <td>
                <button type="button" className="link-btn strong-name" onClick={() => onOpen(r.merchant_id)}>{r.business_name}</button>
                <span className="small muted cell-sub">{r.city}</span>
              </td>
              <td>
                <strong className="num">{da(r.amount_da)}</strong>
                <span className="small muted cell-sub">{monthsLabel(r.duration_months)}{r.purpose ? ` — ${r.purpose}` : ''}</span>
              </td>
              <td><ScoreCell score={r.score} /></td>
              <td><AvisPill avis={r.model_decision ? 'favorable' : 'defavorable'} score={r.score} /></td>
              <td className="num small">{dateTime(r.created_at)}</td>
              <td>
                {r.status === 'en_attente' ? (
                  <span className="row-actions">
                    <button type="button" className="btn btn-small btn-primary" onClick={() => onDecide(r, 'accordee')}><CheckCircle2 size={15} aria-hidden="true" /> {t('adm.cr.approve')}</button>
                    <button type="button" className="btn btn-small" onClick={() => onDecide(r, 'refusee')}><XCircle size={15} aria-hidden="true" /> {t('adm.cr.decline')}</button>
                  </span>
                ) : (
                  <>
                    <span className={`req-status st-${r.status}`}>{t(`cr.req.st.${r.status}`)}</span>
                    {r.admin_note && <span className="small muted cell-sub">{r.admin_note}</span>}
                  </>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const FILTERS = [
  { id: 'all', key: 'adm.cr.filter.all', test: () => true },
  { id: 'check', key: 'adm.cr.filter.check', test: (r) => r.avis === 'verification' },
  { id: 'low', key: 'adm.cr.filter.low', test: (r) => r.avis === 'defavorable' },
  { id: 'prov', key: 'adm.cr.filter.prov', test: (r) => r.statut === 'provisoire' || r.score == null },
]

function Portfolio({ rows, onOpen }) {
  const { t } = useLang()
  const [filter, setFilter] = useState('all')
  const f = FILTERS.find((x) => x.id === filter)
  const list = useMemo(() => rows.filter(f.test).sort((a, b) => (a.score ?? -1) - (b.score ?? -1)), [rows, f])
  return (
    <>
      <div className="segmented" role="group" aria-label={t('adm.cr.portfolio')} style={{ marginBottom: 12 }}>
        {FILTERS.map((x) => (
          <button key={x.id} type="button" aria-pressed={filter === x.id} onClick={() => setFilter(x.id)}>
            {t(x.key)} <span className="muted">({rows.filter(x.test).length})</span>
          </button>
        ))}
      </div>
      {!list.length ? <p className="muted">{t('adm.cr.none')}</p> : (
        <div className="table-wrap">
          <table className="table clickable">
            <thead>
              <tr>
                <th>{t('adm.cr.col.merchant')}</th><th>{t('adm.cr.col.score')}</th><th>{t('adm.cr.col.model')}</th>
                <th>{t('adm.cr.col.flags')}</th><th>{t('adm.cr.col.sub')}</th><th className="amount">{t('adm.cr.col.ca')}</th>
                <th className="amount">{t('cr.chip.reject')}</th>
              </tr>
            </thead>
            <tbody>
              {list.map((r) => (
                <tr key={r.merchant_id} onClick={() => onOpen(r.merchant_id)} tabIndex={0}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOpen(r.merchant_id) } }}>
                  <td><strong>{r.business_name}</strong><span className="small muted cell-sub">{r.categorie_libelle}, {r.city}</span></td>
                  <td><ScoreCell score={r.score} /></td>
                  <td><AvisPill avis={r.avis} statut={r.statut} score={r.score} /></td>
                  <td><FlagList alertes={r.alertes} /></td>
                  <td>{r.abonnement ? <span className={`sub-chip small-chip st-${r.abonnement}`}>{t(`sub.st.${r.abonnement}`)}</span> : <span className="muted">—</span>}</td>
                  <td className="amount num">{r.ca_mensuel != null ? da(r.ca_mensuel) : '—'}</td>
                  <td className="amount num">{r.taux_rejet != null ? pct(r.taux_rejet, 1) : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

/** Détail du score d'un commerçant : cadran, avis, explications, indicateurs, évolution et demandes. */
function CreditDrawer({ id, onClose }) {
  const { t } = useLang()
  const { data, error } = useApi(`/admin/credit/${id}`)
  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onClose])
  const c = data?.credit
  const e = c?.explications
  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer wide" role="dialog" aria-modal="true" aria-labelledby="cd-title" onClick={(ev) => ev.stopPropagation()}>
        <div className="drawer-head">
          <div>
            <h2 id="cd-title">{data?.commerce?.nom || '…'}</h2>
            {data && <div className="small muted">{data.commerce.categorie}, {data.commerce.ville} <span className="source-tag">{data.commerce.merchant_id}</span></div>}
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label={t('common.close')}><X size={18} aria-hidden="true" /></button>
        </div>
        <ErrorBox error={error} />
        {!data ? <Loading /> : c.score == null ? <p className="muted">{t('cr.flag.historique_insuffisant')}</p> : (
          <div className="stack">
            <section className="panel cd-head">
              <CreditDial score={c.score} tone="light" size={200} caption={t(`cr.band.${c.tranche}`)} />
              <div>
                <h3>{t(`cr.avis.${c.avis}`)}</h3>
                <p className="small muted">{t('adm.cr.window', { a: date(c.fenetre[0]), b: date(c.fenetre[1]) })}</p>
                <p className="small" style={{ marginTop: 6 }}>{t(`cr.rel.${c.fiabilite}`)} — {t('adm.cr.proba', { p: pct(c.probabilite, 1) })}</p>
                {c.alertes.length > 0 && <div style={{ marginTop: 8 }}><FlagList alertes={c.alertes} /></div>}
                {c.financement && <p className="small" style={{ marginTop: 8 }}>{t('adm.cr.finLine', { montant: da(c.financement.montant), duree: monthsLabel(c.financement.duree_mois) })}</p>}
              </div>
            </section>
            {c.historique?.length > 1 && <Panel title={t('cr.history')}><CreditHistoryChart points={c.historique} height={180} /></Panel>}
            <div className="grid grid-2" style={{ alignItems: 'start' }}>
              <Panel title={t('adm.cr.levers')}>{e.leviers.length ? <ExplainList items={e.leviers} kind="lever" /> : <p className="muted small">{t('adm.cr.noLevers')}</p>}</Panel>
              <Panel title={t('cr.strengths')}>{e.forces.length ? <ExplainList items={e.forces} kind="strength" /> : <p className="muted small">{t('adm.cr.noStrengths')}</p>}</Panel>
            </div>
            <Panel title={t('cr.ind.title')}>
              <table className="table ind-table">
                <thead><tr><th>{t('cr.ind.col')}</th><th className="amount">{t('adm.cr.merchantCol')}</th><th className="amount">{t('cr.ind.ref')}</th></tr></thead>
                <tbody>
                  {c.indicateurs.map((x) => (
                    <tr key={x.indicateur}>
                      <td>{t(`cr.f.${x.indicateur}`)}</td>
                      <td className="amount num" data-label={t('adm.cr.merchantCol')}>{fmtIndicator(x.indicateur, x.valeur, t)}</td>
                      <td className="amount num muted" data-label={t('cr.ind.ref')}>{fmtIndicator(x.indicateur, x.repere, t)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Panel>
            <Panel title={t('adm.cr.subTitle')}>
              <p className="small">{data.abonnement.statut ? t(`sub.st.${data.abonnement.statut}`) : t('adm.cr.noSub')}</p>
              {data.demandes.length > 0 && (
                <ul className="req-list">
                  {data.demandes.map((d) => (
                    <li key={d.id}>
                      <div className="req-main">
                        <strong className="num">{t('cr.req.line', { montant: da(d.amount_da), duree: monthsLabel(d.duration_months) })}</strong>
                        <span className={`req-status st-${d.status}`}>{t(`cr.req.st.${d.status}`)}</span>
                      </div>
                      <span className="small muted">{dateTime(d.created_at)}{d.purpose ? ` — ${d.purpose}` : ''}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        )}
      </aside>
    </div>
  )
}

function Distribution({ dist }) {
  const { t } = useLang()
  const max = Math.max(1, ...dist.map((d) => d.commercants))
  return (
    <div className="dist" role="img" aria-label={t('adm.cr.distAria', { list: dist.map((d) => `${d.de}–${d.a} : ${d.commercants}`).join(', ') })}>
      {dist.map((d) => {
        const band = bandOf(d.de)
        return (
          <div className="dist-col" key={d.de}>
            <span className="dist-n num">{d.commercants}</span>
            <span className="dist-bar"><i style={{ height: `${(d.commercants / max) * 100}%`, background: BAND_FILL[band], minHeight: d.commercants ? 3 : 0 }} /></span>
            <span className="dist-label num">{d.de}–{d.a}</span>
          </div>
        )
      })}
    </div>
  )
}

function ByCategory({ rows }) {
  return (
    <div className="bars-h">
      {rows.map((r) => (
        <div className="bar-row" key={r.categorie} title={`${r.categorie} : ${num(r.score_moyen, 1)} / 100 (${r.commercants})`}>
          <span>{r.categorie}</span>
          <div className="bar-track"><div className="bar-fill" style={{ width: `${r.score_moyen}%`, background: BAND_FILL[bandOf(r.score_moyen)] }} /></div>
          <span className="v num">{num(r.score_moyen, 0)}<small>{r.commercants}</small></span>
        </div>
      ))}
    </div>
  )
}

/** Fiche du modèle : données, étiquette, comparaison des modèles, test, importances et contrôles par profil. */
function ModelCard({ m }) {
  const { t } = useLang()
  if (!m) return null
  const j = m.jeu
  const cm = m.test.matrice_confusion
  const imp = (m.importances || []).slice(0, 8)
  const maxImp = Math.max(1e-9, ...imp.map((x) => x.importance))
  const ctl = m.controle
  return (
    <div className="model-card">
      <div className="mc-facts">
        <div><h3>{t('adm.cr.m.data')}</h3><p>{t('adm.cr.m.dataText', { tx: num(j.transactions), n: num(j.commercants), a: date(j.periode[0]), b: date(j.periode[1]) })}</p></div>
        <div><h3>{t('adm.cr.m.label')}</h3><p>{t('adm.cr.m.labelText', { a: date(j.performance[0]), b: date(j.performance[1]) })}</p></div>
        <div><h3>{t('adm.cr.m.features')}</h3><p>{t('adm.cr.m.featuresText', { a: date(j.observation[0]), b: date(j.observation[1]) })}</p></div>
      </div>

      <h3 className="sub-h">{t('adm.cr.m.compare')}</h3>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>{t('adm.cr.m.col.model')}</th><th className="amount">{t('adm.cr.m.col.auc')}</th><th className="amount">{t('adm.cr.m.col.acc')}</th>
              <th className="amount">{t('adm.cr.m.col.f1')}</th><th className="amount">{t('adm.cr.m.col.brier')}</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(m.comparaison || {}).map(([k, v]) => (
              <tr key={k} className={k === m.modele ? 'is-chosen' : ''}>
                <td>{t(`cr.mn.${k}`)}{k === m.modele && <span className="chosen-tag"><BadgeCheck size={13} aria-hidden="true" /> {t('adm.cr.m.chosen')}</span>}</td>
                <td className="amount num">{num(v.auc, 3)} <span className="muted small">± {num(v.auc_ecart_type, 3)}</span></td>
                <td className="amount num">{pct(v.exactitude, 1)}</td>
                <td className="amount num">{num(v.f1, 3)}</td>
                <td className="amount num">{num(v.brier, 3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid grid-2" style={{ alignItems: 'start', marginTop: 16 }}>
        <div>
          <h3 className="sub-h" style={{ marginTop: 0 }}>{t('adm.cr.m.test', { n: j.test })}</h3>
          <dl className="how-metrics">
            <div><dt>{t('adm.cr.m.acc')}</dt><dd className="num">{pct(m.test.exactitude, 1)}</dd></div>
            <div><dt>{t('adm.cr.m.prec')}</dt><dd className="num">{pct(m.test.precision, 1)}</dd></div>
            <div><dt>{t('adm.cr.m.rec')}</dt><dd className="num">{pct(m.test.rappel, 1)}</dd></div>
            <div><dt>{t('adm.cr.m.auc')}</dt><dd className="num">{num(m.test.auc, 3)}</dd></div>
          </dl>
          <div className="confusion" role="table" aria-label={t('adm.cr.m.confusion')}>
            <div role="row" className="cf-row">
              <span role="cell" className="cf-cell good"><strong className="num">{cm.vrais_accords}</strong>{t('adm.cr.m.tp')}</span>
              <span role="cell" className="cf-cell bad"><strong className="num">{cm.faux_accords}</strong>{t('adm.cr.m.fp')}</span>
            </div>
            <div role="row" className="cf-row">
              <span role="cell" className="cf-cell bad"><strong className="num">{cm.faux_refus}</strong>{t('adm.cr.m.fn')}</span>
              <span role="cell" className="cf-cell good"><strong className="num">{cm.vrais_refus}</strong>{t('adm.cr.m.tn')}</span>
            </div>
          </div>
        </div>
        <div>
          <h3 className="sub-h" style={{ marginTop: 0 }}>{t('adm.cr.m.importance')}</h3>
          <p className="small muted" style={{ marginBottom: 8 }}>{t('adm.cr.m.importanceSub')}</p>
          <div className="bars-h">
            {imp.map((x) => (
              <div className="bar-row" key={x.indicateur}>
                <span>{t(`cr.f.${x.indicateur}`)}</span>
                <div className="bar-track"><div className="bar-fill" style={{ width: `${(x.importance / maxImp) * 100}%`, background: 'var(--brand)' }} /></div>
                <span className="v num">{num(x.importance * 100, 1)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {ctl && (
        <>
          <h3 className="sub-h">{t('adm.cr.m.control')}</h3>
          <p className="small muted" style={{ marginBottom: 8 }}>{t('adm.cr.m.controlSub', { acc: pct(ctl.exactitude_hors_echantillon, 1), auc: num(ctl.auc_hors_echantillon, 3) })}</p>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>{t('adm.cr.p.profile')}</th><th>{t('adm.cr.p.family')}</th><th className="amount">{t('adm.cr.p.n')}</th>
                  <th className="amount">{t('adm.cr.p.granted')}</th><th className="amount">{t('adm.cr.p.mean')}</th>
                  <th className="amount">{t('adm.cr.p.acc')}</th><th className="amount">{t('adm.cr.p.flagged')}</th>
                </tr>
              </thead>
              <tbody>
                {ctl.par_profil.map((p) => (
                  <tr key={p.profil}>
                    <td>{t(`cr.prof.${p.profil}`)}</td>
                    <td><span className={`fam-tag ${p.famille}`}>{t(`cr.fam.${p.famille}`)}</span></td>
                    <td className="amount num">{p.commercants}</td>
                    <td className="amount num">{pct(p.part_accordes)}</td>
                    <td className="amount num">{num(p.score_moyen, 0)}</td>
                    <td className="amount num">{pct(p.exactitude)}</td>
                    <td className="amount num">{p.signales_atypiques}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mc-fraud">{t('adm.cr.m.fraud', {
            flag: ctl.gonflements.signales_par_les_garde_fous, n: ctl.gonflements.commercants, low: ctl.gonflements.scores_defavorables,
            fa: ctl.gonflements.fausses_alertes_autres_profils, other: j.commercants - ctl.gonflements.commercants,
          })}</p>
        </>
      )}
      <p className="small muted" style={{ marginTop: 10 }}>{t('adm.cr.m.version', { v: m.version, d: dateTime(m.entraine_le) })}</p>
    </div>
  )
}

export default function AdminCredit() {
  const { t } = useLang()
  const { data, error, reload } = useApi('/admin/credit')
  const [open, setOpen] = useState(null)
  const [decide, setDecide] = useState(null)
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />
  const s = data.synthese
  const a = data.abonnements
  return (
    <>
      <PageHead title={t('adm.cr.title')} text={t('adm.cr.text')} />
      <div className="stats stats-6">
        <Kpi label={t('adm.cr.k.scored')} value={num(s.notes)} sub={t('adm.cr.k.scoredSub', { n: s.sans_score })} />
        <Kpi label={t('adm.cr.k.mean')} value={s.score_moyen != null ? `${num(s.score_moyen, 0)} / 100` : '—'} sub={t('adm.cr.k.meanSub', { n: num(s.commercants) })} />
        <Kpi label={t('adm.cr.k.fav')} value={num(s.favorables)} sub={t('adm.cr.k.favSub', { n: s.defavorables })} />
        <Kpi label={t('adm.cr.k.check')} value={num(s.a_verifier + s.provisoires)} sub={t('adm.cr.k.checkSub', { v: s.a_verifier, p: s.provisoires })} />
        <Kpi label={t('adm.cr.k.subs')} value={num(a.actifs + a.essais)} sub={t('adm.cr.k.subsSub', { n: a.essais })} />
        <Kpi label={t('adm.cr.k.mrr')} value={da(a.revenu_mensuel + (data.activites?.revenu_mensuel || 0))}
          sub={data.activites?.actives
            ? t('adm.cr.k.mrrSplit', { credit: da(a.revenu_mensuel), act: da(data.activites.revenu_mensuel), n: data.activites.actives })
            : t('adm.cr.k.mrrSub', { n: a.paiements })} />
      </div>
      <div className="grid grid-2" style={{ alignItems: 'start', marginTop: 16 }}>
        <Panel title={t('adm.cr.dist')} subtitle={t('adm.cr.distSub')}>
          <Distribution dist={s.distribution} />
          <div className="legend" style={{ marginTop: 10 }}>
            {BANDS.map((b) => <span key={b.key}><i className="swatch" style={{ background: BAND_FILL[b.key] }} />{t(`cr.band.${b.key}`)}</span>)}
          </div>
        </Panel>
        <Panel title={t('adm.cr.byCat')} subtitle={t('adm.cr.byCatSub')}>
          <ByCategory rows={s.par_categorie} />
        </Panel>
      </div>
      <Panel title={t('adm.cr.requests')} subtitle={t('adm.cr.requestsSub')} style={{ marginTop: 16 }}>
        <Requests items={data.demandes} onDecide={(r, d) => setDecide({ r, d })} onOpen={setOpen} />
      </Panel>
      <Panel title={t('adm.cr.portfolio')} subtitle={t('adm.cr.portfolioSub')} style={{ marginTop: 16 }}>
        <Portfolio rows={data.portefeuille} onOpen={setOpen} />
      </Panel>
      <Panel title={t('adm.cr.model')} subtitle={t('adm.cr.modelSub')} style={{ marginTop: 16 }}>
        <ModelCard m={data.modele} />
      </Panel>
      {open && <CreditDrawer id={open} onClose={() => setOpen(null)} />}
      {decide && <DecisionDialog req={decide.r} decision={decide.d} onClose={() => setDecide(null)} onDone={() => { reload(); refreshAll() }} />}
    </>
  )
}
