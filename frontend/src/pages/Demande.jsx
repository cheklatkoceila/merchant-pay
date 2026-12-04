import { Link, useLocation } from 'react-router-dom'
import { FileSearch } from 'lucide-react'
import { useT } from '../i18n'
import AuthShell from '../components/AuthShell'
import { Steps } from './Register'

/** Suivi de la demande : registre de commerce en cours d'examen par l'administrateur. */
export default function Demande() {
  const t = useT()
  const { state } = useLocation()
  return (
    <AuthShell title={t('request.sideTitle')} text={t('request.sideText')}>
      <div className="auth-card">
        <Steps current={3} />
        <span className="verify-icon" aria-hidden="true"><FileSearch size={24} /></span>
        <h2>{t('request.title')}</h2>
        <p className="sub">{state?.message || t('request.text')}</p>
        {state?.email && <p className="notice-box">{t('request.emailInfo', { email: state.email })}</p>}
        <ol className="synth-list">
          <li>{t('request.s1')}</li>
          <li>{t('request.s2')}</li>
          <li>{t('request.s3')}</li>
        </ol>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <Link className="btn btn-primary" to="/connexion" state={{ email: state?.email }}>{t('request.login')}</Link>
          <Link className="btn" to="/">{t('request.home')}</Link>
        </div>
      </div>
    </AuthShell>
  )
}
