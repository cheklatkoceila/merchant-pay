import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check, ChevronDown, Layers, Plus, Store } from 'lucide-react'
import { api, refreshAll, switchActivity, toast, useApi } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { useTheme } from '../theme'
import { currency, da, date, joinParts, num } from '../format'
import { ErrorBox, Modal, Panel } from './ui'

/* Activités multiples : le commerçant gère d'autres commerces depuis le même compte. Chaque activité a sa propre
   gestion (toutes les pages de l'espace montrent l'activité choisie) ; la vue globale les additionne.
   Couleur d'une activité : fixe, selon son rang de création (jamais selon son classement). */

const COLORS = {
  light: ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4', '#6250d6'],
  dark: ['#3987e5', '#d95926', '#199e70', '#c98500', '#d55181', '#9085e9'],
}
export const activityColor = (theme, index) => COLORS[theme][index % COLORS[theme].length]

export const initials = (name = '') => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase() || 'MP'

/** Les activités du compte (commerce principal en premier). */
export function useActivities() {
  const { merchant } = useAuth()
  return useApi(merchant ? '/activites' : null)
}

function usePopover() {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false) }
    const esc = (e) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('pointerdown', close); document.removeEventListener('keydown', esc) }
  }, [])
  return { open, setOpen, ref }
}

export const openAddActivity = () => window.dispatchEvent(new Event('mp:add-activity'))

/** Choix de l'activité affichée, dans la barre du haut (ordinateur et téléphone). */
export function ActivitySwitcher({ activities }) {
  const { t } = useLang()
  const { merchant } = useAuth()
  const { theme } = useTheme()
  const { open, setOpen, ref } = usePopover()
  const all = activities?.activites || []
  const list = all.filter((a) => a.accessible)
  const choose = (a) => {
    setOpen(false)
    if (a.merchant_id === merchant?.merchant_id) return
    switchActivity(a.principal ? null : a.merchant_id)
    toast(t('act.switched', { nom: a.business_name }))
  }
  const sub = merchant?.activite ? t('act.activityOf', { nom: merchant?.compte?.business_name }) : joinParts(merchant?.categorie_libelle, merchant?.city)
  return (
    <div className="popover-anchor act-switch" ref={ref}>
      <button type="button" className="who who-btn" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-haspopup="menu">
        <span className="avatar" aria-hidden="true">{initials(merchant?.business_name)}</span>
        <span className="who-text">
          <strong>{merchant?.business_name}</strong>
          <span>{sub}</span>
        </span>
        <span className="sr-only">{t('act.switchHint')}</span>
        <ChevronDown size={16} aria-hidden="true" className="who-chev" />
      </button>
      {open && (
        <div className="popover act-menu" role="menu" aria-label={t('act.menuTitle')}>
          <p>{t('act.menuTitle')}</p>
          {list.map((a) => {
            const current = a.merchant_id === merchant?.merchant_id
            const i = all.findIndex((x) => x.merchant_id === a.merchant_id)
            return (
              <button key={a.merchant_id} type="button" role="menuitemradio" aria-checked={current} onClick={() => choose(a)} className={current ? 'is-current' : ''}>
                <span className="avatar sm" aria-hidden="true" style={{ boxShadow: `inset 0 -3px 0 ${activityColor(theme, i)}` }}>{initials(a.business_name)}</span>
                <span className="am-text">
                  <strong>{a.business_name}</strong>
                  <span>{a.principal ? t('act.main') : joinParts(a.categorie_libelle, a.city)}</span>
                </span>
                {current && <Check size={16} aria-hidden="true" className="am-check" />}
              </button>
            )
          })}
          {list.length < 2 && <p className="am-hint">{t('act.only')}</p>}
          <hr />
          {list.length > 1 && (
            <Link className="menu-item" role="menuitem" to="/activites" onClick={() => setOpen(false)}><Layers size={17} aria-hidden="true" /> {t('act.global')}</Link>
          )}
          <button type="button" role="menuitem" onClick={() => { setOpen(false); openAddActivity() }}><Plus size={17} aria-hidden="true" /> {t('act.add')}</button>
          <Link className="menu-item" role="menuitem" to="/profil#activites" onClick={() => setOpen(false)}><Store size={17} aria-hidden="true" /> {t('act.manage')}</Link>
        </div>
      )}
    </div>
  )
}

/** Fenêtre « Ajouter une activité » : ouverte depuis le menu des activités ou depuis « Mon commerce ». */
export function AddActivityDialog() {
  const { t } = useLang()
  const navigate = useNavigate()
  const { merchant } = useAuth()
  const [open, setOpen] = useState(false)
  const offer = useApi(open ? '/activites' : null).data?.offre
  const meta = useApi(open ? '/meta' : null).data
  const [form, setForm] = useState({ nom: '', categorie: 'Food & Dining', ville: '', adresse: '', telephone: '', objectif: '', demo: true, prix: false })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  useEffect(() => {
    const show = () => {
      setForm({ nom: '', categorie: 'Food & Dining', ville: merchant?.city || '', adresse: '', telephone: '', objectif: '', demo: true, prix: false })
      setError(null)
      setOpen(true)
    }
    window.addEventListener('mp:add-activity', show)
    return () => window.removeEventListener('mp:add-activity', show)
  }, [merchant?.city])
  if (!open) return null
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }))
  const paid = offer && !offer.gratuit
  const submit = async (e) => {
    e.preventDefault()
    if (form.nom.trim().length < 2) { setError(new Error(t('act.f.nameRequired'))); return }
    if (paid && !form.prix) { setError(new Error(t('act.f.priceRequired'))); return }
    setBusy(true)
    setError(null)
    try {
      const r = await api('/activites', {
        method: 'POST',
        body: {
          nom: form.nom.trim(), categorie: form.categorie, ville: form.ville.trim(), adresse: form.adresse.trim(), telephone: form.telephone.trim(),
          objectif_mensuel: Number(form.objectif) || 0, historique_demo: form.demo, accepte_prix: Boolean(form.prix) || !paid,
        },
      })
      setOpen(false)
      switchActivity(r.activite.merchant_id)
      toast(t('act.added', { nom: r.activite.business_name }))
      navigate('/')
    } catch (err) { setError(err) } finally { setBusy(false) }
  }
  return (
    <Modal title={t('act.dlg.title')} onClose={() => !busy && setOpen(false)} labelledBy="add-activity-title">
      <p>{t('act.dlg.text')}</p>
      <form className="form-grid act-form" onSubmit={submit} noValidate>
        <div className="field span-2">
          <label htmlFor="act-name">{t('act.f.name')}</label>
          <input id="act-name" className="input" maxLength={80} value={form.nom} onChange={set('nom')} autoFocus placeholder={t('act.f.namePh')} />
        </div>
        <div className="field">
          <label htmlFor="act-cat">{t('act.f.category')}</label>
          <select id="act-cat" className="input" value={form.categorie} onChange={set('categorie')}>
            {(meta?.categories || [{ valeur: form.categorie, libelle: '…' }]).map((c) => <option key={c.valeur} value={c.valeur}>{c.libelle}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="act-city">{t('act.f.city')}</label>
          <input id="act-city" className="input" maxLength={60} value={form.ville} onChange={set('ville')} />
        </div>
        <div className="field">
          <label htmlFor="act-addr">{t('act.f.address')}</label>
          <input id="act-addr" className="input" maxLength={160} value={form.adresse} onChange={set('adresse')} />
        </div>
        <div className="field">
          <label htmlFor="act-goal">{t('act.f.goal', { cur: currency() })}</label>
          <input id="act-goal" className="input num" type="number" dir="ltr" min={0} step={10000} value={form.objectif} onChange={set('objectif')} />
        </div>
        <label className="check check-row span-2">
          <input type="checkbox" checked={form.demo} onChange={set('demo')} />
          <span><strong>{t('act.f.demo')}</strong><small>{t('act.f.demoHelp')}</small></span>
        </label>
        {paid && (
          <div className="act-price span-2">
            <div className="act-price-top">
              <strong className="num">{da(offer.prix)}</strong>
              <span>{t('act.perMonth')}</span>
            </div>
            <label className="check check-row">
              <input type="checkbox" checked={form.prix} onChange={set('prix')} />
              <span><strong>{t('act.f.price', { prix: da(offer.prix) })}</strong><small>{t('act.f.priceHelp')}</small></span>
            </label>
          </div>
        )}
        <div className="span-2"><ErrorBox error={error} /></div>
        <div className="modal-actions span-2" style={{ marginTop: 0 }}>
          <button type="button" className="btn" onClick={() => setOpen(false)} disabled={busy}>{t('common.cancel')}</button>
          <button type="submit" className="btn btn-primary" disabled={busy}><Plus size={16} aria-hidden="true" /> {busy ? t('act.dlg.busy') : t('act.dlg.submit')}</button>
        </div>
      </form>
    </Modal>
  )
}

/** « Mes activités » dans Mon commerce : la liste, l'activité affichée, l'ajout, la résiliation et la reprise. */
export function ActivitiesPanel() {
  const { t } = useLang()
  const { merchant } = useAuth()
  const { theme } = useTheme()
  const { data, reload } = useActivities()
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState(null)
  const list = data?.activites || []
  const offer = data?.offre
  const act = async (path, message) => {
    setBusy(true)
    try { await api(path, { method: 'POST' }); toast(message); reload(); refreshAll() } catch (e) { toast(e.message) } finally { setBusy(false); setConfirm(null) }
  }
  const status = (a) => {
    const f = a.formule
    if (!f) return null
    if (f.statut === 'actif') return f.prix > 0 ? t('act.st.actif', { d: date(f.fin_periode), prix: da(f.prix) }) : t('act.st.actifFree')
    if (f.statut === 'resilie') return t('act.st.resilie', { d: date(f.fin_periode) })
    return t('act.st.expire')
  }
  return (
    <Panel id="activites" title={t('act.panel.title')} subtitle={t('act.panel.sub')}
      actions={<button type="button" className="btn btn-small btn-primary" onClick={openAddActivity}><Plus size={15} aria-hidden="true" /> {t('act.add')}</button>}>
      <ul className="act-list">
        {list.map((a, i) => {
          const current = a.merchant_id === merchant?.merchant_id
          const f = a.formule
          return (
            <li key={a.merchant_id} className={current ? 'is-current' : ''}>
              <span className="avatar" aria-hidden="true" style={{ boxShadow: `inset 0 -3px 0 ${activityColor(theme, i)}` }}>{initials(a.business_name)}</span>
              <div className="act-main">
                <strong>{a.business_name}</strong>
                <span>{joinParts(a.categorie_libelle, a.city, t('act.tx', { n: num(a.transactions) }))}</span>
                <span className={`act-st st-${a.principal ? 'principal' : f?.statut}`}>{a.principal ? t('act.main') : status(a)}</span>
              </div>
              <div className="act-actions">
                {current ? <span className="act-here">{t('act.badgeCurrent')}</span> : a.accessible && (
                  <button type="button" className="btn btn-small" onClick={() => { switchActivity(a.principal ? null : a.merchant_id); toast(t('act.switched', { nom: a.business_name })) }}>
                    {t('act.open')}
                  </button>
                )}
                {!a.principal && f?.statut === 'actif' && (
                  <button type="button" className="btn btn-small btn-ghost" disabled={busy} onClick={() => setConfirm(a)}>{t('act.cancel')}</button>
                )}
                {!a.principal && (f?.statut === 'resilie' || f?.statut === 'expire') && (
                  <button type="button" className="btn btn-small" disabled={busy} onClick={() => act(`/activites/${a.merchant_id}/reprendre`, t('act.resumed', { nom: a.business_name }))}>
                    {t('act.resume')}
                  </button>
                )}
              </div>
            </li>
          )
        })}
      </ul>
      {offer && (
        <p className="small muted act-note">
          {offer.gratuit ? t('act.priceFree') : t('act.price', { prix: da(offer.prix) })} {t('act.limit', { n: offer.max })}
        </p>
      )}
      {list.length > 1 && <Link className="btn btn-small" to="/activites" style={{ marginTop: 10 }}><Layers size={15} aria-hidden="true" /> {t('act.global')}</Link>}
      {data?.paiements?.length > 0 && (
        <details className="act-pay">
          <summary>{t('act.payments')}</summary>
          <ul>
            {data.paiements.map((p) => (
              <li key={p.id}><span className="num">{da(p.amount_da)}</span> {t('act.payLine', { nom: p.business_name || p.activity_id, a: date(p.period_start), b: date(p.period_end) })}</li>
            ))}
          </ul>
        </details>
      )}
      {confirm && (
        <Modal title={t('act.cancelTitle', { nom: confirm.business_name })} onClose={() => setConfirm(null)} labelledBy="act-cancel-title"
          actions={(
            <>
              <button type="button" className="btn" onClick={() => setConfirm(null)}>{t('common.cancel')}</button>
              <button type="button" className="btn btn-danger" disabled={busy}
                onClick={() => act(`/activites/${confirm.merchant_id}/resilier`, t('act.canceled', { nom: confirm.business_name }))}>{t('act.cancelConfirm')}</button>
            </>
          )}>
          <p>{confirm.formule?.prix > 0 ? t('act.cancelText', { d: date(confirm.formule.fin_periode) }) : t('act.cancelTextFree')}</p>
        </Modal>
      )}
    </Panel>
  )
}
