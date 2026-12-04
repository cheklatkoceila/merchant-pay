import { useState } from 'react'
import { FileText, MailWarning } from 'lucide-react'
import { useApi } from '../../api'
import { useT } from '../../i18n'
import { Empty, ErrorBox, Loading, PageHead, Panel } from '../../components/ui'
import { dateTime, joinParts, listSep } from '../../format'
import MerchantDrawer from './MerchantDrawer'

/** Demandes d'ouverture de compte : registre de commerce à examiner, puis validation ou refus motivé. */
export default function AdminRequests() {
  const t = useT()
  const [open, setOpen] = useState(null)
  const waiting = useApi('/admin/commercants', { statut: 'a_valider' })
  const unverified = useApi('/admin/commercants', { statut: 'email_non_confirme' })
  return (
    <>
      <PageHead title={t('adm.requestsTitle')} text={t('adm.requestsText')} />
      <ErrorBox error={waiting.error} />
      {!waiting.data ? <Loading /> : waiting.data.items.length === 0 ? (
        <Empty title={t('adm.noRequests')} text={t('adm.noRequestsText')} />
      ) : (
        <div>
          {waiting.data.items.map((m) => (
            <article className="request-card" key={m.merchant_id}>
              <div>
                <h3>{m.business_name}</h3>
                <p className="meta">{joinParts(m.owner_name, m.categorie_libelle, m.city)}</p>
                <p className="meta"><bdi className="ltr">{m.email}</bdi>{m.phone ? <>{listSep()}<bdi className="ltr">{m.phone}</bdi></> : null}</p>
                <p className="meta">{t('adm.sentOn', { date: dateTime(m.created_at) })}</p>
                {m.commerce_document_name && <p className="meta"><FileText size={13} aria-hidden="true" style={{ verticalAlign: '-2px' }} /> {m.commerce_document_name}</p>}
              </div>
              <div className="actions">
                <button className="btn btn-primary" onClick={() => setOpen(m.merchant_id)}>{t('adm.review')}</button>
              </div>
            </article>
          ))}
        </div>
      )}
      {unverified.data?.items.length > 0 && (
        <Panel title={t('adm.unverifiedTitle')} subtitle={t('adm.unverifiedText')} style={{ marginTop: 18 }}>
          <div className="alert-list">
            {unverified.data.items.map((m) => (
              <div className="alert-item" key={m.merchant_id}>
                <span className="alert-icon attention"><MailWarning size={16} aria-hidden="true" /></span>
                <div><h3>{m.business_name}</h3><p><span className="ltr">{m.email}</span>, {dateTime(m.created_at)}</p></div>
              </div>
            ))}
          </div>
        </Panel>
      )}
      {open && <MerchantDrawer id={open} onClose={() => { setOpen(null); waiting.reload() }} />}
    </>
  )
}
