import { useState } from 'react'
import { Globe2, MonitorSmartphone, Pencil, Plus } from 'lucide-react'
import { api, refreshAll, toast, useApi } from '../api'
import { useT } from '../i18n'
import { da, dateTime, num, pct } from '../format'
import { ErrorBox, Loading, Modal, Panel } from './ui'

/** Caisses du commerce : chaque TPE (comptoir) et la vente en ligne, avec leurs chiffres des 30 derniers jours. */
export default function CaissesPanel() {
  const t = useT()
  const { data, error, reload } = useApi('/caisses')
  const [edit, setEdit] = useState(null) // { caisse_id?, nom, type }
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState(null)
  const list = data?.caisses || []
  const hasOnline = list.some((c) => c.type === 'en_ligne')

  const save = async (e) => {
    e.preventDefault()
    setBusy(true); setFormError(null)
    try {
      if (edit.caisse_id) await api(`/caisses/${encodeURIComponent(edit.caisse_id)}`, { method: 'PUT', body: { nom: edit.nom.trim() } })
      else await api('/caisses', { method: 'POST', body: { nom: edit.nom.trim(), type: edit.type } })
      toast(t(edit.caisse_id ? 'cz.renamed' : 'cz.added'))
      setEdit(null)
      reload(); refreshAll()
    } catch (err) { setFormError(err) } finally { setBusy(false) }
  }
  const toggle = async (c) => {
    try {
      await api(`/caisses/${encodeURIComponent(c.caisse_id)}`, { method: 'PUT', body: { actif: !c.actif } })
      toast(t(c.actif ? 'cz.disabled' : 'cz.enabled', { nom: c.nom_affiche }))
      reload(); refreshAll()
    } catch (err) { toast(err.message) }
  }

  return (
    <Panel title={t('cz.title')} subtitle={t('cz.sub')}
      actions={<button type="button" className="btn btn-small" onClick={() => { setFormError(null); setEdit({ nom: '', type: 'comptoir' }) }}>
        <Plus size={15} aria-hidden="true" /> {t('cz.add')}
      </button>}>
      <ErrorBox error={error} />
      {!data ? <Loading /> : (
        <div className="till-list">
          {list.map((c) => (
            <article key={c.caisse_id} className={`till ${c.actif ? '' : 'off'}`}>
              <span className="till-icon" aria-hidden="true">{c.type === 'en_ligne' ? <Globe2 size={18} /> : <MonitorSmartphone size={18} />}</span>
              <div className="till-main">
                <strong>{c.nom_affiche}</strong>
                <span className="small muted">
                  {c.type_libelle} · <bdi className="ltr">{c.caisse_id}</bdi>{!c.actif && <> · {t('cz.inactive')}</>}
                </span>
                <div className="till-stats small">
                  <span><b className="num">{da(c.encaisse)}</b> {t('cz.collected30')}</span>
                  <span><b className="num">{num(c.nb_transactions)}</b> {t('cz.tx')}</span>
                  <span className={c.taux_rejet >= 0.12 ? 'bad' : ''}><b className="num">{pct(c.taux_rejet, 1)}</b> {t('cz.rejects')}</span>
                </div>
                <div className="till-share" aria-hidden="true"><i style={{ width: `${Math.round(c.part_encaisse * 100)}%` }} /></div>
                {c.derniere_transaction && <span className="small muted">{t('cz.last', { date: dateTime(c.derniere_transaction) })}</span>}
              </div>
              <div className="till-actions">
                <button type="button" className="icon-btn" onClick={() => { setFormError(null); setEdit({ caisse_id: c.caisse_id, nom: c.nom || c.nom_affiche, type: c.type }) }}
                  aria-label={t('cz.rename', { nom: c.nom_affiche })} title={t('cz.renameShort')}><Pencil size={15} aria-hidden="true" /></button>
                <label className="switch" title={c.actif ? t('cz.disable') : t('cz.enable')}>
                  <input type="checkbox" checked={c.actif} onChange={() => toggle(c)} aria-label={t(c.actif ? 'cz.disableNamed' : 'cz.enableNamed', { nom: c.nom_affiche })} />
                  <span aria-hidden="true" />
                </label>
              </div>
            </article>
          ))}
        </div>
      )}
      <p className="panel-foot">{t('cz.foot')}</p>
      {edit && (
        <Modal title={t(edit.caisse_id ? 'cz.renameTitle' : 'cz.addTitle')} onClose={() => setEdit(null)}>
          <form onSubmit={save} className="stack" style={{ gap: 14 }}>
            <div className="field">
              <label htmlFor="cz-name">{t('cz.name')}</label>
              <input id="cz-name" className="input" dir="auto" value={edit.nom} maxLength={40} minLength={2} required autoFocus
                placeholder={t('cz.namePh')} onChange={(e) => setEdit((x) => ({ ...x, nom: e.target.value }))} />
            </div>
            {!edit.caisse_id && (
              <div className="field">
                <span className="label">{t('cz.type')}</span>
                <div className="segmented" role="group" aria-label={t('cz.type')}>
                  <button type="button" aria-pressed={edit.type === 'comptoir'} onClick={() => setEdit((x) => ({ ...x, type: 'comptoir' }))}>{t('cz.typeCounter')}</button>
                  <button type="button" aria-pressed={edit.type === 'en_ligne'} disabled={hasOnline} onClick={() => setEdit((x) => ({ ...x, type: 'en_ligne' }))}>{t('cz.typeOnline')}</button>
                </div>
                {hasOnline && <span className="hint">{t('cz.onlineExists')}</span>}
              </div>
            )}
            <ErrorBox error={formError} />
            <div className="modal-actions" style={{ marginTop: 0 }}>
              <button type="button" className="btn" onClick={() => setEdit(null)}>{t('common.cancel')}</button>
              <button className="btn btn-primary" disabled={busy || edit.nom.trim().length < 2}>{busy ? t('common.saving') : t('common.save')}</button>
            </div>
          </form>
        </Modal>
      )}
    </Panel>
  )
}
