import { useEffect, useRef } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Printer } from 'lucide-react'
import { useApi } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { Brand } from '../components/Brand'
import { ErrorBox, Loading } from '../components/ui'
import { da, date, dateTime, num, pct } from '../format'

/** Relevé des transactions filtrées, mis en page pour l'impression ou l'enregistrement en PDF (« Imprimer » du navigateur). */
export default function Impression() {
  const { t, lang } = useLang()
  const { merchant, ready } = useAuth()
  const [sp] = useSearchParams()
  const params = Object.fromEntries(sp.entries())
  const { data, error } = useApi(merchant ? '/transactions/impression' : null, params)
  const meta = useApi('/meta')
  const tills = useApi(merchant ? '/caisses' : null)
  const printed = useRef(false)

  useEffect(() => {
    if (data && !printed.current && sp.get('auto') !== '0') {
      printed.current = true
      setTimeout(() => window.print(), 600) // le temps d'afficher les polices
    }
  }, [data, sp])
  useEffect(() => {
    const before = document.title
    if (data) document.title = `${t('pr.docTitle')} ${data.commercant.merchant_id} ${data.genere_le.slice(0, 10)}`
    return () => { document.title = before }
  }, [data, t])

  if (ready && !merchant) return <Navigate to="/connexion" replace />
  const statusLabel = Object.fromEntries((meta.data?.statuts || []).map((s) => [s.valeur, s.libelle]))
  const channelLabel = Object.fromEntries((meta.data?.canaux || []).map((s) => [s.valeur, s.libelle]))
  const tillLabel = Object.fromEntries((tills.data?.caisses || []).map((c) => [c.caisse_id, c.nom_affiche]))
  const filters = [
    params.date_debut || params.date_fin ? t('pr.fPeriod', { debut: params.date_debut ? date(params.date_debut) : '…', fin: params.date_fin ? date(params.date_fin) : '…' }) : t('pr.fAllDates'),
    params.statut ? `${t('tx.status')} : ${params.statut.split(',').map((s) => statusLabel[s] || s).join(', ')}` : null,
    params.canal ? `${t('tx.channel')} : ${channelLabel[params.canal] || params.canal}` : null,
    params.caisse ? `${t('tx.till')} : ${tillLabel[params.caisse] || params.caisse}` : null,
    params.q ? `${t('pr.fSearch')} : « ${params.q} »` : null,
  ].filter(Boolean)
  const tot = data?.totaux

  return (
    <main className="print-page" dir={lang === 'ar' ? 'rtl' : 'ltr'}>
      <div className="print-toolbar no-print">
        <Link className="btn" to={`/transactions?${sp.toString()}`}><ArrowLeft size={16} aria-hidden="true" style={{ transform: lang === 'ar' ? 'scaleX(-1)' : undefined }} /> {t('pr.back')}</Link>
        <span className="small muted">{t('pr.hint')}</span>
        <button type="button" className="btn btn-primary" onClick={() => window.print()} disabled={!data}><Printer size={16} aria-hidden="true" /> {t('pr.print')}</button>
      </div>
      <ErrorBox error={error} />
      {!data ? <Loading /> : (
        <article className="print-doc">
          <header className="print-head">
            <Brand slogan={false} size={30} />
            <div className="print-title">
              <h1>{t('pr.title')}</h1>
              <p>{t('pr.generated', { date: dateTime(data.genere_le) })}</p>
            </div>
          </header>
          <section className="print-meta">
            <div>
              <strong>{data.commercant.business_name}</strong>
              <span>{data.commercant.owner_name}</span>
              <span>{[data.commercant.categorie_libelle, data.commercant.city].filter(Boolean).join(' · ')}</span>
              {data.commercant.address && <span>{data.commercant.address}</span>}
              <span className="ltr">{data.commercant.merchant_id}</span>
            </div>
            <ul>{filters.map((f) => <li key={f}>{f}</li>)}</ul>
          </section>
          <section className="print-totals">
            <div><span>{t('pr.count')}</span><strong className="num">{num(tot.n)}</strong></div>
            <div><span>{t('pr.collected')}</span><strong className="num">{da(tot.encaisse)}</strong></div>
            <div><span>{t('pr.declined')}</span><strong className="num">{da(tot.rejete)}</strong></div>
            <div><span>{t('pr.refunded')}</span><strong className="num">{da(tot.rembourse)}</strong></div>
            <div><span>{t('pr.cancelled')}</span><strong className="num">{da(tot.annule)}</strong></div>
            <div><span>{t('pr.acceptRate')}</span><strong className="num">{tot.n ? pct(tot.n_acc / tot.n, 1) : '—'}</strong></div>
          </section>
          {data.tronque && <p className="print-warn">{t('pr.truncated', { n: num(data.limite), total: num(data.total) })}</p>}
          {data.items.length === 0 ? <p className="muted">{t('tx.none')}</p> : (
            <table className="print-table">
              <thead>
                <tr>
                  <th>{t('tx.date')}</th><th>{t('tx.id')}</th><th>{t('tx.channel')}</th><th>{t('tx.till')}</th>
                  <th>{t('tx.status')}</th><th className="amount">{t('tx.amount')}</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((x) => (
                  <tr key={x.transaction_id} className={`st-${x.transaction_status}`}>
                    <td className="num">{dateTime(x.transaction_date)}</td>
                    <td className="ltr num">{x.transaction_id}</td>
                    <td>{x.canal_court}</td>
                    <td>{x.caisse_libelle || '—'}</td>
                    <td>{x.statut_libelle}</td>
                    <td className="amount num">{da(x.amount)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr><td colSpan={5}>{t('pr.totalAll')}</td><td className="amount num">{da(tot.total)}</td></tr>
              </tfoot>
            </table>
          )}
          <footer className="print-foot">
            <span>{t('pr.footer')}</span>
            <span>{t('app.fictive')}</span>
          </footer>
        </article>
      )}
    </main>
  )
}
