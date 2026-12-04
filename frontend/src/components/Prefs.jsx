import { useEffect, useId, useRef, useState } from 'react'
import { Check, ChevronDown, Moon, Sun } from 'lucide-react'
import { LANGS, useLang } from '../i18n'
import { useTheme } from '../theme'
import Flag from './Flag'

/** Menu déroulant des langues : drapeau et nom de chaque langue, coche sur la langue active.
 *  Clavier : Entrée, Espace ou flèche bas pour ouvrir ; flèches, Début et Fin pour se déplacer ; Échap pour fermer.
 *  placement="top" ouvre le menu vers le haut (pied de page). */
export function LangMenu({ placement = 'bottom' }) {
  const { lang, setLang, t } = useLang()
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const root = useRef(null)
  const trigger = useRef(null)
  const items = useRef([])
  const id = useId()
  const current = LANGS.find((l) => l.code === lang) || LANGS[0]
  const currentIdx = Math.max(0, LANGS.findIndex((l) => l.code === lang))

  useEffect(() => {
    if (!open) return undefined
    const onDown = (e) => { if (!root.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('pointerdown', onDown)
    return () => document.removeEventListener('pointerdown', onDown)
  }, [open])
  useEffect(() => { if (open) items.current[active]?.focus() }, [open, active])

  const show = (idx = currentIdx) => { setActive(idx); setOpen(true) }
  const hide = (refocus = true) => { setOpen(false); if (refocus) trigger.current?.focus() }
  const choose = (code) => { hide(); if (code !== lang) setLang(code) }

  const onTriggerKey = (e) => {
    if (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ') { e.preventDefault(); show() }
    else if (e.key === 'ArrowUp') { e.preventDefault(); show(LANGS.length - 1) }
    else if (e.key === 'Escape' && open) { e.preventDefault(); hide() }
  }
  const onMenuKey = (e) => {
    const n = LANGS.length
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => (a + 1) % n) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => (a - 1 + n) % n) }
    else if (e.key === 'Home') { e.preventDefault(); setActive(0) }
    else if (e.key === 'End') { e.preventDefault(); setActive(n - 1) }
    else if (e.key === 'Escape') { e.preventDefault(); hide() }
    else if (e.key === 'Tab') setOpen(false)
  }

  return (
    <div className={`lang-menu ${open ? 'open' : ''}`} ref={root}>
      <button ref={trigger} type="button" className="lang-trigger" aria-haspopup="menu" aria-expanded={open}
        aria-controls={open ? id : undefined} aria-label={t('lang.trigger', { code: current.short, langue: current.label })} title={t('lang.menu')}
        onClick={() => (open ? hide(false) : show())} onKeyDown={onTriggerKey}>
        <Flag code={current.flag} />
        <span className="lang-code">{current.short}</span>
        <ChevronDown size={15} className="chev" aria-hidden="true" />
      </button>
      {open && (
        <div id={id} role="menu" aria-label={t('lang.menu')} className={`lang-pop ${placement === 'top' ? 'up' : ''}`} onKeyDown={onMenuKey}>
          {LANGS.map((l, i) => {
            const on = l.code === lang
            return (
              <button key={l.code} ref={(el) => { items.current[i] = el }} type="button" role="menuitemradio" aria-checked={on}
                tabIndex={i === active ? 0 : -1} className={on ? 'on' : ''} onClick={() => choose(l.code)} onMouseEnter={() => setActive(i)}>
                <Flag code={l.flag} />
                <span className="lang-name"><bdi lang={l.code}>{l.label}</bdi></span>
                {on ? <Check size={17} className="tick" aria-hidden="true" /> : <span aria-hidden="true" />}
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}

export function ThemeToggle() {
  const { t } = useLang()
  const { theme, toggle } = useTheme()
  const label = theme === 'dark' ? t('common.themeLight') : t('common.themeDark')
  return (
    <button type="button" className="icon-btn theme-btn" onClick={toggle} aria-label={label} title={label}>
      {theme === 'dark' ? <Sun size={17} aria-hidden="true" /> : <Moon size={17} aria-hidden="true" />}
    </button>
  )
}

/** Choix de la langue (menu à drapeaux) et du thème (clair ou sombre). */
export default function Prefs({ onDark = false }) {
  return (
    <div className={`prefs ${onDark ? 'on-dark' : ''}`}>
      <LangMenu />
      <ThemeToggle />
    </div>
  )
}
