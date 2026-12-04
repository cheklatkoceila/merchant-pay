import { useEffect, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { ShieldCheck } from 'lucide-react'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import AuthShell, { PasswordInput } from '../components/AuthShell'
import { ErrorBox } from '../components/ui'

/** Connexion de l'administration (banque ou SATIM), sur sa propre adresse : /admin/connexion.
 *  Elle n'apparaît ni sur l'accueil ni sur la connexion des commerçants. */
export default function AdminLogin() {
  const t = useT()
  const { admin, merchant, login, logout } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [motDePasse, setMotDePasse] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    const before = document.title
    document.title = `${t('login.adminTitle')} | Merchant Pay`
    const robots = document.createElement('meta')
    robots.name = 'robots'
    robots.content = 'noindex, nofollow'
    document.head.appendChild(robots)
    return () => { document.title = before; robots.remove() }
  }, [t])
  if (admin) return <Navigate to="/admin" replace />

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      if (merchant) logout() // une seule session à la fois sur ce navigateur
      await login(email.trim(), motDePasse, 'admin')
      navigate('/admin', { replace: true })
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  return (
    <AuthShell title={t('login.adminSideTitle')} text={t('login.adminSideText')}>
      <form onSubmit={submit}>
        <h2>{t('login.adminTitle')}</h2>
        <p className="sub">{t('login.adminSubtitle')}</p>
        <div className="role-single is-admin">
          <ShieldCheck size={20} aria-hidden="true" />
          <span><strong>{t('login.admin')}</strong><span>{t('login.adminHint')}</span></span>
        </div>
        <div className="field">
          <label htmlFor="admin-email">{t('login.email')}</label>
          <input id="admin-email" className="input" type="email" dir="ltr" autoComplete="username" value={email}
            onChange={(e) => setEmail(e.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="admin-pwd">{t('login.password')}</label>
          <PasswordInput id="admin-pwd" autoComplete="current-password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} />
        </div>
        <ErrorBox error={error} />
        <button className="btn btn-primary btn-block btn-large" disabled={busy}>
          {busy ? t('login.submitting') : t('login.adminSubmit')}
        </button>
        <p className="small muted">{t('login.adminPrivate')}</p>
      </form>
    </AuthShell>
  )
}
