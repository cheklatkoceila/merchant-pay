import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { KeyRound, MailCheck } from 'lucide-react'
import { api, toast } from '../api'
import { useT } from '../i18n'
import AuthShell, { PasswordInput } from '../components/AuthShell'
import { ErrorBox } from '../components/ui'

const strong = (p) => p.length >= 8 && /\d/.test(p)

/** Mot de passe oublié : 1. l'adresse e-mail reçoit un code ; 2. code + nouveau mot de passe. */
export default function MotDePasseOublie() {
  const t = useT()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState(location.state?.email || '')
  const [sent, setSent] = useState(null)
  const [code, setCode] = useState('')
  const [pwd, setPwd] = useState('')
  const [pwd2, setPwd2] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [wait, setWait] = useState(0)
  const codeRef = useRef(null)

  useEffect(() => {
    if (wait <= 0) return undefined
    const id = setTimeout(() => setWait((w) => w - 1), 1000)
    return () => clearTimeout(id)
  }, [wait])
  useEffect(() => { if (sent) codeRef.current?.focus() }, [sent])

  const ask = async (e) => {
    e?.preventDefault()
    setBusy(true); setError(null)
    try {
      const r = await api('/auth/mot-de-passe-oublie', { method: 'POST', body: { email: email.trim() } })
      setSent(r)
      setWait(r.delai_renvoi || 60)
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  const reset = async (e) => {
    e.preventDefault()
    setError(null)
    if (!strong(pwd)) return setError(new Error(t('register.errWeak')))
    if (pwd !== pwd2) return setError(new Error(t('register.errMismatch')))
    setBusy(true)
    try {
      const r = await api('/auth/reinitialiser-mot-de-passe', {
        method: 'POST', body: { email: email.trim(), code, mot_de_passe: pwd, confirmation_mot_de_passe: pwd2 },
      })
      toast(r.message)
      navigate('/connexion', { replace: true, state: { email: email.trim() } })
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  const status = sent && (sent.envoi === 'console' ? t('forgot.console', { email: sent.email })
    : sent.envoi === 'echec' ? t('verify.failed', { email: sent.email }) : t('forgot.sentTo', { email: sent.email }))

  return (
    <AuthShell title={t('forgot.sideTitle')} text={t('forgot.sideText')}>
      {!sent ? (
        <form onSubmit={ask}>
          <span className="verify-icon" aria-hidden="true"><KeyRound size={24} /></span>
          <h2>{t('forgot.title')}</h2>
          <p className="sub">{t('forgot.text')}</p>
          <div className="field">
            <label htmlFor="f-email">{t('login.email')}</label>
            <input id="f-email" className="input" type="email" dir="ltr" autoComplete="email" value={email}
              onChange={(e) => setEmail(e.target.value)} required autoFocus />
          </div>
          <ErrorBox error={error} />
          <button className="btn btn-primary btn-block btn-large" disabled={busy || !email.trim()}>
            {busy ? t('forgot.sending') : t('forgot.send')}
          </button>
          <p className="small muted"><Link to="/connexion" state={{ email }}>{t('forgot.back')}</Link></p>
        </form>
      ) : (
        <form onSubmit={reset}>
          <span className="verify-icon" aria-hidden="true"><MailCheck size={24} /></span>
          <h2>{t('forgot.newTitle')}</h2>
          <p className={`sub ${sent.envoi === 'echec' ? 'bad' : ''}`} role="status">{status}</p>
          <div className="field">
            <label htmlFor="f-code">{t('verify.code')}</label>
            <input id="f-code" ref={codeRef} className="input code-input" dir="ltr" inputMode="numeric" autoComplete="one-time-code"
              pattern="[0-9]*" maxLength={6} placeholder="••••••" value={code} required aria-describedby="f-hint"
              onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))} />
            <span className="hint" id="f-hint">{t('verify.validity', { minutes: sent.minutes || 10 })}</span>
          </div>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="f-pwd">{t('forgot.newPassword')}</label>
              <PasswordInput id="f-pwd" autoComplete="new-password" value={pwd} onChange={(e) => setPwd(e.target.value)} describedBy="f-pwd-hint" />
              <span className={`hint ${pwd && strong(pwd) ? 'good' : ''}`} id="f-pwd-hint">{t('register.passwordHint')}</span>
            </div>
            <div className="field">
              <label htmlFor="f-pwd2">{t('register.confirm')}</label>
              <PasswordInput id="f-pwd2" autoComplete="new-password" value={pwd2} onChange={(e) => setPwd2(e.target.value)}
                invalid={pwd2 !== '' && pwd2 !== pwd} />
              {pwd2 !== '' && pwd2 !== pwd && <span className="hint bad">{t('register.errMismatch')}</span>}
            </div>
          </div>
          <ErrorBox error={error} />
          <button className="btn btn-primary btn-block btn-large" disabled={busy || code.length !== 6}>
            {busy ? t('common.saving') : t('forgot.save')}
          </button>
          <button type="button" className="btn btn-block" onClick={() => ask()} disabled={wait > 0 || busy}>
            {wait > 0 ? t('verify.resendIn', { n: wait }) : t('verify.resend')}
          </button>
          <p className="small muted">
            <button type="button" className="link-btn" onClick={() => { setSent(null); setCode(''); setError(null) }}>{t('forgot.otherEmail')}</button>
          </p>
        </form>
      )}
    </AuthShell>
  )
}
