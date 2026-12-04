import { useEffect, useState } from 'react'
import { Plus, Search } from 'lucide-react'
import { api, refreshAll, toast, useApi } from '../../api'
import { useT } from '../../i18n'
import { PasswordInput } from '../../components/AuthShell'
import { ErrorBox, Loading, Modal, PageHead, Panel } from '../../components/ui'
import { da, joinParts, signedPct } from '../../format'
import MerchantDrawer, { ScoreBadge, StatusPill } from './MerchantDrawer'
import { Signals } from './AdminOverview'

const FILTERS = ['all', 'approved', 'a_valider', 'email_non_confirme', 'rejected', 'suspended']

function CreateMerchant({ onClose, onCreated }) {
  const t = useT()
  const meta = useApi('/meta')
  const [f, setF] = useState({ owner_name: '', business_name: '', email: '', phone: '', category: 'Food & Dining', city: '', address: '',
    mot_de_passe: '', monthly_goal: 0, consentement: false })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }))
  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      const r = await api('/admin/commercants', { method: 'POST', body: { ...f, monthly_goal: Number(f.monthly_goal) || 0 } })
      toast(t('adm.created', { id: r.merchant_id }))
      onCreated(r.merchant_id)
    } catch (err) { setError(err) } finally { setBusy(false) }
  }
  const suggest = () => setF((x) => ({ ...x, mot_de_passe: `Mp-${Math.random().toString(36).slice(2, 7)}${Math.floor(10 + Math.random() * 89)}` }))
  return (
    <Modal title={t('adm.createTitle')} onClose={onClose}>
      <form onSubmit={submit} className="stack" style={{ gap: 12 }}>
        <p>{t('adm.createText')}</p>
        <div className="form-grid">
          <div className="field"><label htmlFor="c-owner">{t('register.fullName')}</label><input id="c-owner" className="input" dir="auto" value={f.owner_name} onChange={set('owner_name')} required /></div>
          <div className="field"><label htmlFor="c-bn">{t('register.businessName')}</label><input id="c-bn" className="input" dir="auto" value={f.business_name} onChange={set('business_name')} required /></div>
          <div className="field"><label htmlFor="c-email">{t('register.email')}</label><input id="c-email" className="input" type="email" dir="ltr" value={f.email} onChange={set('email')} required /></div>
          <div className="field"><label htmlFor="c-phone">{t('register.phone')}</label><input id="c-phone" className="input" type="tel" dir="ltr" value={f.phone} onChange={set('phone')} required /></div>
          <div className="field"><label htmlFor="c-cat">{t('register.activity')}</label>
            <select id="c-cat" className="input" value={f.category} onChange={set('category')}>
              {(meta.data?.categories || []).map((c) => <option key={c.valeur} value={c.valeur}>{c.libelle}</option>)}
            </select></div>
          <div className="field"><label htmlFor="c-city">{t('register.city')}</label><input id="c-city" className="input" dir="auto" value={f.city} onChange={set('city')} /></div>
          <div className="field"><label htmlFor="c-goal">{t('set.goal', { cur: 'DA' })}</label><input id="c-goal" className="input" type="number" min={0} step={10000} dir="ltr" value={f.monthly_goal} onChange={set('monthly_goal')} /></div>
          <div className="field"><label htmlFor="c-pwd">{t('adm.tempPassword')}</label>
            <PasswordInput id="c-pwd" autoComplete="new-password" value={f.mot_de_passe} onChange={set('mot_de_passe')} />
            <button type="button" className="link-btn small" style={{ alignSelf: 'flex-start' }} onClick={suggest}>{t('adm.suggestPassword')}</button>
          </div>
        </div>
        <label className="check"><input type="checkbox" checked={f.consentement} onChange={set('consentement')} /><span>{t('adm.consentOnSite')}</span></label>
        <ErrorBox error={error} />
        <div className="modal-actions">
          <button type="button" className="btn" onClick={onClose}>{t('common.cancel')}</button>
          <button className="btn btn-primary" disabled={busy}>{t('adm.createSubmit')}</button>
        </div>
      </form>
    </Modal>
  )
}

/** Tous les comptes : filtres par statut, recherche, score de santé et signaux, fiche détaillée. */
export default function AdminMerchants() {
  const t = useT()
  const [statut, setStatut] = useState('all')
  const [q, setQ] = useState('')
  const [debounced, setDebounced] = useState('')
  const [open, setOpen] = useState(null)
  const [create, setCreate] = useState(false)
  useEffect(() => { const id = setTimeout(() => setDebounced(q), 250); return () => clearTimeout(id) }, [q])
  const { data, error, loading, reload } = useApi('/admin/commercants', { statut, q: debounced })
  return (
    <>
      <PageHead title={t('adm.merchantsTitle')} text={t('adm.merchantsText')}>
        <button className="btn btn-primary" onClick={() => setCreate(true)}><Plus size={17} aria-hidden="true" /> {t('adm.create')}</button>
      </PageHead>
      <div className="filters">
        <div className="search-box">
          <Search size={16} aria-hidden="true" />
          <label htmlFor="adm-q" className="sr-only">{t('adm.search')}</label>
          <input id="adm-q" className="input" type="search" dir="auto" placeholder={t('adm.search')} value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="segmented" role="group" aria-label={t('adm.col.status')}>
          {FILTERS.map((s) => (
            <button key={s} type="button" aria-pressed={statut === s} onClick={() => setStatut(s)}>
              {t(`adm.filter.${s}`)}{data?.comptes?.[s] != null ? ` (${data.comptes[s]})` : ''}
            </button>
          ))}
        </div>
      </div>
      <ErrorBox error={error} />
      <Panel className={loading && data ? 'is-refreshing' : ''}>
        {!data ? <Loading /> : data.items.length === 0 ? <p className="muted">{t('adm.noneFound')}</p> : (
          <div className="table-wrap">
            <table className="table clickable">
              <thead>
                <tr>
                  <th>{t('adm.col.merchant')}</th><th>{t('adm.col.contact')}</th><th>{t('adm.col.status')}</th><th>{t('adm.col.score')}</th>
                  <th className="amount">{t('adm.col.collected30')}</th><th className="amount">{t('adm.col.var7')}</th><th>{t('adm.col.signals')}</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((m) => (
                  <tr key={m.merchant_id} onClick={() => setOpen(m.merchant_id)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && setOpen(m.merchant_id)}>
                    <td className="cell-main">
                      <strong>{m.business_name}</strong>
                      <span>{joinParts(m.merchant_id, m.categorie_libelle, m.city)}</span>
                      {m.owner_id && <span className="adm-act-tag">{t('adm.activityOf', { id: m.owner_id })}</span>}
                    </td>
                    <td className="cell-main"><strong style={{ fontWeight: 600 }}>{m.owner_name}</strong><bdi className="ltr">{m.email}</bdi></td>
                    <td><StatusPill m={m} /></td>
                    <td><ScoreBadge score={m.score} niveau={m.niveau} /></td>
                    <td className="amount">{m.encaisse_30j == null ? '—' : da(m.encaisse_30j)}</td>
                    <td className="amount">{m.variation_7j == null ? '—' : signedPct(m.variation_7j)}</td>
                    <td>{m.signaux?.length ? <Signals list={m.signaux} /> : <span className="muted small">{m.approval_status === 'approved' ? t('adm.noSignal') : ''}</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      {open && <MerchantDrawer id={open} onClose={() => { setOpen(null); reload() }} />}
      {create && <CreateMerchant onClose={() => setCreate(false)} onCreated={(id) => { setCreate(false); setStatut('approved'); refreshAll(); setOpen(id) }} />}
    </>
  )
}
