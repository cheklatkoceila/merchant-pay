import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Store } from 'lucide-react'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import AuthShell, { PasswordInput, useGoogleFlow } from '../components/AuthShell'
import { GoogleButton } from '../components/Google'
import { ErrorBox } from '../components/ui'

/** Connexion des commerçants : e-mail et mot de passe, ou Google. L'administration a sa propre page (/admin/connexion),
 *  qui n'est liée nulle part dans l'espace public. */
export default function Login() {
  const t = useT()
  const { merchant, admin, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState(location.state?.email || '')
  const [motDePasse, setMotDePasse] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const google = useGoogleFlow(setError)
  if (admin) return <Navigate to="/admin" replace />
  if (merchant && !google.active.current) return <Navigate to={location.state?.from?.pathname || '/'} replace />

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      await login(email.trim(), motDePasse, 'merchant')
      navigate(location.state?.from?.pathname || '/')
    } catch (err) {
      // Adresse à confirmer : code (re)envoyé ; demande en cours d'examen : écran de suivi
      if (err.code === 'email_non_verifie') navigate('/verification', { state: err.detail })
      else if (err.code === 'compte_pending') navigate('/demande', { state: { email: err.detail?.email, message: err.message } })
      else setError(err)
    } finally { setBusy(false) }
  }

  return (
    <AuthShell title={t('login.sideTitle')} text={t('login.sideText')}>
      <form onSubmit={submit}>
        <h2>{t('login.title')}</h2>
        <p className="sub">{t('login.subtitle')}</p>
        <div className="role-single">
          <Store size={20} aria-hidden="true" />
          <span><strong>{t('login.merchant')}</strong><span>{t('login.merchantHint')}</span></span>
        </div>
        <GoogleButton onCredential={(c) => google.signIn(c)} />
        <div className="divider">{t('login.or')}</div>
        <div className="field">
          <label htmlFor="email">{t('login.email')}</label>
          <input id="email" className="input" type="email" dir="ltr" autoComplete="username" value={email}
            onChange={(e) => setEmail(e.target.value)} required />
        </div>
        <div className="field">
          <div className="label-row">
            <label htmlFor="pwd">{t('login.password')}</label>
            <Link to="/mot-de-passe-oublie" state={{ email }} className="small">{t('forgot.link')}</Link>
          </div>
          <PasswordInput id="pwd" autoComplete="current-password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} />
        </div>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block btn-large" disabled={busy || google.busy}>
          {busy ? t('login.submitting') : t('login.submit')}
        </button>
        <p className="small muted">{t('login.noAccount')} <Link to="/inscription">{t('landing.signup')}</Link></p>
      </form>
    </AuthShell>
  )
}
