import { useEffect, useState } from 'react'
import { api, refreshAll, toast, useApi } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import { currency } from '../format'
import { ErrorBox } from './ui'

export const ALERT_FIELDS = [
  { key: 'monthly_goal', label: 'set.goal', type: 'number', min: 0, step: 10000, hint: 'set.goalHint', span: 2 },
  { key: 'drop_threshold_pct', label: 'set.drop', type: 'number', min: 1, max: 100, hint: 'set.dropHint' },
  { key: 'inactivity_days', label: 'set.idle', type: 'number', min: 1, max: 60, hint: 'set.idleHint' },
  { key: 'rejection_increase_pts', label: 'set.rej', type: 'number', min: 1, max: 100, hint: 'set.rejHint', span: 2 },
  { key: 'charges_mensuelles', label: 'set.charges', type: 'number', min: 0, step: 10000, hint: 'set.chargesHint', span: 2 },
]
export const INFO_FIELDS = [
  { key: 'owner_name', label: 'set.owner', type: 'text', span: 2, autoComplete: 'name' },
  { key: 'business_name', label: 'set.business', type: 'text', span: 2, autoComplete: 'organization' },
  { key: 'category', label: 'set.activity', type: 'select', span: 2, hint: 'set.activityHint' },
  { key: 'city', label: 'set.city', type: 'text', autoComplete: 'address-level2' },
  { key: 'phone', label: 'set.phone', type: 'tel', autoComplete: 'tel' },
  { key: 'address', label: 'set.address', type: 'text', span: 2, autoComplete: 'street-address' },
  { key: 'email', label: 'set.email', type: 'email', span: 2, autoComplete: 'email' },
]

export default function SettingsForm({ fields, submitLabel }) {
  const t = useT()
  const { merchant, reloadMerchant } = useAuth()
  const [values, setValues] = useState({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const meta = useApi(fields.some((f) => f.type === 'select') ? '/meta' : null)
  useEffect(() => {
    if (merchant) setValues(Object.fromEntries(fields.map((f) => [f.key, merchant[f.key] ?? ''])))
  }, [merchant, fields])

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError(null)
    const body = Object.fromEntries(fields.map((f) => [f.key, f.type === 'number' ? Number(values[f.key]) : values[f.key]]))
    try {
      await api('/commercant/moi', { method: 'PUT', body })
      await reloadMerchant()
      refreshAll()
      toast(t('common.saved'))
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  return (
    <form onSubmit={submit} className="stack" style={{ gap: 14 }}>
      <div className="form-grid">
        {fields.map((f) => (
          <div className={`field ${f.span === 2 ? 'span-2' : ''}`} key={f.key}>
            <label htmlFor={`sf-${f.key}`}>{t(f.label, { cur: currency() })}</label>
            {f.type === 'select' ? (
              <select id={`sf-${f.key}`} className="input" value={values[f.key] ?? ''}
                onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))}>
                {(meta.data?.categories || []).map((c) => <option key={c.valeur} value={c.valeur}>{c.libelle}</option>)}
              </select>
            ) : (
              <input id={`sf-${f.key}`} className="input" type={f.type} min={f.min} max={f.max} step={f.step || 'any'}
                autoComplete={f.autoComplete} dir={['email', 'tel', 'number'].includes(f.type) ? 'ltr' : 'auto'}
                value={values[f.key] ?? ''} onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))} />
            )}
            {f.hint && <span className="hint">{t(f.hint)}</span>}
          </div>
        ))}
      </div>
      <ErrorBox error={error} />
      <div><button className="btn btn-primary" disabled={busy}>{busy ? t('common.saving') : (submitLabel || t('common.save'))}</button></div>
    </form>
  )
}
