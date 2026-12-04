import { useApi } from '../../api'
import { useT } from '../../i18n'
import { ErrorBox, Loading, PageHead, Panel } from '../../components/ui'
import { dateTime } from '../../format'

/** Journal d'audit : chaque action de l'administrateur (validation, refus, suspension, consultation d'un document). */
export default function AdminJournal() {
  const t = useT()
  const { data, error } = useApi('/admin/journal', { limit: 200 })
  return (
    <>
      <PageHead title={t('adm.journalTitle')} text={t('adm.journalText')} />
      <ErrorBox error={error} />
      <Panel>
        {!data ? <Loading /> : data.items.length === 0 ? <p className="muted">{t('adm.journalEmpty')}</p> : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>{t('adm.col.date')}</th><th>{t('adm.col.action')}</th><th>{t('adm.col.merchant')}</th><th>{t('adm.col.detail')}</th><th>{t('adm.col.by')}</th></tr></thead>
              <tbody>
                {data.items.map((x) => (
                  <tr key={x.id}>
                    <td className="num">{dateTime(x.created_at)}</td>
                    <td><strong>{t(`adm.action.${x.action}`)}</strong></td>
                    <td className="cell-main"><strong style={{ fontWeight: 600 }}>{x.business_name || '—'}</strong><span>{x.merchant_id}</span></td>
                    <td>{x.detail || '—'}</td>
                    <td>{x.admin_name}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </>
  )
}
