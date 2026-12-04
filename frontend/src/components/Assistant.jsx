import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Mic, Square, SendHorizonal, Sparkles, Volume2, VolumeX, X } from 'lucide-react'
import { api, toast } from '../api'
import { LANGS, useLang } from '../i18n'
import Flag from './Flag'
import { canListen, canSpeak, createRecognizer, speak, stopSpeaking } from './voice'

/** Assistant du commerçant : questions écrites ou dictées, réponses calculées sur ses chiffres. La langue choisie
 *  (drapeaux sous la conversation, celle de l'interface par défaut) fixe la langue de la dictée, de la réponse et de la voix.
 *  Les réponses sont lues à voix haute (désactivable avec le haut-parleur de l'en-tête). */
export default function Assistant() {
  const { t, lang } = useLang()
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [voiceLang, setVoiceLang] = useState(lang)
  const [listening, setListening] = useState(false)
  const [speakingId, setSpeakingId] = useState(null)
  const [autoRead, setAutoRead] = useState(() => {
    try { return localStorage.getItem('mp_voice_auto') !== '0' } catch { return true }
  })
  const warned = useRef({})
  const body = useRef(null)
  const input = useRef(null)
  const recognizer = useRef(null)
  const examples = t('assistant.examples').split('|')

  useEffect(() => { setVoiceLang(lang) }, [lang])
  useEffect(() => {
    const show = () => setOpen(true)
    window.addEventListener('mp:assistant', show)
    return () => window.removeEventListener('mp:assistant', show)
  }, [])
  useEffect(() => { if (open) setTimeout(() => input.current?.focus(), 50) }, [open])
  useEffect(() => { body.current?.scrollTo({ top: body.current.scrollHeight, behavior: 'smooth' }) }, [messages, busy])
  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [])
  // Fermer le panneau coupe le micro et la lecture
  useEffect(() => {
    if (!open) { recognizer.current?.abort(); stopSpeaking(); setSpeakingId(null) }
  }, [open])
  useEffect(() => () => { recognizer.current?.abort(); stopSpeaking() }, [])

  const noVoice = useCallback((msgLang, always = false) => {
    if (!always && warned.current[msgLang]) return
    warned.current[msgLang] = true
    toast(t('voice.noVoice', { langue: LANGS.find((l) => l.code === msgLang)?.label || msgLang }))
  }, [t])

  const read = useCallback((id, text, msgLang) => {
    if (speakingId === id) { stopSpeaking(); setSpeakingId(null); return }
    const ok = speak(text, msgLang, { onEnd: () => setSpeakingId((cur) => (cur === id ? null : cur)) })
    if (ok === 'no-voice') noVoice(msgLang, true)
    setSpeakingId(ok === true ? id : null)
  }, [speakingId, noVoice])

  const ask = async (q, { spoken = false } = {}) => {
    const text = q.trim()
    if (!text || busy) return
    setMessages((m) => [...m, { id: Date.now(), from: 'me', text, spoken }])
    setQuestion('')
    setBusy(true)
    try {
      const r = await api('/assistant', { method: 'POST', body: { question: text, langue: voiceLang } })
      const id = Date.now() + 1
      const msgLang = r.langue || voiceLang
      setMessages((m) => [...m, {
        id, from: 'bot', text: r.reponse, links: r.liens, lang: msgLang, dir: msgLang === 'ar' ? 'rtl' : 'ltr',
        suggestions: r.intention === 'inconnu' || r.intention === 'salutation' ? r.suggestions : null,
      }])
      if ((spoken || autoRead) && canSpeak()) {
        const ok = speak(r.reponse, msgLang, { onEnd: () => setSpeakingId((cur) => (cur === id ? null : cur)) })
        if (ok === true) setSpeakingId(id)
        else if (ok === 'no-voice') noVoice(msgLang)
      }
    } catch (e) {
      setMessages((m) => [...m, { id: Date.now() + 2, from: 'bot', text: e.message }])
    } finally { setBusy(false) }
  }

  const toggleMic = () => {
    if (listening) { recognizer.current?.stop(); return }
    stopSpeaking(); setSpeakingId(null)
    const rec = createRecognizer(voiceLang, {
      onStart: () => setListening(true),
      onInterim: (txt) => setQuestion(txt),
      onFinal: (txt) => { setQuestion(txt); if (txt.trim()) ask(txt, { spoken: true }) },
      onError: (code) => toast(t(`voice.err.${code}`) === `voice.err.${code}` ? t('voice.err.other') : t(`voice.err.${code}`)),
      onEnd: () => setListening(false),
    })
    if (!rec) { toast(t('voice.unsupported')); return }
    recognizer.current = rec
    rec.start()
  }

  const setAuto = (v) => {
    setAutoRead(v)
    try { localStorage.setItem('mp_voice_auto', v ? '1' : '0') } catch { /* stockage indisponible */ }
    if (!v) { stopSpeaking(); setSpeakingId(null) }
  }

  const micOk = canListen()
  const voiceOk = micOk || canSpeak()
  return (
    <>
      {!open && (
        <button type="button" className="assistant-fab" onClick={() => setOpen(true)} aria-label={t('assistant.fab')} title={t('assistant.open')}>
          <span className="spark"><Sparkles size={17} aria-hidden="true" /></span>
          <span className="fab-label">{t('assistant.fab')}</span>
        </button>
      )}
      {open && (
        <section className="assistant-panel" role="dialog" aria-label={t('assistant.title')}>
          <header className="assistant-head">
            <span className="spark" style={{ width: 34, height: 34, borderRadius: 12, display: 'grid', placeItems: 'center', background: 'var(--gold)', color: '#2e2000' }}>
              <Sparkles size={18} aria-hidden="true" />
            </span>
            <div>
              <strong>{t('assistant.title')}</strong>
              <span>{t('assistant.subtitle')}</span>
            </div>
            {canSpeak() && (
              <button type="button" className={`icon-btn ${autoRead ? 'is-on' : ''}`} onClick={() => setAuto(!autoRead)} aria-pressed={autoRead}
                aria-label={t(autoRead ? 'voice.autoOff' : 'voice.autoOn')} title={t(autoRead ? 'voice.autoOff' : 'voice.autoOn')}>
                {autoRead ? <Volume2 size={17} aria-hidden="true" /> : <VolumeX size={17} aria-hidden="true" />}
              </button>
            )}
            <button type="button" className="icon-btn" onClick={() => setOpen(false)} aria-label={t('common.close')}><X size={18} aria-hidden="true" /></button>
          </header>
          <div className="assistant-body" ref={body} aria-live="polite">
            <div className="bubble bot">{t('assistant.hello')}</div>
            {messages.length === 0 && (
              <>
                <div className="suggestions">
                  {examples.map((q) => <button key={q} type="button" onClick={() => ask(q)}>{q}</button>)}
                </div>
                {micOk && <p className="voice-tip"><Mic size={14} aria-hidden="true" /> {t('voice.tip')}</p>}
              </>
            )}
            {messages.map((m) => (
              <div key={m.id} className={`bubble ${m.from}`} dir={m.dir || undefined} lang={m.lang || undefined}>
                {m.spoken && <Mic size={12} aria-label={t('voice.dictated')} className="spoken-mark" />}
                {m.text}
                {m.from === 'bot' && m.lang && canSpeak() && (
                  <button type="button" className={`speak-btn ${speakingId === m.id ? 'on' : ''}`} onClick={() => read(m.id, m.text, m.lang)}
                    aria-label={speakingId === m.id ? t('voice.stop') : t('voice.listen')}>
                    {speakingId === m.id ? <Square size={12} aria-hidden="true" /> : <Volume2 size={13} aria-hidden="true" />}
                    {speakingId === m.id ? t('voice.stop') : t('voice.listen')}
                  </button>
                )}
                {m.links?.length > 0 && (
                  <div className="links">
                    {m.links.map((l) => <Link key={l.page} to={l.page} onClick={() => setOpen(false)}>{l.libelle}</Link>)}
                  </div>
                )}
                {m.suggestions && (
                  <div className="suggestions" style={{ marginTop: 8 }}>
                    {m.suggestions.map((q) => <button key={q} type="button" onClick={() => ask(q)}>{q}</button>)}
                  </div>
                )}
              </div>
            ))}
            {busy && <div className="bubble bot"><span className="typing" aria-label={t('assistant.thinking')}><i /><i /><i /></span></div>}
          </div>
          {voiceOk && (
            <div className="voice-bar" role="group" aria-label={t('voice.answerLang')}>
              <span className="small muted">{listening ? t('voice.listening') : t('voice.answerLang')}</span>
              <div className="voice-langs">
                {LANGS.map((l) => (
                  <button key={l.code} type="button" aria-pressed={voiceLang === l.code} disabled={listening}
                    onClick={() => { setVoiceLang(l.code); stopSpeaking(); setSpeakingId(null) }} lang={l.code} title={l.label}>
                    <Flag code={l.flag} />{l.code === 'ar' ? 'عربي' : l.short}
                  </button>
                ))}
              </div>
            </div>
          )}
          <form className="assistant-form" onSubmit={(e) => { e.preventDefault(); ask(question) }}>
            <label htmlFor="assistant-q" className="sr-only">{t('assistant.placeholder')}</label>
            <input id="assistant-q" ref={input} className="input" dir="auto" placeholder={listening ? t('voice.speakNow') : t('assistant.placeholder')}
              value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={300} autoComplete="off" lang={listening ? voiceLang : lang} />
            <button type="button" className={`btn mic-btn ${listening ? 'listening' : ''}`} onClick={toggleMic} disabled={busy || !micOk}
              aria-pressed={listening} aria-label={listening ? t('voice.stopMic') : t('voice.mic')}
              title={micOk ? (listening ? t('voice.stopMic') : t('voice.mic')) : t('voice.unsupported')}>
              {listening ? <Square size={16} aria-hidden="true" /> : <Mic size={18} aria-hidden="true" />}
            </button>
            <button className="btn btn-primary" disabled={busy || !question.trim()} aria-label={t('assistant.send')}>
              <SendHorizonal size={18} aria-hidden="true" style={{ transform: lang === 'ar' ? 'scaleX(-1)' : undefined }} />
            </button>
          </form>
        </section>
      )}
    </>
  )
}
