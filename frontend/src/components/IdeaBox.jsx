import { useEffect, useState } from 'react'
import { Lightbulb } from 'lucide-react'
import { api, toast, useApi } from '../api'
import { useT } from '../i18n'
import { date } from '../format'
import { ErrorBox, Modal } from './ui'

const KINDS = ['idee', 'probleme', 'autre']

/** Boîte à idées : le commerçant propose une amélioration ; l'équipe la lit et la traite (espace administrateur). */
export default function IdeaBox() {
  const t = useT()
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const show = () => setOpen(true)
    window.addEventListener('mp:ideas', show)
    return () => window.removeEventListener('mp:ideas', show)
  }, [])
  return open ? <IdeaDialog onClose={() => setOpen(false)} t={t} /> : null
}

function IdeaDialog({ onClose, t }) {
  const [kind, setKind] = useState('idee')
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const mine = useApi('/suggestions')
  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      const r = await api('/suggestions', { method: 'POST', body: { categorie: kind, message: text.trim() } })
      toast(r.message)
      setText('')
      mine.reload()
    } catch (err) { setError(err) } finally { setBusy(false) }
  }
  return (
    <Modal title={t('idea.title')} onClose={onClose}>
      <p className="small muted" style={{ marginBottom: 12 }}>{t('idea.text')}</p>
      <form onSubmit={submit} className="stack" style={{ gap: 12 }}>
        <div className="segmented" role="group" aria-label={t('idea.kind')}>
          {KINDS.map((k) => <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}>{t(`idea.k.${k}`)}</button>)}
        </div>
        <div className="field">
          <label htmlFor="idea-text">{t('idea.label')}</label>
          <textarea id="idea-text" className="input" rows={4} dir="auto" maxLength={2000} value={text} required minLength={10}
            placeholder={t(`idea.ph.${kind}`)} onChange={(e) => setText(e.target.value)} />
          <span className="hint">{t('idea.hint', { n: text.trim().length })}</span>
        </div>
        <ErrorBox error={error} />
        <div className="modal-actions" style={{ marginTop: 0 }}>
          <button type="button" className="btn" onClick={onClose}>{t('common.close')}</button>
          <button className="btn btn-primary" disabled={busy || text.trim().length < 10}><Lightbulb size={16} aria-hidden="true" /> {busy ? t('idea.sending') : t('idea.send')}</button>
        </div>
      </form>
      {mine.data?.items?.length > 0 && (
        <div className="idea-history">
          <h3>{t('idea.history')}</h3>
          <ul>
            {mine.data.items.map((m) => (
              <li key={m.id}>
                <span className={`msg-status ${m.status}`}>{t(`msg.st.${m.status}`)}</span>
                <span className="small muted">{date(m.created_at)} · {t(`idea.k.${m.categorie}`)}</span>
                <p dir="auto">{m.body}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Modal>
  )
}
