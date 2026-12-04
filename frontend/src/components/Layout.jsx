import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Bell, BellRing, Calculator, FileText, Gauge, HandCoins, Layers, LayoutDashboard, Lightbulb, LogOut, Menu, ReceiptText, Sparkles, Store, Undo2, Wallet, X, Zap,
} from 'lucide-react'
import { api, refreshAll, toast, useApi } from '../api'
import { useAuth } from '../auth'
import { useLang, useT } from '../i18n'
import { dateTime } from '../format'
import { ActivitySwitcher, AddActivityDialog, useActivities } from './Activities'
import Assistant from './Assistant'
import { Brand } from './Brand'
import IdeaBox from './IdeaBox'
import { systemNotifications } from './notify'
import Prefs from './Prefs'

const NAV = [
  { to: '/', label: 'nav.dashboard', short: 'nav.home', icon: LayoutDashboard, end: true },
  { to: '/indicateurs', label: 'nav.indicators', short: 'nav.indicatorsShort', icon: Gauge },
  { to: '/transactions', label: 'nav.transactions', short: 'nav.transactions', icon: ReceiptText },
  { to: '/encaissements', label: 'nav.collections', short: 'nav.collections', icon: Wallet },
  { to: '/alertes', label: 'nav.alerts', short: 'nav.alerts', icon: BellRing, badge: true },
  { to: '/simulateur', label: 'nav.simulator', short: 'nav.simulator', icon: Calculator },
  { to: '/credit', label: 'nav.credit', short: 'nav.credit', icon: HandCoins, isNew: true },
]
const MORE = [
  { to: '/rapport', label: 'nav.report', icon: FileText },
  { to: '/profil', label: 'nav.shop', icon: Store },
]
/* Sur téléphone : quatre entrées fixes, le reste dans « Plus ». */
const MOBILE_MAIN = ['/', '/indicateurs', '/transactions', '/alertes']
const MOBILE_MORE = [...NAV.filter((n) => !MOBILE_MAIN.includes(n.to)), ...MORE]

const GLOBAL = { to: '/activites', label: 'act.global', icon: Layers }

function MobileNav({ current, multi }) {
  const t = useT()
  const { pathname } = useLocation()
  const more = multi ? [GLOBAL, ...MOBILE_MORE] : MOBILE_MORE
  const [open, setOpen] = useState(false)
  useEffect(() => { setOpen(false) }, [pathname])
  useEffect(() => {
    if (!open) return undefined
    const esc = (e) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [open])
  const moreActive = more.some((n) => pathname.startsWith(n.to))
  return (
    <>
      {open && (
        <div className="more-sheet-backdrop" onClick={() => setOpen(false)}>
          <div className="more-sheet" id="more-sheet" role="dialog" aria-modal="true" aria-label={t('nav.more')} onClick={(e) => e.stopPropagation()}>
            {more.map(({ to, label, icon: Icon, isNew }) => (
              <NavLink key={to} to={to}><Icon size={20} aria-hidden="true" /> {t(label)}{isNew && <span className="nav-new">{t('nav.newBadge')}</span>}</NavLink>
            ))}
            <button type="button" onClick={() => { setOpen(false); window.dispatchEvent(new Event('mp:assistant')) }}>
              <Sparkles size={20} aria-hidden="true" /> {t('assistant.open')}
            </button>
            <button type="button" onClick={() => { setOpen(false); window.dispatchEvent(new Event('mp:ideas')) }}>
              <Lightbulb size={20} aria-hidden="true" /> {t('idea.open')}
            </button>
          </div>
        </div>
      )}
      <nav className="bottom-nav" aria-label={t('nav.main')}>
        {NAV.filter((n) => MOBILE_MAIN.includes(n.to)).map(({ to, short, icon: Icon, end, badge }) => (
          <NavLink key={to} to={to} end={end}>
            <Icon size={20} aria-hidden="true" />{t(short)}{badge && current > 0 ? ` (${current})` : ''}
          </NavLink>
        ))}
        <button type="button" className={moreActive || open ? 'active' : ''} aria-expanded={open} aria-controls="more-sheet" onClick={() => setOpen((o) => !o)}>
          {open ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}{t('nav.more')}
        </button>
      </nav>
    </>
  )
}

export { initials } from './Activities'

function usePopover() {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false) }
    const esc = (e) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('pointerdown', close); document.removeEventListener('keydown', esc) }
  }, [])
  return { open, setOpen, ref }
}

/** Mécanisme de simulation du cahier des charges : de nouvelles transactions arrivent en direct. */
function SimulateMenu() {
  const t = useT()
  const { open, setOpen, ref } = usePopover()
  const [busy, setBusy] = useState(false)
  const run = async (fn, message) => {
    setBusy(true)
    try { const r = await fn(); toast(typeof message === 'function' ? message(r) : message); refreshAll() } catch (e) { toast(e.message) } finally { setBusy(false); setOpen(false) }
  }
  const inject = (scenario) => api('/simulation/injecter', { method: 'POST', body: { scenario, nombre: 10 } })
  return (
    <div className="popover-anchor" ref={ref}>
      <button className="btn btn-small" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-haspopup="menu" disabled={busy} aria-label={t('demo.button')}>
        <Zap size={16} aria-hidden="true" /> <span className="demo-label">{t('demo.button')}</span>
      </button>
      {open && (
        <div className="popover" role="menu">
          <p>{t('demo.text')}</p>
          <button role="menuitem" onClick={() => run(() => inject('ventes'), t('demo.salesDone'))}><ReceiptText size={17} aria-hidden="true" /> {t('demo.sales')}</button>
          <button role="menuitem" onClick={() => run(() => inject('rejets'), t('demo.rejectsDone'))}><BellRing size={17} aria-hidden="true" /> {t('demo.rejects')}</button>
          <hr />
          <button role="menuitem" onClick={() => run(() => api('/simulation/reinitialiser', { method: 'POST' }), (r) => t('demo.resetDone', { n: r?.supprimees ?? 0 }))}>
            <Undo2 size={17} aria-hidden="true" /> {t('demo.reset')}
          </button>
        </div>
      )}
    </div>
  )
}

/** Alertes en direct : interrogées chaque minute (et après chaque action de démonstration). Une nouvelle alerte
 *  s'affiche dans l'application et, si le commerçant l'a autorisé, en notification sur son téléphone ou son ordinateur. */
function useLiveAlerts(merchantId) {
  const t = useT()
  const feed = useApi(merchantId ? '/commercant/notifications' : null)
  const { reload } = feed
  useEffect(() => {
    const id = setInterval(() => { if (document.visibilityState === 'visible') reload() }, 60_000)
    const onVisible = () => { if (document.visibilityState === 'visible') reload() }
    document.addEventListener('visibilitychange', onVisible)
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', onVisible) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(() => {
    const items = feed.data?.items
    if (!items || !merchantId) return
    const key = `mp_seen_${merchantId}`
    let seen = null
    try { seen = JSON.parse(localStorage.getItem(key) || 'null') } catch { seen = null }
    const fresh = seen ? items.filter((a) => !seen.includes(a.id) && a.niveau !== 'succes') : []
    try { localStorage.setItem(key, JSON.stringify([...new Set([...(seen || []), ...items.map((a) => a.id)])].slice(-200))) } catch { /* stockage indisponible */ }
    fresh.slice(0, 3).forEach((a) => {
      toast(`${t('notif.new')} : ${a.titre}`)
      systemNotifications.show(`Merchant Pay · ${a.titre}`, a.message, '/alertes', a.id)
    })
  }, [feed.data, merchantId, t])
  return feed.data?.items || []
}

function Notifications({ alerts }) {
  const t = useT()
  const { open, setOpen, ref } = usePopover()
  const current = (alerts || []).filter((a) => a.niveau !== 'succes')
  return (
    <div className="popover-anchor" ref={ref}>
      <button className="icon-btn" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label={t('nav.alertsCount', { n: current.length })} title={t('nav.alerts')}>
        <Bell size={17} aria-hidden="true" />
        {current.length > 0 && <span className="dot" />}
      </button>
      {open && (
        <div className="popover" role="menu">
          <p>{current.length ? t('notif.title', { n: current.length }) : t('notif.none')}</p>
          {current.slice(0, 5).map((a) => (
            <Link key={a.id} to="/alertes" className="notif-item" onClick={() => setOpen(false)}>
              <span className={`alert-icon ${a.niveau}`}><BellRing size={15} aria-hidden="true" /></span>
              <span><strong>{a.titre}</strong><span>{a.message}</span></span>
            </Link>
          ))}
          <hr />
          <Link to="/alertes" className="menu-item" onClick={() => setOpen(false)}>{t('dash.allAlerts')}</Link>
        </div>
      )}
    </div>
  )
}

export function Toaster() {
  const [items, setItems] = useState([])
  useEffect(() => {
    const add = (e) => {
      const id = Math.random()
      setItems((l) => [...l, { id, ...e.detail }])
      setTimeout(() => setItems((l) => l.filter((x) => x.id !== id)), 4200)
    }
    window.addEventListener('mp:toast', add)
    return () => window.removeEventListener('mp:toast', add)
  }, [])
  return <div className="toasts" aria-live="polite">{items.map((x) => <div className="toast" key={x.id}>{x.message}</div>)}</div>
}

export default function Layout() {
  const { t, lang } = useLang()
  const { merchant, logout } = useAuth()
  const navigate = useNavigate()
  const live = useLiveAlerts(merchant?.merchant_id)
  const current = live.filter((a) => a.niveau !== 'succes').length
  const acts = useActivities()
  const multi = (acts.data?.activites || []).filter((a) => a.accessible).length > 1

  return (
    <div className="app">
      <aside className="sidebar">
        <Brand />
        {multi && (
          <nav className="nav nav-global" aria-label={t('act.global')}>
            <NavLink to="/activites"><Layers size={18} aria-hidden="true" /> {t('act.global')}</NavLink>
          </nav>
        )}
        <span className="side-section side-act" title={merchant?.business_name}>{merchant?.activite || multi ? merchant?.business_name : t('nav.section')}</span>
        <nav className="nav" aria-label={t('nav.main')}>
          {NAV.map(({ to, label, icon: Icon, end, badge, isNew }) => (
            <NavLink key={to} to={to} end={end}>
              <Icon size={18} aria-hidden="true" /> {t(label)}
              {badge && current > 0 && <span className="count" aria-label={t('nav.alertsCount', { n: current })}>{current}</span>}
              {isNew && <span className="nav-new">{t('nav.newBadge')}</span>}
            </NavLink>
          ))}
        </nav>
        <span className="side-section">{t('nav.sectionMore')}</span>
        <nav className="nav" aria-label={t('nav.sectionMore')}>
          {MORE.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to}><Icon size={18} aria-hidden="true" /> {t(label)}</NavLink>)}
        </nav>
        <div className="side-card">
          <strong>{t('assistant.title')}</strong>
          <p>{t('assistant.sideText')}</p>
          <button type="button" className="btn btn-small" onClick={() => window.dispatchEvent(new Event('mp:assistant'))}>
            <Sparkles size={15} aria-hidden="true" /> {t('assistant.open')}
          </button>
        </div>
        <button type="button" className="side-link" onClick={() => window.dispatchEvent(new Event('mp:ideas'))}>
          <Lightbulb size={17} aria-hidden="true" /> {t('idea.open')}
        </button>
        <div className="side-foot">{t('app.challenge')}</div>
      </aside>

      <div className="main">
        <header className="topbar">
          <ActivitySwitcher activities={acts.data} />
          <div className="spacer" />
          {merchant?.date_reference && <span className="asof">{t('common.dataAsOf', { date: dateTime(merchant.date_reference) })}</span>}
          <SimulateMenu />
          <Notifications alerts={live} />
          <Prefs />
          <button className="icon-btn" onClick={() => { logout(); navigate('/') }} aria-label={t('nav.logout')} title={t('nav.logout')}>
            <LogOut size={17} aria-hidden="true" style={{ transform: lang === 'ar' ? 'scaleX(-1)' : undefined }} />
          </button>
        </header>
        <main className="page">
          <Outlet />
        </main>
      </div>

      <MobileNav current={current} multi={multi} />
      <Assistant />
      <IdeaBox />
      <AddActivityDialog />
    </div>
  )
}
