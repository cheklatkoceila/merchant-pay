import { useEffect, useState } from 'react'
import { BellRing, FileText, X } from 'lucide-react'
import { api, fetchBlob, refreshAll, toast, useApi } from '../../api'
import { useT } from '../../i18n'
import { BAND_COLOR, Ring } from '../../components/Brand'
import { ErrorBox, Loading, StatusBadge } from '../../components/ui'
import { da, date, dateTime, joinParts, num, pct, signedPct } from '../../format'

export function StatusPill({ m }) {
  const t = useT()
  const s = m.approval_status === 'pending' && !m.email_verified ? 'unverified' : m.approval_status
  return <span className={`status-pill ${s}`}>{t(`adm.status.${s}`)}</span>
}

export function ScoreBadge({ score, niveau }) {
  if (score == null) return <span className="muted">—</span>
  return <strong className={`num band-${niveau || 'sans_donnees'}`}>{score}</strong>
}

/** Registre de commerce : récupéré avec le jeton administrateur, affiché depuis la mémoire du navigateur. */
function DocumentViewer({ merchantId, name }) {
  const t = useT()
  const [doc, setDoc] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => () => { if (doc) URL.revokeObjectURL(doc.url) }, [doc])
  const open = async () => {
    setError(null)
    try {
      const { blob, type } = await fetchBlob(`/admin/commercants/${merchantId}/document`)
      setDoc({ url: URL.createObjectURL(blob), type })
    } catch (e) { setError(e) }
  }
  if (!doc) {
    return (
      <div className="stack" style={{ gap: 8 }}>
        <button type="button" className="btn" onClick={open}><FileText size={16} aria-hidden="true" /> {t('adm.showDoc')} {name ? `(${name})` : ''}</button>
        <ErrorBox error={error} />
      </div>
    )
  }
  return (
    <div className="stack" style={{ gap: 8 }}>
      <div className="doc-viewer">
        {doc.type.includes('pdf') ? <iframe src={doc.url} title={t('adm.document')} /> : <img src={doc.url} alt={t('adm.document')} />}
      </div>
      <a className="btn btn-small" href={doc.url} target="_blank" rel="noreferrer">{t('adm.openDoc')}</a>
    </div>
  )
}

export default function MerchantDrawer({ id, onClose }) {
  const t = useT()
  const { data, error, reload } = useApi(`/admin/commercants/${id}`)
  const [motif, setMotif] = useState('')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)
  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onClose])

  const act = async (path, body, done) => {
    setBusy(true); setActionError(null)
    try { await api(path, { method: 'POST', body }); toast(done); setMotif(''); reload(); refreshAll() } catch (e) { setActionError(e) } finally { setBusy(false) }
  }
  const m = data?.commercant
  const h = data?.sante
  const k = data?.indicateurs_30j
  const v = data?.variations_30j
  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer wide" role="dialog" aria-modal="true" aria-labelledby="md-title" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-head">
          <div>
            <h2 id="md-title">{m?.business_name || '…'}</h2>
            {m && <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginTop: 4, flexWrap: 'wrap' }}><StatusPill m={m} /><span className="source-tag">{m.merchant_id}</span></div>}
          </div>
          <button className="icon-btn" onClick={onClose} aria-label={t('common.close')}><X size={18} aria-hidden="true" /></button>
        </div>
        <ErrorBox error={error} />
        {!data ? <Loading /> : (
          <div className="stack">
            <section className="panel">
              <h3 style={{ fontSize: 15, fontWeight: 800, marginBottom: 10 }}>{t('adm.info')}</h3>
              <dl className="kv">
                <dt>{t('register.fullName')}</dt><dd>{m.owner_name || '—'}</dd>
                <dt>{t('register.email')}</dt><dd><bdi className="ltr">{m.email}</bdi></dd>
                <dt>{t('register.phone')}</dt><dd><bdi className="ltr">{m.phone || '—'}</bdi></dd>
                <dt>{t('register.activity')}</dt><dd>{m.categorie_libelle}</dd>
                <dt>{t('register.city')}</dt><dd>{m.city || '—'}</dd>
                <dt>{t('adm.registeredOn')}</dt><dd>{dateTime(m.created_at)}</dd>
                <dt>{t('adm.emailState')}</dt><dd>{m.email_verified ? t('adm.emailOk') : t('adm.emailNo')}</dd>
                {m.address ? <><dt>{t('set.address')}</dt><dd><bdi>{m.address}</bdi></dd></> : null}
                <dt>{t('prof.consent')}</dt><dd>{m.consent_at ? t('prof.consentOn', { date: dateTime(m.consent_at) }) : '—'}</dd>
                <dt>{t('adm.lastLoginShort')}</dt><dd>{m.last_login_at ? dateTime(m.last_login_at) : '—'}</dd>
              </dl>
            </section>

            <section className="panel">
              <h3 style={{ fontSize: 15, fontWeight: 800, marginBottom: 10 }}>{t('adm.document')}</h3>
              {m.a_document ? <DocumentViewer merchantId={id} name={m.commerce_document_name} /> : <p className="muted">{t('adm.noDoc')}</p>}
            </section>

            {h && h.score != null && (
              <section className="panel">
                <div className="health-head">
                  <Ring value={h.score / 100} size={74} stroke={8} color={BAND_COLOR[h.niveau]} track="var(--surface-2)" label={`${h.score}/100`}>
                    <strong style={{ color: 'var(--ink)' }}>{h.score}</strong>
                  </Ring>
                  <div><h3>{h.libelle}</h3><p>{h.resume}</p></div>
                </div>
                <dl className="kv">
                  <dt>{t('ind.montant_encaisse.name')}</dt><dd>{da(k.montant_encaisse)} <span className="muted">({signedPct(v.montant_encaisse.variation_pct)})</span></dd>
                  <dt>{t('kpi.nbTransactions')}</dt><dd>{num(k.nb_transactions)}</dd>
                  <dt>{t('dash.basket')}</dt><dd>{da(k.panier_moyen)}</dd>
                  <dt>{t('kpi.rejectRate')}</dt><dd>{pct(k.taux_rejet, 1)}</dd>
                </dl>
              </section>
            )}

            {data.alertes.length > 0 && (
              <section className="panel">
                <h3 style={{ fontSize: 15, fontWeight: 800, marginBottom: 6 }}>{t('al.current')}</h3>
                <div className="alert-list">
                  {data.alertes.map((a) => (
                    <div className="alert-item" key={a.id}>
                      <span className={`alert-icon ${a.niveau}`}><BellRing size={16} aria-hidden="true" /></span>
                      <div><h3>{a.titre}</h3><p>{a.message}</p></div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {data.caisses?.length > 0 && (
              <section className="panel">
                <h3 style={{ fontSize: 15, fontWeight: 800, marginBottom: 6 }}>{t('adm.tills')}</h3>
                <div className="table-wrap">
                  <table className="table">
                    <thead><tr><th>{t('tx.till')}</th><th className="amount">{t('adm.col.collected30')}</th><th className="amount">{t('nav.transactions')}</th><th className="amount">{t('kpi.rejectRate')}</th></tr></thead>
                    <tbody>
                      {data.caisses.map((c) => (
                        <tr key={c.caisse_id}>
                          <td className="cell-main"><strong>{c.nom_affiche}</strong><span>{c.type_libelle}{!c.actif ? ` · ${t('cz.inactive')}` : ''}</span></td>
                          <td className="amount">{da(c.encaisse)}</td>
                          <td className="amount">{num(c.nb_transactions)}</td>
                          <td className={`amount ${c.nb_transactions >= 10 && c.taux_rejet >= 0.12 ? 'bad' : ''}`}>{pct(c.taux_rejet, 1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {data.dernieres_transactions.length > 0 && (
              <section className="panel">
                <h3 style={{ fontSize: 15, fontWeight: 800, marginBottom: 6 }}>{t('adm.lastTx')}</h3>
                <div className="table-wrap">
                  <table className="table">
                    <tbody>
                      {data.dernieres_transactions.map((x) => (
                        <tr key={x.transaction_id}>
                          <td className="num">{dateTime(x.transaction_date)}</td>
                          <td>{x.canal_libelle}</td>
                          <td><StatusBadge status={x.transaction_status} label={x.statut_libelle} /></td>
                          <td className="amount">{da(x.amount)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {data.historique.length > 0 && (
              <section className="panel">
                <h3 style={{ fontSize: 15, fontWeight: 800, marginBottom: 6 }}>{t('adm.history')}</h3>
                <ul className="timeline">
                  {data.historique.map((x, i) => (
                    <li key={i}><div><strong>{t(`adm.action.${x.action}`)}</strong><span>{joinParts(dateTime(x.created_at), x.full_name)}{x.detail ? <> : <bdi>{x.detail}</bdi></> : null}</span></div></li>
                  ))}
                </ul>
              </section>
            )}

            {/* décision : en dernier, après lecture des informations et du registre ; collée en bas pour une demande */}
            {(m.approval_status === 'pending' && m.email_verified) || m.approval_status === 'approved' || m.approval_status === 'suspended' ? (
              <section className={`panel ${m.approval_status === 'pending' ? 'decision-bar' : ''}`}>
                <h3 style={{ fontSize: 15, fontWeight: 800, marginBottom: 10 }}>{m.approval_status === 'pending' ? t('adm.decision') : t('adm.accountActions')}</h3>
                {m.approval_status !== 'suspended' && (
                  <div className="field" style={{ marginBottom: 10 }}>
                    <label htmlFor="motif">{m.approval_status === 'pending' ? t('adm.reasonReject') : t('adm.reasonSuspend')}</label>
                    <textarea id="motif" className="input" rows={2} value={motif} onChange={(e) => setMotif(e.target.value)} maxLength={300} />
                  </div>
                )}
                <ErrorBox error={actionError} />
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
                  {m.approval_status === 'pending' && (
                    <>
                      <button className="btn btn-primary" disabled={busy} onClick={() => act(`/admin/commercants/${id}/decision`, { action: 'approve' }, t('adm.approved'))}>{t('adm.approve')}</button>
                      <button className="btn btn-danger" disabled={busy} onClick={() => act(`/admin/commercants/${id}/decision`, { action: 'reject', motif }, t('adm.rejected'))}>{t('adm.reject')}</button>
                    </>
                  )}
                  {m.approval_status === 'approved' && (
                    <button className="btn btn-danger" disabled={busy} onClick={() => act(`/admin/commercants/${id}/statut`, { statut: 'suspended', motif }, t('adm.suspended'))}>{t('adm.suspend')}</button>
                  )}
                  {m.approval_status === 'suspended' && (
                    <>
                      <p className="small muted" style={{ flexBasis: '100%' }}>{t('adm.suspendedFor', { motif: m.rejection_reason || t('adm.noReason') })}</p>
                      <button className="btn btn-primary" disabled={busy} onClick={() => act(`/admin/commercants/${id}/statut`, { statut: 'approved' }, t('adm.reactivated'))}>{t('adm.reactivate')}</button>
                    </>
                  )}
                </div>
              </section>
            ) : (
              m.approval_status === 'rejected'
                ? <p className="error-box">{t('adm.rejectedFor', { motif: m.rejection_reason || t('adm.noReason') })}</p>
                : <p className="notice-box">{t('adm.waitEmail')}</p>
            )}
          </div>
        )}
      </aside>
    </div>
  )
}

export const fmtDate = date
