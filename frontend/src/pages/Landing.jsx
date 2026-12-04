import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowUp, BellRing, Globe, Calculator, CheckCircle2, ClipboardCheck, ExternalLink, FileText, Gauge, HeartPulse, Languages, LayoutDashboard,
  HandCoins, LockKeyhole, Mail, MapPin, Menu, Mic, Pause, Phone, Play, PlayCircle, Plus, Printer, ReceiptText, Send, ShieldCheck, Smartphone,
  SmartphoneNfc, Sparkles, Store, UserPlus, Users, Volume2, VolumeX, Wallet, X,
} from 'lucide-react'
import { api, toast } from '../api'
import { LANGS, useLang } from '../i18n'
import { canSpeak, primeSpeech, speak, stopSpeaking } from '../components/voice'
import { da, num } from '../format'
import { CreditDial } from '../components/CreditKit'
import { NoticeDialog } from '../components/Google'
import { Brand } from '../components/Brand'
import Prefs, { LangMenu } from '../components/Prefs'
import { ErrorBox } from '../components/ui'
import { MEMBERS, NETWORK_FIGURES, SATIM_CONTACT, memberName, telHref } from '../data/network'

const FEATURES = [
  { icon: LayoutDashboard, title: 'nav.dashboard', text: 'landing.f.dashboard' },
  { icon: Gauge, title: 'nav.indicators', text: 'landing.f.indicators' },
  { icon: ReceiptText, title: 'nav.transactions', text: 'landing.f.transactions' },
  { icon: Wallet, title: 'nav.collections', text: 'landing.f.collections' },
  { icon: BellRing, title: 'nav.alerts', text: 'landing.f.alerts' },
  { icon: Calculator, title: 'nav.simulator', text: 'landing.f.simulator' },
  { icon: Sparkles, title: 'assistant.title', text: 'landing.f.assistant', star: true },
  { icon: HeartPulse, title: 'hs.title', text: 'landing.f.health' },
  { icon: FileText, title: 'nav.report', text: 'landing.f.report' },
]

/** Les six étapes du scénario de démonstration du cahier des charges, puis les deux modules en plus (score crédit,
 *  plusieurs activités), et leur moment dans la vidéo (secondes). */
export const CHAPTERS = [
  { key: 'landing.ch1', at: 0 },
  { key: 'landing.ch2', at: 14 },
  { key: 'landing.ch3', at: 30 },
  { key: 'landing.ch4', at: 46 },
  { key: 'landing.ch5', at: 62 },
  { key: 'landing.ch6', at: 78 },
  { key: 'landing.ch7', at: 92 },
  { key: 'landing.ch8', at: 118 },
]

const HOW = [
  { icon: UserPlus, key: 'how.s1' },
  { icon: SmartphoneNfc, key: 'how.s2' },
  { icon: LayoutDashboard, key: 'how.s3' },
  { icon: Calculator, key: 'how.s4' },
]

const FAQ = [1, 2, 3, 4, 5, 6, 7, 8, 9]

/** Liens de l'en-tête (sections de la page) ; l'élément actif suit le défilement. La FAQ reste dans le pied de page. */
const NAV = [
  { id: 'demo', key: 'landing.navDemo' },
  { id: 'fonctionnalites', key: 'landing.navFeatures' },
  { id: 'offres', key: 'landing.navOffers' },
  { id: 'banques', key: 'landing.navBanks' },
  { id: 'contact', key: 'landing.navContact' },
]

const SATIM = '33, Route de Ouled Fayet, Chéraga, Alger'
const SATIM_QUERY = encodeURIComponent('SATIM, 33 Route de Ouled Fayet, Chéraga, Alger')

const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

/** Section de la page actuellement au milieu de l'écran (pour l'en-tête). */
function useCurrentSection() {
  const [current, setCurrent] = useState(null)
  useEffect(() => {
    if (!('IntersectionObserver' in window)) return undefined
    const sections = [...document.querySelectorAll('.landing main > section[id]')]
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) setCurrent(e.target.id) })
    }, { rootMargin: '-45% 0px -54% 0px' })
    sections.forEach((s) => io.observe(s))
    return () => io.disconnect()
  }, [])
  return current
}

/** En-tête fixe : transparent sur la vidéo, opaque dès qu'on fait défiler ; menu repliable sur tablette et téléphone. */
function Header() {
  const { t } = useLang()
  const [scrolled, setScrolled] = useState(false)
  const [menu, setMenu] = useState(false)
  const [sheetTop, setSheetTop] = useState(72)
  const header = useRef(null)
  const burger = useRef(null)
  const sheet = useRef(null)
  const current = useCurrentSection()

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])
  useEffect(() => {
    const mq = window.matchMedia('(min-width: 1340px)')
    const onChange = () => { if (mq.matches) setMenu(false) }
    mq.addEventListener?.('change', onChange)
    return () => mq.removeEventListener?.('change', onChange)
  }, [])
  useEffect(() => {
    if (!menu) return undefined
    setSheetTop((header.current?.offsetHeight || 64) + 8)
    sheet.current?.querySelector('a')?.focus()
    const onKey = (e) => {
      if (e.key === 'Escape') { setMenu(false); burger.current?.focus() }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [menu])

  const links = (onClick) => NAV.map((n) => (
    <a key={n.id} href={`#${n.id}`} onClick={onClick} aria-current={current === n.id ? 'location' : undefined}>{t(n.key)}</a>
  ))
  return (
    <>
      <header ref={header} className={`l-header ${scrolled || menu ? 'scrolled' : ''}`}>
        <Brand large size={48} />
        <nav className="l-nav" aria-label={t('nav.main')}>{links()}</nav>
        <div className="spacer" />
        <Prefs />
        <Link className="btn btn-ghost l-login" to="/connexion">{t('landing.login')}</Link>
        <Link className="btn btn-gold l-signup" to="/inscription">{t('landing.signup')}</Link>
        <button ref={burger} type="button" className="icon-btn l-burger" aria-expanded={menu} aria-controls="l-sheet"
          aria-label={menu ? t('landing.menuClose') : t('landing.menuOpen')} onClick={() => setMenu((m) => !m)}>
          {menu ? <X size={19} aria-hidden="true" /> : <Menu size={19} aria-hidden="true" />}
        </button>
      </header>
      {menu && (
        <>
          <div className="l-backdrop" aria-hidden="true" onClick={() => setMenu(false)} />
          <div id="l-sheet" ref={sheet} className="l-sheet" style={{ top: sheetTop }}>
            <nav aria-label={t('nav.main')}>{links(() => setMenu(false))}</nav>
            <div className="l-sheet-cta">
              <Link className="btn btn-large" to="/connexion">{t('landing.login')}</Link>
              <Link className="btn btn-gold btn-large" to="/inscription">{t('landing.signup')}</Link>
            </div>
          </div>
        </>
      )}
    </>
  )
}

/** Bandeau : animation d'un paiement au TPE (carte sans contact puis téléphone), jouée en boucle derrière le texte. */
function HeroVideo({ dir }) {
  const { t } = useLang()
  const video = useRef(null)
  const [playing, setPlaying] = useState(!reducedMotion())
  useEffect(() => {
    const v = video.current
    if (!v) return
    if (playing) v.play().catch(() => setPlaying(false))
    else v.pause()
  }, [playing, dir])
  const side = dir === 'rtl' ? 'rtl' : 'ltr'
  return (
    <>
      <video key={side} ref={video} className="l-hero-video" muted loop playsInline preload="auto" autoPlay={playing}
        poster={`/media/hero_${side}_poster.jpg`} aria-hidden="true" tabIndex={-1}>
        <source src={`/media/hero_${side}.mp4`} type="video/mp4" />
      </video>
      <button type="button" className="l-video-toggle" onClick={() => setPlaying((p) => !p)} aria-pressed={!playing}
        aria-label={playing ? t('landing.videoPause') : t('landing.videoPlay')} title={playing ? t('landing.videoPause') : t('landing.videoPlay')}>
        {playing ? <Pause size={15} aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
      </button>
    </>
  )
}

/** Texte d'un sous-titre, préparé pour la lecture à voix haute. */
const spoken = (text) => text.replace(/\s*·\s*/g, '. ').replace(/\s+—\s+/g, '. ')

/** Commentaire vocal du tutoriel : lit chaque sous-titre dans la langue choisie (voix de l'appareil), au moment où il
 *  apparaît. Si la phrase n'est pas finie à la fin du sous-titre, la vidéo attend la fin de la phrase. Désactivé par
 *  défaut : le visiteur l'active d'un clic (les navigateurs exigent un geste avant de parler). */
function useNarration(video, lang, on, onMissingVoice) {
  const state = useRef({ cue: null, done: true, hold: false, timer: null })
  useEffect(() => {
    const v = video.current
    if (!v || !on) return undefined
    const st = state.current
    const trackOf = () => [...v.textTracks].find((tr) => tr.language === lang)
    const tr = trackOf()
    if (tr && tr.mode === 'disabled') tr.mode = 'hidden' // les sous-titres de cette langue doivent être chargés
    const finish = () => {
      clearTimeout(st.timer)
      st.done = true
      if (st.hold) { st.hold = false; v.play().catch(() => {}) }
    }
    const say = (cue) => {
      st.cue = cue
      st.done = false
      const text = spoken(cue.text)
      const ok = speak(text, lang, { onEnd: finish })
      if (ok === 'no-voice') { onMissingVoice(); return }
      if (ok !== true) { st.done = true; return }
      clearTimeout(st.timer)
      st.timer = setTimeout(finish, 4000 + text.length * 110) // garde-fou si la fin de lecture n'est jamais signalée
    }
    const tick = () => {
      const track = trackOf()
      if (!track || v.paused) return
      const cue = track.activeCues?.[0]
      if (cue && cue !== st.cue) say(cue)
      if (st.cue && !st.done && v.currentTime >= st.cue.endTime - 0.08) { st.hold = true; v.pause() }
    }
    const onPause = () => { if (!st.hold) { stopSpeaking(); clearTimeout(st.timer); st.cue = null; st.done = true } }
    const onSeek = () => { if (!st.hold) { stopSpeaking(); clearTimeout(st.timer); st.cue = null; st.done = true } }
    v.addEventListener('pause', onPause)
    v.addEventListener('seeking', onSeek)
    const id = setInterval(tick, 100)
    return () => {
      clearInterval(id)
      v.removeEventListener('pause', onPause)
      v.removeEventListener('seeking', onSeek)
      clearTimeout(st.timer)
      stopSpeaking()
      if (st.hold) { st.hold = false; v.play().catch(() => {}) }
      st.cue = null
      st.done = true
    }
  }, [video, lang, on, onMissingVoice])
  return state
}

/** Vidéo de démonstration : démarre seule (sans son) dès qu'elle est visible, se met en pause hors de l'écran ;
 *  chapitres cliquables, avec la progression du chapitre en cours. Sous-titrée dans la langue choisie, et commentée
 *  à voix haute quand le visiteur active la voix. */
function Demo() {
  const { t, lang } = useLang()
  const video = useRef(null)
  const userPaused = useRef(false)
  const autoPausing = useRef(false)
  const [current, setCurrent] = useState(0)
  const [progress, setProgress] = useState(0)
  const [started, setStarted] = useState(false)
  const [voice, setVoice] = useState(false)
  const voiceOk = canSpeak()
  const missing = useCallback(() => {
    setVoice(false)
    toast(t('voice.noVoice', { langue: LANGS.find((l) => l.code === lang)?.label || lang }))
  }, [t, lang])
  const narration = useNarration(video, lang, voice, missing)
  const toggleVoice = () => {
    const v = video.current
    if (!v) return
    if (voice) { setVoice(false); return }
    primeSpeech()
    setVoice(true)
    // on reprend au début du chapitre en cours, pour un commentaire complet
    userPaused.current = false
    v.currentTime = CHAPTERS[current]?.at ?? 0
    v.play().catch(() => {})
  }

  useEffect(() => {
    const v = video.current
    if (!v || !('IntersectionObserver' in window)) return undefined
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting && e.intersectionRatio >= 0.35) {
        if (v.paused && !userPaused.current && !reducedMotion()) {
          v.muted = true
          v.play().catch(() => {})
        }
      } else if (e.intersectionRatio < 0.15 && !v.paused) {
        autoPausing.current = true
        v.pause()
      }
    }, { threshold: [0, 0.15, 0.35, 0.6] })
    io.observe(v)
    return () => io.disconnect()
  }, [])

  const go = (at) => {
    const v = video.current
    if (!v) return
    userPaused.current = false
    v.currentTime = at
    v.play().catch(() => {})
  }
  const onTime = () => {
    const v = video.current
    if (!v) return
    const idx = CHAPTERS.reduce((acc, c, i) => (v.currentTime >= c.at - 0.25 ? i : acc), 0)
    const end = CHAPTERS[idx + 1]?.at ?? (v.duration || CHAPTERS[idx].at + 16)
    setCurrent(idx)
    setProgress(Math.min(1, Math.max(0, (v.currentTime - CHAPTERS[idx].at) / (end - CHAPTERS[idx].at))))
  }
  const onPause = () => {
    if (narration.current.hold) return // pause du commentaire : la vidéo attend la fin de la phrase
    if (autoPausing.current) autoPausing.current = false
    else userPaused.current = true
  }
  return (
    <section className="l-section l-demo" id="demo" aria-labelledby="l-demo-title">
      <div className="l-demo-grid">
        <div>
          <h2 id="l-demo-title">{t('landing.demoTitle')}</h2>
          <p className="lead">{t('landing.demoText')}</p>
          <ol className="l-chapters">
            {CHAPTERS.map((c, i) => {
              const on = started && current === i
              return (
                <li key={c.key}>
                  <button type="button" onClick={() => go(c.at)} aria-current={on ? 'step' : undefined} className={on ? 'on' : ''}
                    style={on ? { '--p': progress } : undefined}>
                    <span className="n" aria-hidden="true">{i + 1}</span>
                    <span>{t(c.key)}</span>
                    <span className="at num" aria-hidden="true">{`${Math.floor(c.at / 60)}:${String(c.at % 60).padStart(2, '0')}`}</span>
                  </button>
                </li>
              )
            })}
          </ol>
        </div>
        <div className="l-demo-player">
          <div className="l-player-frame">
            <video ref={video} controls muted loop preload="metadata" playsInline poster="/media/demo_poster.jpg" onTimeUpdate={onTime}
              onPlay={() => { userPaused.current = false; setStarted(true) }} onPause={onPause} aria-label={t('landing.demoTitle')}>
              <source src="/media/demo.mp4" type="video/mp4" />
              {['fr', 'en', 'ar'].map((l) => (
                <track key={`${l}-${lang}`} kind="subtitles" srcLang={l} src={`/media/demo_${l}.vtt`}
                  label={{ fr: 'Français', en: 'English', ar: 'العربية' }[l]} default={l === lang} />
              ))}
            </video>
            {voiceOk && (
              <button type="button" className={`l-voice-btn ${voice ? 'on' : ''}`} onClick={toggleVoice} aria-pressed={voice}>
                {voice ? <VolumeX size={17} aria-hidden="true" /> : <Volume2 size={17} aria-hidden="true" />}
                {voice ? t('landing.voiceOff') : t('landing.voiceOn')}
              </button>
            )}
          </div>
          <p className="small muted">{voiceOk ? t('landing.demoCaptionVoice') : t('landing.demoCaption')}</p>
        </div>
      </div>
    </section>
  )
}

/** Comment ça marche : les quatre étapes, de la demande de compte à la décision. */
function HowItWorks() {
  const { t } = useLang()
  return (
    <section className="l-section alt" id="comment" aria-labelledby="l-how-title">
      <h2 id="l-how-title">{t('how.title')}</h2>
      <p className="lead">{t('how.text')}</p>
      <ol className="l-how">
        {HOW.map(({ icon: Icon, key }, i) => (
          <li key={key}>
            <div className="l-how-top" aria-hidden="true">
              <span className="n">{i + 1}</span>
              <span className="line" />
            </div>
            <h3><Icon size={19} aria-hidden="true" /> {t(`${key}.t`)}</h3>
            <p>{t(`${key}.p`)}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

/** Prix public de l'option Crédit (réglable côté serveur), avec une valeur de secours si le serveur ne répond pas. */
function useOffer() {
  const [offer, setOffer] = useState({ prix: 2900, essai_jours: 30 })
  useEffect(() => {
    let alive = true
    api('/offre').then((o) => { if (alive && o?.prix) setOffer(o) }).catch(() => {})
    return () => { alive = false }
  }, [])
  return offer
}

/** Offres : le suivi gratuit, l'option « Merchant Pay Crédit » au mois (essai offert), et l'offre banques / SATIM sur devis. */
function Offers({ offer }) {
  const { t } = useLang()
  const plans = [
    { id: 'free', name: t('off.free.name'), price: t('off.free.price'), desc: t('off.free.desc'), items: ['f1', 'f2', 'f3'].map((k) => t(`off.free.${k}`)),
      cta: <Link className="btn btn-large" to="/inscription">{t('landing.signup')}</Link> },
    { id: 'credit', featured: true, name: t('cr.product'), price: da(offer.prix), per: t('cr.t.month'), desc: t('off.credit.desc'),
      items: ['f1', 'f2', 'f3'].map((k) => t(`off.credit.${k}`)),
      cta: <Link className="btn btn-gold btn-large" to="/credit">{t('off.credit.cta', { n: offer.essai_jours })}</Link> },
    { id: 'bank', name: t('off.bank.name'), price: t('off.bank.price'), desc: t('off.bank.desc'), items: ['f1', 'f2', 'f3'].map((k) => t(`off.bank.${k}`)),
      cta: <a className="btn btn-large" href="#contact">{t('off.bank.cta')}</a> },
  ]
  return (
    <section className="l-section l-offers" id="offres" aria-labelledby="l-offers-title">
      <h2 id="l-offers-title">{t('off.title')}</h2>
      <p className="lead">{t('off.text')}</p>
      <div className="l-credit-hl">
        <CreditDial score={78} tone="light" size={210} caption={t('cr.t.example')} />
        <div>
          <h3>{t('off.hl.title')}</h3>
          <p>{t('off.hl.text')}</p>
          <ul className="l-list">
            <li><ShieldCheck size={18} aria-hidden="true" /><span>{t('off.hl.b1')}</span></li>
            <li><LockKeyhole size={18} aria-hidden="true" /><span>{t('off.hl.b2')}</span></li>
            <li><HandCoins size={18} aria-hidden="true" /><span>{t('off.hl.b3')}</span></li>
          </ul>
        </div>
      </div>
      <div className="l-plans">
        {plans.map((p) => (
          <article key={p.id} className={`l-plan ${p.featured ? 'featured' : ''}`} aria-labelledby={`plan-${p.id}`}>
            {p.featured && <span className="l-plan-new">{t('off.credit.badge')}</span>}
            <h3 id={`plan-${p.id}`}>{p.name}</h3>
            <p className="l-plan-price"><strong className="num">{p.price}</strong>{p.per && <span>{p.per}</span>}</p>
            <p className="l-plan-desc">{p.desc}</p>
            <ul>{p.items.map((x) => <li key={x}><CheckCircle2 size={17} aria-hidden="true" /><span>{x}</span></li>)}</ul>
            {p.cta}
          </article>
        ))}
      </div>
      <p className="l-offers-note">{t('off.note')}</p>
    </section>
  )
}

/** Questions fréquentes : une réponse ouverte à la fois. */
function Faq({ offer }) {
  const { t } = useLang()
  const [open, setOpen] = useState(1)
  return (
    <section className="l-section alt" id="faq" aria-labelledby="l-faq-title">
      <div className="l-faq">
        <div className="l-faq-head">
          <h2 id="l-faq-title">{t('faq.title')}</h2>
          <p className="lead">{t('faq.text')}</p>
          <p className="l-faq-more">{t('faq.more')} <a href="#contact">{t('faq.write')}</a></p>
        </div>
        <div className="l-faq-list">
          {FAQ.map((n) => {
            const on = open === n
            return (
              <div className={`l-faq-item ${on ? 'open' : ''}`} key={n}>
                <h3>
                  <button type="button" id={`faq-q${n}`} aria-expanded={on} aria-controls={`faq-a${n}`} onClick={() => setOpen(on ? 0 : n)}>
                    <span>{t(`faq.q${n}`)}</span>
                    <span className="pm" aria-hidden="true"><Plus size={18} /></span>
                  </button>
                </h3>
                <div className="l-faq-panel" id={`faq-a${n}`} role="region" aria-labelledby={`faq-q${n}`}>
                  <div><p>{t(`faq.a${n}`, { prix: da(offer.prix), n: offer.essai_jours })}</p></div>
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </section>
  )
}

/** Contact : message envoyé à l'équipe (lu dans l'espace administrateur), et le siège de SATIM sur la carte. */
function Contact() {
  const { t, lang } = useLang()
  const [form, setForm] = useState({ nom: '', email: '', message: '', site: '' })
  const [state, setState] = useState({ busy: false, done: null, error: null })
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))
  const submit = async (e) => {
    e.preventDefault()
    setState({ busy: true, done: null, error: null })
    try {
      const r = await api('/contact', { method: 'POST', body: form })
      setState({ busy: false, done: r.message, error: null })
      setForm({ nom: '', email: '', message: '', site: '' })
    } catch (err) { setState({ busy: false, done: null, error: err }) }
  }
  return (
    <section className="l-section alt l-contact" id="contact" aria-labelledby="l-contact-title">
      <div className="l-contact-grid">
        <div>
          <h2 id="l-contact-title">{t('landing.contactTitle')}</h2>
          <p className="lead">{t('landing.contactText')}</p>
          <form className="contact-form" onSubmit={submit} noValidate={false}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="c-name">{t('contact.name')}</label>
                <input id="c-name" className="input" dir="auto" autoComplete="name" required minLength={2} maxLength={80} value={form.nom} onChange={set('nom')} />
              </div>
              <div className="field">
                <label htmlFor="c-email">{t('contact.email')}</label>
                <input id="c-email" className="input" type="email" dir="ltr" autoComplete="email" required maxLength={120} value={form.email} onChange={set('email')} />
              </div>
            </div>
            <div className="field">
              <label htmlFor="c-msg">{t('contact.message')}</label>
              <textarea id="c-msg" className="input" rows={5} dir="auto" required minLength={10} maxLength={2000} value={form.message}
                onChange={set('message')} placeholder={t('contact.placeholder')} />
            </div>
            {/* Champ piège invisible pour les humains : les robots le remplissent */}
            <div className="hp" aria-hidden="true">
              <label htmlFor="c-site">Site</label>
              <input id="c-site" tabIndex={-1} autoComplete="off" value={form.site} onChange={set('site')} />
            </div>
            <ErrorBox error={state.error} />
            {state.done && <p className="success-box" role="status"><CheckCircle2 size={18} aria-hidden="true" /> {state.done}</p>}
            <button className="btn btn-primary btn-large" disabled={state.busy}>
              <Send size={17} aria-hidden="true" style={{ transform: lang === 'ar' ? 'scaleX(-1)' : undefined }} /> {state.busy ? t('contact.sending') : t('contact.send')}
            </button>
            <p className="small muted">{t('contact.privacy')}</p>
          </form>
        </div>
        <div className="l-map">
          <div className="l-map-frame">
            <iframe title={t('landing.mapTitle')} loading="lazy" referrerPolicy="no-referrer-when-downgrade" allowFullScreen
              src={`https://maps.google.com/maps?q=${SATIM_QUERY}&z=16&hl=${lang}&output=embed`} />
          </div>
          <div className="l-map-card">
            <span className="l-map-pin" aria-hidden="true"><MapPin size={20} /></span>
            <div>
              <strong>{t('landing.mapPlace')}</strong>
              <span dir="ltr">{SATIM}</span>
              <a href={`https://www.google.com/maps/search/?api=1&query=${SATIM_QUERY}`} target="_blank" rel="noopener noreferrer">
                {t('landing.openMaps')} <ExternalLink size={13} aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}

/** Membres du réseau de paiement électronique interbancaire (SATIM) : bandeau défilant et chiffres du réseau. */
function Network() {
  const { t, lang } = useLang()
  const [paused, setPaused] = useState(false)
  const tiles = MEMBERS.map((m) => {
    const full = memberName(m, lang)
    return (
      <li key={m.id} className="l-bank">
        <strong>{m.short}</strong>
        {full !== m.short && <span>{full}</span>}
      </li>
    )
  })
  return (
    <section className="l-network" id="reseau" aria-labelledby="l-net-title">
      <div className="l-network-head">
        <h2 id="l-net-title">{t('net.title')}</h2>
        <p className="lead">{t('net.text')}</p>
      </div>
      <div className={`l-marquee ${paused ? 'paused' : ''}`}>
        <ul className="l-marquee-track" aria-label={t('net.list')}>{tiles}</ul>
        <ul className="l-marquee-track" aria-hidden="true">{tiles}</ul>
      </div>
      <div className="l-network-tools">
        <button type="button" className="l-marquee-toggle" onClick={() => setPaused((p) => !p)} aria-pressed={paused}
          aria-label={paused ? t('net.play') : t('net.pause')} title={paused ? t('net.play') : t('net.pause')}>
          {paused ? <Play size={15} aria-hidden="true" /> : <Pause size={15} aria-hidden="true" />}
        </button>
      </div>
      <ul className="l-figures" aria-label={t('net.figures')}>
        {NETWORK_FIGURES.map((f) => (
          <li key={f.key}>
            <strong className="num"><bdi>{num(f.value)}</bdi></strong>
            <span>{t(f.key)}</span>
          </li>
        ))}
      </ul>
      <p className="l-network-source">
        {t('net.source').split('{site}').map((part, i) => (i === 0 ? part : (
          <span key={i}><a href={SATIM_CONTACT.web} target="_blank" rel="noopener noreferrer" dir="ltr">satim.dz</a>{part}</span>
        )))}
      </p>
    </section>
  )
}

const SOCIAL_ICON = {
  linkedin: <path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.86 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45z" />,
  youtube: <path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.6 12 3.6 12 3.6s-7.5 0-9.4.5A3 3 0 0 0 .5 6.2 31.4 31.4 0 0 0 0 12a31.4 31.4 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.5 9.4.5 9.4.5s7.5 0 9.4-.5a3 3 0 0 0 2.1-2.1 31.4 31.4 0 0 0 .5-5.8 31.4 31.4 0 0 0-.5-5.8zM9.6 15.6V8.4l6.3 3.6-6.3 3.6z" />,
  facebook: <path d="M13.5 22v-8.2h2.8l.4-3.2h-3.2V8.6c0-.9.3-1.6 1.6-1.6h1.7V4.1c-.3 0-1.3-.1-2.5-.1-2.5 0-4.2 1.5-4.2 4.3v2.4H7.3v3.2h2.8V22h3.4z" />,
}

/** Pied de page : présentation, liens de la page, accès aux espaces, coordonnées de SATIM et réseaux sociaux. */
function Footer({ onNotice }) {
  const { t } = useLang()
  const explore = [
    ['demo', 'landing.navDemo'], ['comment', 'how.title'], ['fonctionnalites', 'landing.navFeatures'], ['assistant', 'landing.navAssistant'],
    ['offres', 'landing.navOffers'], ['banques', 'landing.navBanks'], ['reseau', 'landing.navNetwork'], ['faq', 'landing.navFaq'],
    ['contact', 'landing.navContact'],
  ]
  return (
    <footer className="l-footer">
      <div className="l-footer-grid">
        <div className="l-footer-brand">
          <Brand large size={52} />
          <p>{t('foot.about')}</p>
          <p className="l-badge"><Sparkles size={15} aria-hidden="true" /> {t('foot.challenge')}</p>
          <p className="l-motto">{t('foot.motto')}</p>
        </div>

        <nav className="l-footer-col" aria-labelledby="f-explore">
          <h3 id="f-explore">{t('foot.explore')}</h3>
          <ul className="l-footer-links">
            {explore.map(([id, key]) => <li key={id}><a href={`#${id}`}>{t(key)}</a></li>)}
          </ul>
        </nav>

        <nav className="l-footer-col" aria-labelledby="f-access">
          <h3 id="f-access">{t('foot.access')}</h3>
          <ul className="l-footer-links">
            <li><Link to="/connexion">{t('foot.merchant')}</Link></li>
            <li><Link to="/inscription">{t('landing.signup')}</Link></li>
            <li><Link to="/mot-de-passe-oublie">{t('forgot.link')}</Link></li>
            <li><button type="button" className="link-btn" onClick={onNotice}>{t('notice.title')}</button></li>
          </ul>
        </nav>

        <div className="l-footer-col l-footer-contact">
          <h3>{t('landing.mapPlace')}</h3>
          <ul className="l-contact-list">
            <li>
              <span className="ic" aria-hidden="true"><MapPin size={17} /></span>
              <span><small>{t('foot.address')}</small><span className="v">{t('foot.addressValue')}</span></span>
            </li>
            <li>
              <span className="ic" aria-hidden="true"><Phone size={17} /></span>
              <span>
                <small>{t('foot.phone')}</small>
                {SATIM_CONTACT.phones.map((p) => <a key={p} className="v" href={telHref(p)} dir="ltr">{p}</a>)}
              </span>
            </li>
            <li>
              <span className="ic" aria-hidden="true"><Printer size={17} /></span>
              <span><small>{t('foot.fax')}</small><span className="v" dir="ltr">{SATIM_CONTACT.fax}</span></span>
            </li>
            <li>
              <span className="ic" aria-hidden="true"><Globe size={17} /></span>
              <span><small>{t('foot.web')}</small><a className="v" href={SATIM_CONTACT.web} target="_blank" rel="noopener noreferrer" dir="ltr">www.satim.dz</a></span>
            </li>
            <li>
              <span className="ic" aria-hidden="true"><Mail size={17} /></span>
              <span>
                <small>{t('foot.email')}</small>
                <a className="v" href={`mailto:${SATIM_CONTACT.email}`} dir="ltr">{SATIM_CONTACT.email}</a>
                <small className="sub">{t('foot.hr')}</small>
                <a className="v" href={`mailto:${SATIM_CONTACT.hr}`} dir="ltr">{SATIM_CONTACT.hr}</a>
              </span>
            </li>
          </ul>
          <p className="l-follow">{t('foot.follow')}</p>
          <ul className="l-social">
            {SATIM_CONTACT.social.map((s) => (
              <li key={s.id}>
                <a href={s.href} target="_blank" rel="noopener noreferrer" aria-label={t('foot.on', { reseau: s.label })} title={s.label}>
                  <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true" focusable="false">{SOCIAL_ICON[s.id]}</svg>
                </a>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="l-footer-bottom">
        <p><bdi dir="ltr">© 2026 Merchant Pay</bdi>. {t('foot.rightsText')}</p>
        <div className="l-footer-actions">
          <LangMenu placement="top" />
          <a className="l-top" href="#top"><ArrowUp size={16} aria-hidden="true" /> {t('foot.top')}</a>
        </div>
      </div>
    </footer>
  )
}

export default function Landing() {
  const { t, dir } = useLang()
  const [notice, setNotice] = useState(false)
  const offer = useOffer()
  return (
    <div className="landing">
      <Header />

      <main>
        <section className="l-hero" id="top" aria-labelledby="l-hero-title">
          <HeroVideo dir={dir} />
          <div className="l-hero-content">
            <span className="l-kicker"><Store size={15} aria-hidden="true" /> {t('landing.kicker')}</span>
            <h1 id="l-hero-title">{t('landing.heroTitle')}</h1>
            <div className="l-slogan" aria-label={t('app.slogan')}>
              {t('app.slogan').split(/(?<=\.)\s+/).map((w) => <span key={w}>{w}</span>)}
            </div>
            <p className="lead">{t('landing.heroText')}</p>
            <div className="l-cta">
              <Link className="btn btn-gold btn-large" to="/inscription">{t('landing.ctaPrimary')}</Link>
              <a className="btn btn-glass btn-large" href="#demo"><PlayCircle size={18} aria-hidden="true" /> {t('landing.watchDemo')}</a>
            </div>
            <p className="l-trustline">
              <span><Languages size={16} aria-hidden="true" /> {t('landing.trustLangs')}</span>
              <span><ShieldCheck size={16} aria-hidden="true" /> {t('landing.trustLaw')}</span>
              <span><Smartphone size={16} aria-hidden="true" /> {t('landing.trustMobile')}</span>
            </p>
          </div>
        </section>

        <section className="l-strip" aria-label={t('landing.stripLabel')}>
          {['st1', 'st2', 'st3', 'st4'].map((k) => (
            <div key={k}>
              <strong><bdi>{t(`landing.${k}.v`)}</bdi></strong>
              <span>{t(`landing.${k}.l`)}</span>
            </div>
          ))}
        </section>

        <Demo />

        <HowItWorks />

        <section className="l-section" id="fonctionnalites" aria-labelledby="l-features-title">
          <h2 id="l-features-title">{t('landing.featuresTitle')}</h2>
          <p className="lead">{t('landing.featuresText')}</p>
          <div className="l-features">
            {FEATURES.map(({ icon: Icon, title, text, star }) => (
              <div className={`l-feature ${star ? 'star' : ''}`} key={title}>
                <span className="ic"><Icon size={21} aria-hidden="true" /></span>
                <h3>{t(title)}</h3>
                <p>{t(text)}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="l-section alt" id="assistant" aria-labelledby="l-assistant-title">
          <div className="l-split">
            <div>
              <h2 id="l-assistant-title">{t('landing.aTitle')}</h2>
              <p className="lead">{t('landing.aText')}</p>
              <ul className="l-list">
                <li><CheckCircle2 size={18} aria-hidden="true" /><span>{t('landing.a1')}</span></li>
                <li><Mic size={18} aria-hidden="true" /><span>{t('landing.aVoice')}</span></li>
                <li><CheckCircle2 size={18} aria-hidden="true" /><span>{t('landing.a3')}</span></li>
              </ul>
            </div>
            <div className="chat-demo" aria-hidden="true">
              <div className="bubble me">{t('landing.q1')}</div>
              <div className="bubble bot">{t('landing.r1')}</div>
              <div className="bubble me" dir="rtl" lang="ar"><Mic size={12} className="spoken-mark" /> لماذا انخفضت مبيعاتي؟</div>
              <div className="bubble bot" dir="rtl" lang="ar">خلال الأيام السبعة الأخيرة، انخفض التحصيل بنسبة 27 %. يعود التغير أساسًا إلى عدد المبيعات، وارتفعت حالات الرفض إلى 23 %.</div>
              <div className="bubble me" dir="ltr" lang="fr">chhal dkhalt had simana ?</div>
              <div className="bubble bot">{t('landing.r3')}</div>
            </div>
          </div>
        </section>

        <Offers offer={offer} />

        <section className="l-section alt" id="banques" aria-labelledby="l-banks-title">
          <div className="l-split">
            <div className="admin-demo" aria-hidden="true">
              <div className="panel-head"><div><h2>{t('adm.risk')}</h2><p>{t('landing.bDemoSub')}</p></div></div>
              {[['Restaurant Le Djurdjura', 58, 'surveiller', ['baisse', 'rejets']], ['Atelier Lalla Fatma', 34, 'fragile', ['inactif']], ['Pharmacie Ibn Sina', 66, 'bon', ['rejets']]].map(([n, s, b, sig]) => (
                <div key={n} style={{ display: 'grid', gridTemplateColumns: '1fr auto auto', gap: 10, alignItems: 'center', padding: '10px 0', borderTop: '1px solid var(--line)' }}>
                  <strong style={{ fontSize: 14 }}>{n}</strong>
                  <span style={{ display: 'inline-flex', gap: 4 }}>{sig.map((x) => <span key={x} className={`tag-signal ${x}`}>{t(`adm.signal.${x}`)}</span>)}</span>
                  <strong className={`num band-${b}`}>{s}</strong>
                </div>
              ))}
            </div>
            <div>
              <h2 id="l-banks-title">{t('landing.bTitle')}</h2>
              <p className="lead">{t('landing.bText')}</p>
              <ul className="l-list">
                <li><ClipboardCheck size={18} aria-hidden="true" /><span>{t('landing.b1')}</span></li>
                <li><Users size={18} aria-hidden="true" /><span>{t('landing.b2')}</span></li>
                <li><MapPin size={18} aria-hidden="true" /><span>{t('landing.bMap')}</span></li>
                <li><LockKeyhole size={18} aria-hidden="true" /><span>{t('landing.b4')}</span></li>
              </ul>
            </div>
          </div>
        </section>

        <section className="l-section" id="donnees" aria-labelledby="l-trust-title">
          <div className="l-split">
            <div>
              <h2 id="l-trust-title">{t('landing.trustTitle')}</h2>
              <p className="lead">{t('landing.trustText')}</p>
              <button type="button" className="btn" style={{ marginTop: 18 }} onClick={() => setNotice(true)}>{t('register.readNotice')}</button>
            </div>
            <ul className="l-list">
              <li><ShieldCheck size={18} aria-hidden="true" /><span>{t('landing.trust1')}</span></li>
              <li><LockKeyhole size={18} aria-hidden="true" /><span>{t('landing.trust2')}</span></li>
              <li><ReceiptText size={18} aria-hidden="true" /><span>{t('landing.trust3')}</span></li>
            </ul>
          </div>
        </section>

        <Faq offer={offer} />

        <section className="l-final" id="rejoindre" aria-labelledby="l-final-title">
          <div>
            <h2 id="l-final-title">{t('landing.finalTitle')}</h2>
            <p>{t('landing.finalText')}</p>
          </div>
          <Link className="btn btn-gold btn-large" to="/inscription">{t('landing.ctaPrimary')}</Link>
        </section>

        <Contact />

        <Network />
      </main>

      <Footer onNotice={() => setNotice(true)} />
      {notice && <NoticeDialog onClose={() => setNotice(false)} />}
    </div>
  )
}
