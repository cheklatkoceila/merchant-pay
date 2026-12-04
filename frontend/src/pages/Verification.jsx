import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { MailCheck } from 'lucide-react'
import { toast, useApi } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import AuthShell from '../components/AuthShell'
import { Steps } from './Register'
import { ErrorBox } from '../components/ui'

/** Confirmation de l'adresse e-mail : code à 6 chiffres reçu après l'inscription (ou après une connexion non confirmée). */
export default function Verification() {
  const t = useT()
  const { merchant, verifyEmail, resendCode } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [sp] = useSearchParams()
  const initial = location.state || {}
  const [email, setEmail] = useState(initial.email || sp.get('email') || '')
  const [info, setInfo] = useState(initial.email ? initial : null)
  const [code, setCode] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [wait, setWait] = useState(initial.delai_renvoi ?? 0)
  const meta = useApi('/meta')
  const done = useRef(false)
  const inputRef = useRef(null)

  useEffect(() => {
    if (wait <= 0) return undefined
    const id = setTimeout(() => setWait((w) => w - 1), 1000)
    return () => clearTimeout(id)
  }, [wait])
  useEffect(() => { inputRef.current?.focus() }, [])

  if (merchant && !done.current) return <Navigate to="/" replace />

  const submit = async (value = code) => {
    const digits = value.replace(/\D/g, '')
    if (digits.length !== 6 || !email) return
    setBusy(true); setError(null)
    done.current = true
    try {
      const r = await verifyEmail(email.trim(), digits)
      if (r.access_token) {
        toast(t('verify.done'))
        navigate('/', { replace: true })
      } else {
        // Adresse confirmée : la demande part en validation chez l'administrateur
        navigate('/demande', { replace: true, state: { email: r.email, message: r.message, confirmed: true } })
      }
    } catch (err) {
      done.current = false
      setError(err)
      setCode('')
      inputRef.current?.focus()
    } finally { setBusy(false) }
  }

  const onChange = (e) => {
    const digits = e.target.value.replace(/\D/g, '').slice(0, 6)
    setCode(digits)
    if (digits.length === 6) submit(digits)
  }

  const resend = async () => {
    setError(null)
    try {
      const r = await resendCode(email.trim())
      setInfo(r)
      setWait(r.delai_renvoi || 60)
      toast(t('verify.resent'))
    } catch (err) { setError(err) }
  }

  // « deja_envoye » : un code récent est toujours valable ; on indique où il a été envoyé
  const mode = info?.envoi === 'deja_envoye' ? (meta.data?.envoi_email === 'console' ? 'console' : 'email') : info?.envoi
  const status = !info ? null
    : mode === 'console' ? t('verify.console', { email: info.email })
      : mode === 'echec' ? t('verify.failed', { email: info.email })
        : t('verify.sentTo', { email: info.email })

  return (
    <AuthShell title={t('verify.sideTitle')} text={t('verify.sideText')}>
      <form onSubmit={(e) => { e.preventDefault(); submit() }}>
        <Steps current={2} />
        <span className="verify-icon" aria-hidden="true"><MailCheck size={24} /></span>
        <h2>{t('verify.title')}</h2>
        {status && <p className={`sub ${mode === 'echec' ? 'bad' : ''}`} role="status">{status}</p>}
        {!initial.email && (
          <div className="field">
            <label htmlFor="v-email">{t('login.email')}</label>
            <input id="v-email" className="input" type="email" dir="ltr" autoComplete="email" value={email}
              onChange={(e) => setEmail(e.target.value)} required />
          </div>
        )}
        <div className="field">
          <label htmlFor="v-code">{t('verify.code')}</label>
          <input id="v-code" ref={inputRef} className="input code-input" dir="ltr" inputMode="numeric" autoComplete="one-time-code"
            pattern="[0-9]*" maxLength={6} placeholder="••••••" value={code} onChange={onChange} required aria-describedby="v-hint" />
          <span className="hint" id="v-hint">{t('verify.validity', { minutes: info?.minutes || 10 })}</span>
        </div>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block btn-large" disabled={busy || code.length !== 6}>
          {busy ? t('verify.submitting') : t('verify.submit')}
        </button>
        <button type="button" className="btn btn-block" onClick={resend} disabled={wait > 0 || !email}>
          {wait > 0 ? t('verify.resendIn', { n: wait }) : t('verify.resend')}
        </button>
        <p className="small muted">{t('verify.wrongEmail')} <Link to="/inscription">{t('verify.editSignup')}</Link></p>
      </form>
    </AuthShell>
  )
}
