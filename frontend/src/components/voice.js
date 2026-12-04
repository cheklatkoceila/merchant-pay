/* Voix de l'assistant : dictée (reconnaissance vocale du navigateur) et lecture à voix haute (synthèse vocale),
   en français, en arabe et en anglais. Chrome, Edge et Safari ; la dictée a besoin d'Internet et de l'accès au micro. */

const SR = typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null
const REC_LANGS = { fr: ['fr-FR'], ar: ['ar-DZ', 'ar-SA'], en: ['en-US', 'en-GB'] }
const TTS_LANG = { fr: 'fr-FR', ar: 'ar-SA', en: 'en-US' }

export const canListen = () => Boolean(SR) && window.isSecureContext !== false
export const canSpeak = () => typeof window !== 'undefined' && 'speechSynthesis' in window && typeof window.SpeechSynthesisUtterance !== 'undefined'

/** Une dictée : texte provisoire pendant que l'on parle, texte final à la fin (arrêt automatique après un silence). */
export function createRecognizer(lang, { onStart, onInterim, onFinal, onError, onEnd } = {}) {
  if (!SR) return null
  const tries = REC_LANGS[lang] || [lang]
  let attempt = 0
  let rec = null
  let finalText = ''
  let aborted = false
  let failed = false
  let retry = false

  const build = () => {
    rec = new SR()
    rec.lang = tries[attempt]
    rec.interimResults = true
    rec.continuous = false
    rec.maxAlternatives = 1
    rec.onstart = () => onStart?.()
    rec.onresult = (e) => {
      let interim = ''
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const r = e.results[i]
        if (r.isFinal) finalText += r[0].transcript
        else interim += r[0].transcript
      }
      onInterim?.(`${finalText} ${interim}`.trim())
    }
    rec.onerror = (e) => {
      if (e.error === 'language-not-supported' && attempt < tries.length - 1) { attempt += 1; retry = true; return }
      if (e.error === 'aborted') return
      failed = true
      onError?.(e.error || 'other')
    }
    rec.onend = () => {
      if (retry) {
        retry = false
        build()
        try { rec.start() } catch { onEnd?.() }
        return
      }
      if (!aborted && !failed) onFinal?.(finalText.trim())
      onEnd?.()
    }
  }
  build()
  return {
    start() { try { rec.start() } catch { onError?.('other'); onEnd?.() } },
    stop() { try { rec.stop() } catch { /* déjà arrêtée */ } },
    abort() { aborted = true; try { rec.abort() } catch { /* déjà arrêtée */ } },
  }
}

let voices = []
function loadVoices() { voices = canSpeak() ? window.speechSynthesis.getVoices() : [] }
if (canSpeak()) {
  loadVoices()
  window.speechSynthesis.addEventListener?.('voiceschanged', loadVoices)
}

function pickVoice(lang) {
  if (!voices.length) loadVoices()
  const list = voices.filter((v) => (v.lang || '').toLowerCase().replace('_', '-').startsWith(lang))
  if (!list.length) return null
  const want = TTS_LANG[lang].toLowerCase()
  const score = (v) => (v.lang.toLowerCase().replace('_', '-') === want ? 4 : 0) + (/google|natural|premium|enhanced|siri/i.test(v.name) ? 2 : 0) + (v.localService ? 1 : 0)
  return [...list].sort((a, b) => score(b) - score(a))[0]
}

// Lecture plus naturelle des montants
const SAY = { fr: [[/\bDA\b/g, 'dinars']], en: [[/\bDZD\b/g, 'dinars']], ar: [[/دج/g, 'دينار']] }

/** Lit le texte. Renvoie true (lecture lancée), « no-voice » (aucune voix de cette langue sur l'appareil) ou false. */
export function speak(text, lang, { onEnd } = {}) {
  if (!canSpeak()) return false
  const synth = window.speechSynthesis
  synth.cancel()
  const voice = pickVoice(lang)
  if (!voice && voices.length) return 'no-voice'
  let clean = String(text).replace(/[  ]/g, ' ')
  for (const [re, rep] of SAY[lang] || []) clean = clean.replace(re, rep)
  // Phrases lues une à une : Chrome coupe parfois les textes longs
  const chunks = clean.match(/[^.!?؟\n]+[.!?؟]*/g)?.map((c) => c.trim()).filter(Boolean) || [clean]
  chunks.forEach((chunk, i) => {
    const u = new window.SpeechSynthesisUtterance(chunk)
    u.lang = voice?.lang || TTS_LANG[lang] || lang
    if (voice) u.voice = voice
    u.rate = lang === 'ar' ? 0.95 : 1
    if (i === chunks.length - 1) { u.onend = () => onEnd?.(); u.onerror = () => onEnd?.() }
    synth.speak(u)
  })
  return true
}

export function stopSpeaking() { if (canSpeak()) window.speechSynthesis.cancel() }

/** À appeler pendant un clic : certains navigateurs (Safari) n'autorisent la voix qu'après un geste de l'utilisateur. */
export function primeSpeech() {
  if (!canSpeak()) return
  try {
    const u = new window.SpeechSynthesisUtterance(' ')
    u.volume = 0
    window.speechSynthesis.speak(u)
  } catch { /* synthèse vocale indisponible */ }
}
