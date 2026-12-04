import { useEffect, useRef, useState } from 'react'
import { BellRing, CircleAlert, CircleCheck, Info, MailCheck, Smartphone } from 'lucide-react'
import { api, toast } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import { dateTime } from '../format'
import { PasswordInput } from './AuthShell'
import { systemNotifications } from './notify'
import { ErrorBox, Panel } from './ui'

/** Alias Gmail (prenom+alertes@gmail.com) : une autre adresse pour Gmail, qui arrive dans la même boîte. */
const alias = (email) => {
  const [user, domain] = String(email || '').split('@')
  return user && domain ? `${user.split('+')[0]}+alertes@${domain}` : 'prenom+alertes@gmail.com'
}

/** Ce qui s'est passé au dernier envoi : quand, à qui, et si le message est vraiment parti. */
function LastSend({ info }) {
  const t = useT()
  const d = info?.dernier
  if (!d) return <p className="nt-last muted"><Info size={15} aria-hidden="true" /> {t('nt.last.none')}</p>
  const ok = d.resultat === 'email'
  const Icon = ok ? CircleCheck : d.resultat === 'echec' ? CircleAlert : Info
  return (
    <p className={`nt-last r-${d.resultat}`} role="status">
      <Icon size={15} aria-hidden="true" />
      <span>{t(`nt.last.${d.resultat}`, { d: dateTime(d.date), n: d.nombre, email: d.adresse })}</span>
    </p>
  )
}

const strong = (p) => p.length >= 8 && /\d/.test(p)

/** Notifications : alertes par e-mail (reçues sur le téléphone) et notifications du navigateur ou du système. */
export function NotificationsPanel() {
  const t = useT()
  const { merchant, reloadMerchant } = useAuth()
  const [busy, setBusy] = useState(false)
  const [perm, setPerm] = useState(systemNotifications.permission())
  const on = Boolean(merchant?.notif_email)
  const info = merchant?.alertes_email || { adresse: merchant?.email, livrable: true, serveur: true, frequence_minutes: 2 }
  const [addr, setAddr] = useState(merchant?.alert_email || '')
  const [result, setResult] = useState(null)
  const field = useRef(null)
  useEffect(() => { setAddr(merchant?.alert_email || '') }, [merchant?.alert_email])

  // Après l'activation, un changement d'adresse ou un test : la phrase du serveur reste affichée (pas seulement un toast)
  const show = (r, fallback) => {
    const message = r?.envoi_alertes?.message || r?.message || fallback
    const kind = r?.envoi_alertes?.resultat || r?.envoi || 'info'
    if (message) { setResult({ message, kind }); toast(message) }
  }
  const setEmail = async (value) => {
    setBusy(true)
    setResult(null)
    try {
      const r = await api('/commercant/moi', { method: 'PUT', body: { notif_email: value } })
      await reloadMerchant()
      if (value) show(r, t('nt.emailOnNow', { email: info.adresse }))
      else toast(t('nt.emailOff'))
    } catch (e) { toast(e.message) } finally { setBusy(false) }
  }
  const saveAddr = async (e) => {
    e.preventDefault()
    const value = addr.trim()
    if (value && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value)) { toast(t('nt.invalid')); return }
    setBusy(true)
    try {
      const r = await api('/commercant/moi', { method: 'PUT', body: { alert_email: value } })
      await reloadMerchant()
      show(r, t('nt.saved', { email: value || merchant.email }))
    } catch (err) { toast(err.message) } finally { setBusy(false) }
  }
  const test = async () => {
    setBusy(true)
    try { const r = await api('/commercant/notifications/test', { method: 'POST' }); await reloadMerchant(); show(r) } catch (e) { toast(e.message) } finally { setBusy(false) }
  }
  const fixAddress = () => { field.current?.focus(); field.current?.select?.() }
  const enableSystem = async () => {
    const p = await systemNotifications.request()
    setPerm(p)
    if (p === 'granted') systemNotifications.show(t('nt.testTitle'), t('nt.testBody'), '/alertes')
    else if (p === 'denied') toast(t('nt.denied'))
  }

  return (
    <Panel title={t('nt.title')} subtitle={t('nt.sub')}>
      <div className="setting-row">
        <span className="setting-ic" aria-hidden="true"><MailCheck size={18} /></span>
        <div>
          <strong id="nt-email-label">{t('nt.email')}</strong>
          <p className="small muted">{t('nt.emailText', { email: info.adresse || '' })}</p>
        </div>
        <label className="switch">
          <input type="checkbox" checked={on} disabled={busy} onChange={(e) => setEmail(e.target.checked)} aria-labelledby="nt-email-label" />
          <span aria-hidden="true" />
        </label>
      </div>
      {on && (
        <div className="nt-more">
          {!info.livrable && (
            <div className="nt-warn nt-warn-strong" role="alert">
              <CircleAlert size={18} aria-hidden="true" />
              <div>
                <p>{t('nt.demoAddrLong', { email: info.adresse })}</p>
                <button type="button" className="btn btn-small btn-primary" onClick={fixAddress}>{t('nt.demoFix')}</button>
              </div>
            </div>
          )}
          <form className="nt-addr" onSubmit={saveAddr} noValidate>
            <label htmlFor="nt-addr">{t('nt.recipient')}</label>
            <div className="nt-addr-row">
              <input id="nt-addr" ref={field} className="input" type="email" dir="ltr" autoComplete="email" maxLength={120} value={addr}
                placeholder={merchant?.email} onChange={(e) => setAddr(e.target.value)} aria-describedby="nt-addr-help" />
              <button type="submit" className="btn btn-small" disabled={busy || addr.trim() === (merchant?.alert_email || '')}>{t('nt.save')}</button>
            </div>
            <p id="nt-addr-help" className="small muted">{t('nt.recipientHelp', { email: merchant?.email || '' })}</p>
          </form>
          {info.livrable && !info.serveur && <p className="nt-warn">{t('nt.noServer')}</p>}
          {info.livrable && info.meme_expediteur && <p className="nt-warn">{t('nt.sameSender', { email: info.adresse, alias: alias(info.adresse) })}</p>}
          {/* l'envoi lui-même est décrit par « Dernier envoi » ; on garde ici ce qu'il ne dit pas (rien à envoyer, échec) */}
          {result && (result.kind === 'rien' || result.kind === 'echec') && <p className={`nt-result r-${result.kind}`} role="status">{result.message}</p>}
          {(info.serveur || info.dernier?.resultat !== 'console') && <LastSend info={info} />}
          {info.dernier?.resultat === 'email' && <p className="small muted">{t('nt.spam')}</p>}
          <p className="small muted">{t('nt.instant', { n: info.frequence_minutes })}</p>
          <button type="button" className="btn btn-small" disabled={busy} onClick={test}><BellRing size={15} aria-hidden="true" /> {t('nt.test')}</button>
        </div>
      )}
      <div className="setting-row">
        <span className="setting-ic" aria-hidden="true"><Smartphone size={18} /></span>
        <div>
          <strong>{t('nt.system')}</strong>
          <p className="small muted">
            {perm === 'unsupported' ? t('nt.unsupported') : perm === 'granted' ? t('nt.granted') : perm === 'denied' ? t('nt.deniedText') : t('nt.systemText')}
          </p>
        </div>
        {perm !== 'granted' && perm !== 'unsupported' && perm !== 'denied' && (
          <button type="button" className="btn btn-small" onClick={enableSystem}>{t('nt.enable')}</button>
        )}
        {perm === 'granted' && (
          <button type="button" className="btn btn-small" onClick={() => systemNotifications.show(t('nt.testTitle'), t('nt.testBody'), '/alertes')}>{t('nt.try')}</button>
        )}
      </div>
    </Panel>
  )
}

/** Changer de mot de passe (ou en définir un pour un compte ouvert avec Google). */
export function PasswordPanel() {
  const t = useT()
  const { merchant } = useAuth()
  const google = merchant?.auth_provider === 'google'
  const [f, setF] = useState({ actuel: '', nouveau: '', confirmation: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }))

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    if (!strong(f.nouveau)) return setError(new Error(t('register.errWeak')))
    if (f.nouveau !== f.confirmation) return setError(new Error(t('register.errMismatch')))
    setBusy(true)
    try {
      const r = await api('/commercant/mot-de-passe', { method: 'POST', body: f })
      toast(r.message)
      setF({ actuel: '', nouveau: '', confirmation: '' })
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  return (
    <Panel title={t('pw.title')} subtitle={google ? t('pw.subGoogle') : t('pw.sub')}>
      <form onSubmit={submit} className="stack" style={{ gap: 12 }}>
        {!google && (
          <div className="field">
            <label htmlFor="pw-cur">{t('pw.current')}</label>
            <PasswordInput id="pw-cur" autoComplete="current-password" value={f.actuel} onChange={set('actuel')} />
          </div>
        )}
        <div className="form-grid">
          <div className="field">
            <label htmlFor="pw-new">{t('forgot.newPassword')}</label>
            <PasswordInput id="pw-new" autoComplete="new-password" value={f.nouveau} onChange={set('nouveau')} describedBy="pw-hint" />
            <span className={`hint ${f.nouveau && strong(f.nouveau) ? 'good' : ''}`} id="pw-hint">{t('register.passwordHint')}</span>
          </div>
          <div className="field">
            <label htmlFor="pw-new2">{t('register.confirm')}</label>
            <PasswordInput id="pw-new2" autoComplete="new-password" value={f.confirmation} onChange={set('confirmation')}
              invalid={f.confirmation !== '' && f.confirmation !== f.nouveau} />
          </div>
        </div>
        <ErrorBox error={error} />
        <div><button className="btn btn-primary" disabled={busy}>{busy ? t('common.saving') : t('pw.save')}</button></div>
      </form>
    </Panel>
  )
}
