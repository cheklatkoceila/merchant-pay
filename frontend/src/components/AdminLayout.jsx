import { Navigate, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useEffect } from 'react'
import { ClipboardCheck, HandCoins, History, Inbox, LayoutDashboard, LogOut, Users } from 'lucide-react'
import { useApi } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { dateTime } from '../format'
import { Brand } from './Brand'
import { initials } from './Layout'
import Prefs from './Prefs'
import { Loading } from './ui'

const NAV = [
  { to: '/admin', label: 'adm.nav.overview', icon: LayoutDashboard, end: true },
  { to: '/admin/demandes', label: 'adm.nav.requests', icon: ClipboardCheck, badge: 'requests' },
  { to: '/admin/commercants', label: 'adm.nav.merchants', icon: Users },
  { to: '/admin/messages', label: 'adm.nav.messages', icon: Inbox, badge: 'messages' },
  { to: '/admin/credit', label: 'adm.nav.credit', icon: HandCoins, badge: 'credit' },
  { to: '/admin/journal', label: 'adm.nav.journal', icon: History },
]

/** Espace administrateur : réservé au jeton « admin », séparé de l'espace commerçant. */
export default function AdminLayout() {
  const { t, lang } = useLang()
  const { admin, ready, logout } = useAuth()
  const navigate = useNavigate()
  const counts = useApi(admin ? '/admin/commercants' : null, { statut: 'a_valider' })
  const inbox = useApi(admin ? '/admin/messages' : null, { statut: 'nouveau' })
  const credit = useApi(admin ? '/admin/credit/compteurs' : null)
  const reloadInbox = inbox.reload
  const reloadCredit = credit.reload
  useEffect(() => {
    const again = () => { reloadInbox(); reloadCredit() }
    window.addEventListener('mp:messages', again)
    const id = setInterval(again, 60_000)
    return () => { window.removeEventListener('mp:messages', again); clearInterval(id) }
  }, [reloadInbox, reloadCredit])
  if (!ready) return <div className="page"><Loading /></div>
  if (!admin) return <Navigate to="/admin/connexion" replace />
  const badges = {
    requests: counts.data?.comptes?.a_valider || 0, messages: inbox.data?.comptes?.nouveau || 0, credit: credit.data?.demandes_en_attente || 0,
  }

  return (
    <div className="app admin">
      <aside className="sidebar">
        <Brand to="/admin" />
        <span className="admin-badge">{t('adm.badge')}</span>
        <nav className="nav" aria-label={t('nav.main')}>
          {NAV.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink key={to} to={to} end={end}>
              <Icon size={18} aria-hidden="true" /> {t(label)}
              {badge && badges[badge] > 0 && <span className="count">{badges[badge]}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="side-card">
          <strong>{t('adm.sideTitle')}</strong>
          <p>{t('adm.sideText')}</p>
        </div>
        <div className="side-foot">{t('app.challenge')}</div>
      </aside>
      <div className="main">
        <header className="topbar">
          <span className="who">
            <span className="avatar" aria-hidden="true" style={{ background: 'linear-gradient(135deg, #e0a100, #8a5d00)' }}>{initials(admin.full_name)}</span>
            <span style={{ minWidth: 0 }}>
              <strong>{admin.full_name}</strong>
              <span className="ltr">{admin.email}</span>
            </span>
          </span>
          <div className="spacer" />
          {admin.last_login_at && <span className="asof">{t('adm.lastLogin', { date: dateTime(admin.last_login_at) })}</span>}
          <Prefs />
          <button className="icon-btn" onClick={() => { logout(); navigate('/admin/connexion', { replace: true }) }} aria-label={t('nav.logout')} title={t('nav.logout')}>
            <LogOut size={17} aria-hidden="true" style={{ transform: lang === 'ar' ? 'scaleX(-1)' : undefined }} />
          </button>
        </header>
        <main className="page"><Outlet /></main>
      </div>
      <nav className="bottom-nav" style={{ gridTemplateColumns: `repeat(${NAV.length}, 1fr)` }} aria-label={t('nav.main')}>
        {NAV.map(({ to, label, icon: Icon, end, badge }) => (
          <NavLink key={to} to={to} end={end}><Icon size={20} aria-hidden="true" />{t(label)}{badge && badges[badge] ? ` (${badges[badge]})` : ''}</NavLink>
        ))}
      </nav>
    </div>
  )
}
