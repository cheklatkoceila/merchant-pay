import { useEffect, useState } from 'react'
import { Check, Copy, FileText, Square, Volume2 } from 'lucide-react'
import { api, toast } from '../api'
import { LANGS, useLang } from '../i18n'
import { canSpeak, primeSpeech, speak, stopSpeaking } from './voice'
import { ErrorBox, Loading, Modal } from './ui'

/* Résumé en un clic, dans la langue choisie (arabe, français, anglais) : à lire, à écouter ou à copier.
   Le résumé vient du serveur (url) ou est rédigé sur place à partir des données de la page (build). */

const plain = (s) => [s.titre, s.sous_titre, ...(s.paragraphes || []), s.points?.length ? s.points_titre : null, ...(s.points || []).map((p) => `• ${p}`)]
  .filter(Boolean).join('\n')

function SummaryDialog({ url, params, build, onClose }) {
  const { t, lang } = useLang()
  const [state, setState] = useState({ data: build ? build() : null, error: null })
  const [reading, setReading] = useState(false)
  const [copied, setCopied] = useState(false)
  const key = JSON.stringify(params || {})
  useEffect(() => {
    if (build) { setState({ data: build(), error: null }); return undefined }
    let alive = true
    setState({ data: null, error: null })
    api(url, { params }).then((data) => alive && setState({ data, error: null })).catch((error) => alive && setState({ data: null, error }))
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url, key, lang])
  useEffect(() => () => stopSpeaking(), [])
  const s = state.data
  const listen = () => {
    if (reading) { stopSpeaking(); setReading(false); return }
    primeSpeech()
    const r = speak([s.titre, ...(s.paragraphes || []), ...(s.points || [])].join('. ').replace(/\.\./g, '.'), lang, { onEnd: () => setReading(false) })
    if (r === true) setReading(true)
    else toast(t('sum.noVoice'))
  }
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(plain(s))
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch { toast(t('sum.copyFail')) }
  }
  const native = LANGS.find((l) => l.code === lang)?.label || ''
  const langLabel = lang === 'fr' ? native.toLowerCase() : native
  return (
    <Modal title={s?.titre || t('sum.title')} onClose={onClose} labelledBy="summary-title"
      actions={s && (
        <>
          {canSpeak() && (
            <button type="button" className="btn" onClick={listen} aria-pressed={reading}>
              {reading ? <Square size={15} aria-hidden="true" /> : <Volume2 size={16} aria-hidden="true" />} {reading ? t('sum.stop') : t('sum.listen')}
            </button>
          )}
          <button type="button" className="btn" onClick={copy}>
            {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />} {copied ? t('sum.copied') : t('sum.copy')}
          </button>
          <button type="button" className="btn btn-primary" onClick={onClose}>{t('common.close')}</button>
        </>
      )}>
      <ErrorBox error={state.error} />
      {!s && !state.error && <Loading text={t('sum.loading')} />}
      {s && (
        <div className="summary" aria-live="polite">
          <p className="summary-meta">
            {s.sous_titre && <span>{s.sous_titre}</span>}
            <span className="summary-lang">{t('sum.writtenIn', { langue: langLabel })}</span>
          </p>
          {s.paragraphes.map((p, i) => <p key={i}>{p}</p>)}
          {s.points?.length > 0 && (
            <>
              <h3>{s.points_titre}</h3>
              <ul>{s.points.map((p, i) => <li key={i}>{p}</li>)}</ul>
            </>
          )}
        </div>
      )}
    </Modal>
  )
}

/** Bouton « Résumé » : ouvre le résumé de la page dans la langue de l'interface. */
export default function SummaryButton({ url, params, build, className = 'btn btn-small' }) {
  const { t } = useLang()
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" className={className} onClick={() => setOpen(true)}>
        <FileText size={15} aria-hidden="true" /> {t('sum.btn')}
      </button>
      {open && <SummaryDialog url={url} params={params} build={build} onClose={() => { stopSpeaking(); setOpen(false) }} />}
    </>
  )
}
