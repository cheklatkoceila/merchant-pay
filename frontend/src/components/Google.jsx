import { useEffect, useRef, useState } from 'react'
import { useApi } from '../api'
import { useLang } from '../i18n'
import { useTheme } from '../theme'
import { Modal } from './ui'

/* Connexion avec Google (Google Identity Services).
   Le bouton officiel de Google est affiché quand le serveur a un identifiant client (MP_GOOGLE_CLIENT_ID) ;
   sinon, un bouton inactif explique comment l'activer. Le jeton reçu est vérifié côté serveur. */

const GSI_SRC = 'https://accounts.google.com/gsi/client'
let gsiPromise = null

function loadGsi() {
  if (window.google?.accounts?.id) return Promise.resolve(window.google)
  if (!gsiPromise) {
    gsiPromise = new Promise((resolve, reject) => {
      const s = document.createElement('script')
      s.src = GSI_SRC
      s.async = true
      s.defer = true
      s.onload = () => (window.google?.accounts?.id ? resolve(window.google) : reject(new Error('gsi')))
      s.onerror = () => { gsiPromise = null; reject(new Error('gsi')) }
      document.head.appendChild(s)
    })
  }
  return gsiPromise
}

export function GoogleLogo({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  )
}

/** onCredential(credential) est appelé avec le jeton d'identité Google. */
export function GoogleButton({ onCredential, disabled = false, onBlocked }) {
  const { t, lang } = useLang()
  const { theme } = useTheme()
  const meta = useApi('/meta')
  const clientId = meta.data?.google_client_id
  const slot = useRef(null)
  const cb = useRef(onCredential)
  cb.current = onCredential
  const [state, setState] = useState('idle') // idle | ready | failed
  const [hint, setHint] = useState(null)

  useEffect(() => {
    if (!clientId || disabled) return undefined
    let alive = true
    loadGsi().then((google) => {
      if (!alive || !slot.current) return
      google.accounts.id.initialize({
        client_id: clientId,
        callback: (r) => r?.credential && cb.current(r.credential),
        ux_mode: 'popup',
        auto_select: false,
        cancel_on_tap_outside: true,
      })
      slot.current.innerHTML = ''
      const width = Math.max(200, Math.min(400, Math.round(slot.current.getBoundingClientRect().width || 320)))
      google.accounts.id.renderButton(slot.current, {
        type: 'standard', theme: theme === 'dark' ? 'filled_black' : 'outline', size: 'large',
        text: 'continue_with', shape: 'rectangular', logo_alignment: 'left', width, locale: lang,
      })
      setState('ready')
    }).catch(() => alive && setState('failed'))
    return () => { alive = false }
  }, [clientId, theme, lang, disabled])

  // Pas d'identifiant client, script bloqué ou consentement manquant : bouton maison qui explique.
  if (!clientId || state === 'failed' || disabled) {
    const message = disabled ? null : (state === 'failed' ? t('google.unavailable') : t('google.notConfigured'))
    return (
      <div className="stack" style={{ gap: 6 }}>
        <button type="button" className="btn btn-google" aria-describedby={hint ? 'google-hint' : undefined}
          onClick={() => (disabled ? onBlocked?.() : setHint(message))}>
          <GoogleLogo /> {t('google.continue')}
        </button>
        {hint && <p className="small muted" role="status" id="google-hint">{hint}</p>}
      </div>
    )
  }
  return <div className="gsi-slot" ref={slot} />
}

/** Première connexion Google : accepter la notice avant de créer l'espace. */
export function ConsentDialog({ email, onAccept, onClose, busy }) {
  const { t } = useLang()
  const [checked, setChecked] = useState(false)
  const [notice, setNotice] = useState(false)
  return (
    <Modal title={t('google.consentTitle')} onClose={onClose}
      actions={<>
        <button type="button" className="btn" onClick={onClose}>{t('common.cancel')}</button>
        <button type="button" className="btn btn-primary" disabled={!checked || busy} onClick={onAccept}>{t('google.createSpace')}</button>
      </>}>
      <p>{t('google.consentText', { email })}</p>
      <label className="check">
        <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
        <span>{t('register.consent')}</span>
      </label>
      <button type="button" className="btn btn-ghost btn-small" style={{ paddingInline: 0, marginTop: 6 }} onClick={() => setNotice((v) => !v)}
        aria-expanded={notice}>{t('register.readNotice')}</button>
      {notice && <NoticeText />}
    </Modal>
  )
}

export function NoticeText() {
  const { t } = useLang()
  return (
    <div className="stack small" style={{ gap: 8, marginTop: 8, color: 'var(--ink-2)' }}>
      <p>{t('notice.p1')}</p>
      <p>{t('notice.p2')}</p>
      <p>{t('notice.p3')}</p>
      <p>{t('notice.p4')}</p>
      <p className="muted">{t('notice.law')}</p>
    </div>
  )
}

export function NoticeDialog({ onClose }) {
  const { t } = useLang()
  return (
    <Modal title={t('notice.title')} onClose={onClose}
      actions={<button type="button" className="btn btn-primary" onClick={onClose}>{t('common.close')}</button>}>
      <NoticeText />
    </Modal>
  )
}
