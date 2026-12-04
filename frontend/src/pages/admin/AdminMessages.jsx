import { useState } from 'react'
import { Lightbulb, Mail, Reply } from 'lucide-react'
import { api, toast, useApi } from '../../api'
import { useT } from '../../i18n'
import { ErrorBox, Loading, PageHead, Panel } from '../../components/ui'
import { dateTime } from '../../format'

const TYPES = [{ id: 'all', key: 'msg.all' }, { id: 'contact', key: 'msg.contact' }, { id: 'suggestion', key: 'msg.suggestion' }]
const STATUSES = ['all', 'nouveau', 'lu', 'traite']

/** Messages reçus : formulaire de contact de la page d'accueil et boîte à idées des commerçants. */
export default function AdminMessages() {
  const t = useT()
  const [type, setType] = useState('all')
  const [statut, setStatut] = useState('all')
  const { data, error, loading, reload } = useApi('/admin/messages', { type, statut })

  const setStatus = async (m, s) => {
    try {
      await api(`/admin/messages/${m.id}/statut`, { method: 'POST', body: { statut: s } })
      toast(t('msg.updated', { st: t(`msg.st.${s}`) }))
      reload()
      window.dispatchEvent(new Event('mp:messages'))
    } catch (e) { toast(e.message) }
  }

  return (
    <>
      <PageHead title={t('msg.title')} text={t('msg.text')} />
      <div className="filters">
        <div className="segmented" role="group" aria-label={t('msg.type')}>
          {TYPES.map((x) => (
            <button key={x.id} type="button" aria-pressed={type === x.id} onClick={() => setType(x.id)}>
              {t(x.key)}{data ? ` (${data.comptes[x.id] ?? 0})` : ''}
            </button>
          ))}
        </div>
        <div className="segmented" role="group" aria-label={t('msg.statusLabel')}>
          {STATUSES.map((s) => (
            <button key={s} type="button" aria-pressed={statut === s} onClick={() => setStatut(s)}>
              {s === 'all' ? t('msg.anyStatus') : t(`msg.st.${s}`)}{data && s !== 'all' ? ` (${data.comptes[s] ?? 0})` : ''}
            </button>
          ))}
        </div>
      </div>
      <ErrorBox error={error} />
      <Panel className={loading && data ? 'is-refreshing' : ''}>
        {!data ? <Loading /> : data.items.length === 0 ? <p className="muted">{t('msg.none')}</p> : (
          <div className="msg-list">
            {data.items.map((m) => (
              <article key={m.id} className={`msg ${m.status}`}>
                <span className="msg-icon" aria-hidden="true">{m.kind === 'suggestion' ? <Lightbulb size={17} /> : <Mail size={17} />}</span>
                <div className="msg-main">
                  <div className="msg-head">
                    <strong>{m.name}</strong>
                    {m.business_name && <span className="muted">· {m.business_name}</span>}
                    <span className={`msg-status ${m.status}`}>{t(`msg.st.${m.status}`)}</span>
                  </div>
                  <span className="small muted">
                    {m.kind === 'suggestion' ? `${t('msg.suggestion')} · ${t(`idea.k.${m.categorie}`)}` : t('msg.contact')} · {dateTime(m.created_at)} · <bdi className="ltr">{m.email}</bdi>
                  </span>
                  <p dir="auto">{m.body}</p>
                  {m.handled_by_name && m.status !== 'nouveau' && (
                    <span className="small muted">{t('msg.handledBy', { nom: m.handled_by_name, date: dateTime(m.handled_at) })}</span>
                  )}
                  <div className="msg-actions">
                    <a className="btn btn-small" href={`mailto:${encodeURIComponent(m.email)}?subject=${encodeURIComponent(t('msg.replySubject'))}`}>
                      <Reply size={14} aria-hidden="true" /> {t('msg.reply')}
                    </a>
                    {m.status !== 'lu' && m.status !== 'traite' && <button type="button" className="btn btn-small" onClick={() => setStatus(m, 'lu')}>{t('msg.markRead')}</button>}
                    {m.status !== 'traite' && <button type="button" className="btn btn-small btn-primary" onClick={() => setStatus(m, 'traite')}>{t('msg.markDone')}</button>}
                    {m.status !== 'nouveau' && <button type="button" className="btn btn-small btn-ghost" onClick={() => setStatus(m, 'nouveau')}>{t('msg.markNew')}</button>}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </Panel>
    </>
  )
}
