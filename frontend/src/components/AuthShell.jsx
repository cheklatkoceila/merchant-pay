import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Eye, EyeOff, LineChart, MessagesSquare, ShieldCheck } from 'lucide-react'
import { toast } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import { Brand } from './Brand'
import Prefs from './Prefs'

/** Mise en page des écrans d'authentification : panneau de marque (motif zellige) et formulaire. */
export default function AuthShell({ title, text, children }) {
  const t = useT()
  return (
    <div className="auth">
      <aside className="auth-side">
        <Brand large size={46} />
        <div>
          <h1>{title}</h1>
          <p>{text}</p>
        </div>
        <ul className="auth-points">
          <li><LineChart size={18} aria-hidden="true" />{t('auth.p1')}</li>
          <li><MessagesSquare size={18} aria-hidden="true" />{t('auth.p2')}</li>
          <li><ShieldCheck size={18} aria-hidden="true" />{t('auth.p3')}</li>
        </ul>
      </aside>
      <main className="auth-main">
        <div className="auth-top"><Prefs /></div>
        <div className="auth-form">{children}</div>
      </main>
    </div>
  )
}

export function PasswordInput({ id, value, onChange, autoComplete, invalid, describedBy, required = true }) {
  const t = useT()
  const [show, setShow] = useState(false)
  return (
    <div className="input-wrap">
      <input id={id} className="input" type={show ? 'text' : 'password'} dir="ltr" autoComplete={autoComplete} value={value}
        onChange={onChange} required={required} aria-invalid={invalid || undefined} aria-describedby={describedBy} />
      <button type="button" className="icon-btn reveal" onClick={() => setShow((s) => !s)}
        aria-label={show ? t('login.hide') : t('login.show')} aria-pressed={show}>
        {show ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
      </button>
    </div>
  )
}

/** Connexion Google : compte existant -> tableau de bord ; adresse inconnue -> formulaire d'inscription pré-rempli. */
export function useGoogleFlow(setError) {
  const { loginWithGoogle } = useAuth()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const active = useRef(false)
  const signIn = async (credential) => {
    setError(null); setBusy(true)
    active.current = true
    try {
      await loginWithGoogle(credential)
      navigate('/')
    } catch (err) {
      active.current = false
      if (err.code === 'inscription_requise') {
        toast(err.message)
        // Le ticket signé par le serveur prouve que Google a vérifié l'adresse : pas de code e-mail à saisir
        navigate('/inscription', { state: { google: { email: err.detail?.email, nom: err.detail?.nom, ticket: err.detail?.ticket } } })
      } else setError(err)
    } finally { setBusy(false) }
  }
  return { signIn, busy, active }
}
