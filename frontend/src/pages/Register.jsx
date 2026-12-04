import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { CheckCircle2, FileUp } from 'lucide-react'
import { useApi } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import AuthShell, { PasswordInput, useGoogleFlow } from '../components/AuthShell'
import { GoogleButton, GoogleLogo, NoticeDialog } from '../components/Google'
import { ErrorBox } from '../components/ui'

const strong = (p) => p.length >= 8 && /\d/.test(p)
const DOC_TYPES = ['application/pdf', 'image/jpeg', 'image/png', 'image/webp']
const MAX = 8 * 1024 * 1024

export function Steps({ current, skipEmail = false }) {
  const t = useT()
  const steps = ['steps.request', 'steps.email', 'steps.review']
  return (
    <div className="steps-mini" aria-label={t('steps.label')}>
      {steps.map((k, i) => {
        const done = i + 1 < current || (skipEmail && i === 1)
        return (
          <span key={k} className={i + 1 === current ? 'on' : done ? 'done' : ''} aria-current={i + 1 === current ? 'step' : undefined}>
            <b>{i + 1}</b>{t(k === 'steps.email' && skipEmail ? 'steps.emailGoogle' : k)}
          </span>
        )
      })}
    </div>
  )
}

/** Demande d'ouverture de compte : informations, registre de commerce, mot de passe et consentement (loi 18-07). */
export default function Register() {
  const t = useT()
  const { merchant, admin, register } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const prefill = location.state?.google || {}
  const meta = useApi('/meta')
  const [form, setForm] = useState({
    owner_name: prefill.nom || '', email: prefill.email || '', phone: '', business_name: '', category: 'Food & Dining', city: '',
    mot_de_passe: '', confirmation_mot_de_passe: '', accepte_conditions: false,
  })
  const [file, setFile] = useState(null)
  const [over, setOver] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState(false)
  const input = useRef(null)
  const google = useGoogleFlow(setError)
  // Retour de Google pendant que la page est ouverte : l'adresse et le nom vérifiés remplissent le formulaire
  useEffect(() => {
    if (prefill.email) setForm((f) => ({ ...f, email: prefill.email, owner_name: f.owner_name || prefill.nom || '' }))
  }, [prefill.email, prefill.nom])
  if (admin) return <Navigate to="/admin" replace />
  if (merchant && !google.active.current) return <Navigate to="/" replace />
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }))
  const mismatch = form.confirmation_mot_de_passe !== '' && form.confirmation_mot_de_passe !== form.mot_de_passe

  const pick = (f) => {
    setError(null)
    if (!f) return
    if (!DOC_TYPES.includes(f.type)) return setError(new Error(t('register.docType')))
    if (f.size > MAX) return setError(new Error(t('register.docSize')))
    setFile(f)
  }

  // Inscription commencée avec Google : adresse vérifiée par Google, mot de passe facultatif, pas de code à saisir
  const viaGoogle = Boolean(prefill.ticket)
  const wantsPassword = !viaGoogle || form.mot_de_passe !== ''

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    if (!file) return setError(new Error(t('register.docRequired')))
    if (wantsPassword && !strong(form.mot_de_passe)) return setError(new Error(t('register.errWeak')))
    if (wantsPassword && form.mot_de_passe !== form.confirmation_mot_de_passe) return setError(new Error(t('register.errMismatch')))
    if (!form.accepte_conditions) return setError(new Error(t('register.errConsent')))
    const data = new FormData()
    Object.entries({ ...form, email: form.email.trim(), address: '' }).forEach(([k, v]) => data.append(k, typeof v === 'boolean' ? String(v) : v))
    if (viaGoogle) data.append('google_ticket', prefill.ticket)
    data.append('document', file)
    setBusy(true)
    try {
      const r = await register(data)
      if (r.verification_requise === false) navigate('/demande', { state: { email: r.email, message: r.message, confirmed: true } })
      else navigate('/verification', { state: r })
    } catch (err) {
      // Ticket Google expiré (30 min) : on repasse par Google
      if (viaGoogle && err.status === 401) navigate('/inscription', { replace: true, state: {} })
      setError(err)
    } finally { setBusy(false) }
  }

  return (
    <AuthShell title={t('register.sideTitle')} text={t('register.sideText')}>
      <form onSubmit={submit}>
        <Steps current={1} skipEmail={viaGoogle} />
        <h2>{t('register.title')}</h2>
        <p className="sub">{t('register.subtitle')}</p>
        {prefill.email
          ? (
            <p className="notice-box google-box">
              <GoogleLogo size={18} />
              <span>{t(viaGoogle ? 'register.fromGoogleVerified' : 'register.fromGoogle', { email: prefill.email })}</span>
            </p>
          )
          : (
            <>
              <GoogleButton onCredential={(c) => google.signIn(c)} />
              <div className="divider">{t('login.or')}</div>
            </>
          )}

        <div className="fieldset-title">{t('register.you')}</div>
        <div className="field">
          <label htmlFor="owner">{t('register.fullName')}</label>
          <input id="owner" className="input" dir="auto" autoComplete="name" value={form.owner_name} onChange={set('owner_name')} required minLength={3} />
        </div>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="email">{t('register.email')}</label>
            <input id="email" className="input" type="email" dir="ltr" autoComplete="email" value={form.email} onChange={set('email')} required
              readOnly={viaGoogle} aria-describedby={viaGoogle ? 'email-hint' : undefined} />
            {viaGoogle && <span className="hint good" id="email-hint">{t('register.emailVerifiedByGoogle')}</span>}
          </div>
          <div className="field">
            <label htmlFor="phone">{t('register.phone')}</label>
            <input id="phone" className="input" type="tel" dir="ltr" autoComplete="tel" inputMode="tel" value={form.phone}
              onChange={set('phone')} required aria-describedby="phone-hint" />
            <span className="hint" id="phone-hint">{t('register.phoneHint')}</span>
          </div>
        </div>

        <div className="fieldset-title">{t('register.business')}</div>
        <div className="field">
          <label htmlFor="bn">{t('register.businessName')}</label>
          <input id="bn" className="input" dir="auto" autoComplete="organization" value={form.business_name} onChange={set('business_name')} required minLength={2} />
        </div>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="cat">{t('register.activity')}</label>
            <select id="cat" className="input" value={form.category} onChange={set('category')}>
              {(meta.data?.categories || []).map((c) => <option key={c.valeur} value={c.valeur}>{c.libelle}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="city">{t('register.city')}</label>
            <input id="city" className="input" dir="auto" autoComplete="address-level2" value={form.city} onChange={set('city')} />
          </div>
        </div>
        <div className="field">
          <span className="label" id="doc-label">{t('register.document')}</span>
          <div className={`dropzone ${over ? 'over' : ''} ${file ? 'done' : ''}`} role="button" tabIndex={0} aria-labelledby="doc-label doc-dz doc-pick"
            onClick={() => input.current?.click()}
            onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), input.current?.click())}
            onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files?.[0]) }}>
            <span className="dz-icon">{file ? <CheckCircle2 size={22} aria-hidden="true" /> : <FileUp size={22} aria-hidden="true" />}</span>
            <span id="doc-dz">
              <strong>{file ? file.name : t('register.docDrop')}</strong>
              <span id="doc-hint">{file ? `${(file.size / 1024 / 1024).toFixed(1)} Mo` : t('register.docHint')}</span>
            </span>
            <span id="doc-pick" className="btn btn-small">{file ? t('register.docChange') : t('register.docPick')}</span>
          </div>
          <input ref={input} type="file" accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/jpeg,image/png,image/webp" hidden
            onChange={(e) => pick(e.target.files?.[0])} />
        </div>

        <div className="fieldset-title">{t('register.security')}</div>
        {viaGoogle && <p className="small muted" style={{ marginTop: -4, marginBottom: 10 }}>{t('register.passwordOptional')}</p>}
        <div className="form-grid">
          <div className="field">
            <label htmlFor="pwd">{t('register.password')}</label>
            <PasswordInput id="pwd" autoComplete="new-password" value={form.mot_de_passe} onChange={set('mot_de_passe')} describedBy="pwd-hint" required={!viaGoogle} />
            <span className={`hint ${form.mot_de_passe && strong(form.mot_de_passe) ? 'good' : ''}`} id="pwd-hint">{t('register.passwordHint')}</span>
          </div>
          <div className="field">
            <label htmlFor="pwd2">{t('register.confirm')}</label>
            <PasswordInput id="pwd2" autoComplete="new-password" value={form.confirmation_mot_de_passe} onChange={set('confirmation_mot_de_passe')}
              invalid={mismatch} describedBy={mismatch ? 'pwd2-err' : undefined} required={wantsPassword} />
            {mismatch && <span className="hint bad" id="pwd2-err">{t('register.errMismatch')}</span>}
          </div>
        </div>

        <label className="check">
          <input type="checkbox" checked={form.accepte_conditions} onChange={set('accepte_conditions')} />
          <span>
            {t('register.consent')}{' '}
            <button type="button" className="link-btn" onClick={() => setNotice(true)}>{t('register.readNotice')}</button>
          </span>
        </label>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block btn-large" disabled={busy || google.busy}>{busy ? t('register.submitting') : t('register.submit')}</button>
        <p className="small muted">{t('register.haveAccount')} <Link to="/connexion">{t('landing.login')}</Link></p>
      </form>
      {notice && <NoticeDialog onClose={() => setNotice(false)} />}
    </AuthShell>
  )
}
