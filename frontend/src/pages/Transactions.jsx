import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ArrowDownUp, Download, Printer, Search, X } from 'lucide-react'
import { download, toast, useApi } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import { ChannelTag, ErrorBox, Loading, PageHead, Panel, StatusBadge, Trans } from '../components/ui'
import { da, date, dateTime, num, pct, signedPct, time } from '../format'

const STATUS_FILTERS = [
  { id: '', key: 'tx.all' },
  { id: 'Accepted', key: 'tx.accepted' },
  { id: 'Declined', key: 'tx.declined' },
  { id: 'Refunded', key: 'tx.refunded' },
  { id: 'Cancelled', key: 'tx.cancelled' },
]

function Detail({ id, onClose }) {
  const t = useT()
  const { data: tx, error } = useApi(`/transactions/${encodeURIComponent(id)}`)
  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onClose])
  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" role="dialog" aria-modal="true" aria-labelledby="tx-detail-title" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-head">
          <h2 id="tx-detail-title">{t('tx.detailTitle')}</h2>
          <button className="icon-btn" onClick={onClose} aria-label={t('common.close')}><X size={18} aria-hidden="true" /></button>
        </div>
        <ErrorBox error={error} />
        {!tx ? <Loading /> : (
          <div className="receipt-wrap">
            <div className="receipt ticket">
              <div className="center"><strong>{tx.commercant.business_name}</strong></div>
              <div className="center muted">{tx.commercant.merchant_id}</div>
              <hr />
              <div className="center">{dateTime(tx.transaction_date)}</div>
              <div className="amount-big num">{da(tx.amount)}</div>
              <div className="center"><StatusBadge status={tx.transaction_status} label={tx.statut_libelle} /></div>
              <hr />
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div className="receipt-row"><span>{t('tx.id')}</span><span className="dots" /><span className="ltr">{tx.transaction_id}</span></div>
                <div className="receipt-row"><span>{t('tx.channel')}</span><span className="dots" /><span>{tx.canal_court}</span></div>
                {tx.caisse_libelle && <div className="receipt-row"><span>{t('tx.till')}</span><span className="dots" /><span>{tx.caisse_libelle}</span></div>}
                <div className="receipt-row"><span>{t('tx.collected')}</span><span className="dots" /><span className="v">{da(tx.encaisse)}</span></div>
                <div className="receipt-row"><span>{t('tx.origin')}</span><span className="dots" /><span>{t(`src.${tx.source}`)}</span></div>
              </div>
              <hr />
              <p style={{ fontFamily: 'var(--font)', fontSize: 14, color: 'var(--ink-2)' }}>{tx.explication_statut}</p>
              <hr />
              <div style={{ fontFamily: 'var(--font)', fontSize: 14 }} className="stack">
                <div>{t('tx.sameDay', { n: num(tx.contexte.transactions_meme_jour), enc: da(tx.contexte.encaisse_meme_jour) })}</div>
                {tx.contexte.percentile_montant != null && <div>{t('tx.percentile', { pct: pct(tx.contexte.percentile_montant) })}</div>}
                {tx.contexte.ecart_panier_moyen_pct != null && <div>{t('tx.gap', { pct: signedPct(tx.contexte.ecart_panier_moyen_pct) })}</div>}
              </div>
            </div>
          </div>
        )}
      </aside>
    </div>
  )
}

export default function Transactions() {
  const t = useT()
  const { merchant } = useAuth()
  const meta = useApi('/meta')
  const [sp, setSp] = useSearchParams()
  const [q, setQ] = useState(sp.get('q') || '')
  const [debounced, setDebounced] = useState(q)
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState(null)
  const filters = {
    statut: sp.get('statut') || '',
    canal: sp.get('canal') || '',
    date_debut: sp.get('date_debut') || '',
    date_fin: sp.get('date_fin') || '',
    caisse: sp.get('caisse') || '',
    tri: sp.get('tri') || 'date_desc',
  }
  const tills = useApi('/caisses')
  useEffect(() => { const id = setTimeout(() => setDebounced(q), 300); return () => clearTimeout(id) }, [q])
  useEffect(() => { setPage(1) }, [debounced, sp])

  const params = useMemo(() => ({ ...filters, q: debounced, page, taille: 20 }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [sp, debounced, page])
  const { data, loading, error } = useApi('/transactions', params)

  const setFilter = (k, v) => {
    const next = new URLSearchParams(sp)
    if (v) next.set(k, v); else next.delete(k)
    setSp(next, { replace: true })
  }
  const sortBy = (field) => setFilter('tri', filters.tri === `${field}_desc` ? `${field}_asc` : `${field}_desc`)
  const reset = () => { setQ(''); setSp(new URLSearchParams(), { replace: true }) }
  const active = q || Object.entries(filters).some(([k, v]) => v && k !== 'tri')
  const exportCsv = () => download('/transactions/export', { ...filters, q: debounced }, `transactions_${merchant?.merchant_id}.csv`)
    .catch((e) => toast(e.message))

  return (
    <>
      <PageHead title={t('tx.title')} text={t('tx.text')}>
        <div className="head-actions">
          <Link className="btn" to={`/impression/transactions?${new URLSearchParams(Object.fromEntries(
            Object.entries({ ...filters, q: debounced }).filter(([, v]) => v))).toString()}`}>
            <Printer size={16} aria-hidden="true" /> {t('tx.print')}
          </Link>
          <button className="btn" onClick={exportCsv}><Download size={16} aria-hidden="true" /> {t('tx.export')}</button>
        </div>
      </PageHead>

      <div className="filters">
        <div className="search-box">
          <Search size={16} aria-hidden="true" />
          <label htmlFor="tx-q" className="sr-only">{t('tx.searchLabel')}</label>
          <input id="tx-q" className="input" type="search" dir="auto" placeholder={t('tx.search')} value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="segmented" role="group" aria-label={t('tx.statusLabel')}>
          {STATUS_FILTERS.map((s) => (
            <button key={s.id} type="button" aria-pressed={filters.statut === s.id} onClick={() => setFilter('statut', s.id)}>{t(s.key)}</button>
          ))}
        </div>
        <label htmlFor="tx-canal" className="sr-only">{t('tx.channel')}</label>
        <select id="tx-canal" className="input" style={{ width: 200, height: 38 }} value={filters.canal} onChange={(e) => setFilter('canal', e.target.value)}>
          <option value="">{t('tx.allChannels')}</option>
          {(meta.data?.canaux || []).map((c) => <option key={c.valeur} value={c.valeur}>{c.libelle}</option>)}
        </select>
        {(tills.data?.caisses?.length || 0) > 1 && (
          <>
            <label htmlFor="tx-caisse" className="sr-only">{t('tx.till')}</label>
            <select id="tx-caisse" className="input" style={{ width: 196, height: 38 }} value={filters.caisse} onChange={(e) => setFilter('caisse', e.target.value)}>
              <option value="">{t('tx.allTills')}</option>
              {tills.data.caisses.map((c) => <option key={c.caisse_id} value={c.caisse_id}>{c.nom_affiche}</option>)}
            </select>
          </>
        )}
        <span className="date-pair">
          <label htmlFor="tx-d1" className="sr-only">{t('period.from')}</label>
          <input id="tx-d1" type="date" className="input" value={filters.date_debut} onChange={(e) => setFilter('date_debut', e.target.value)} />
          <span className="muted">{t('period.to')}</span>
          <label htmlFor="tx-d2" className="sr-only">{t('period.to')}</label>
          <input id="tx-d2" type="date" className="input" value={filters.date_fin} onChange={(e) => setFilter('date_fin', e.target.value)} />
        </span>
        {active && <button className="btn btn-ghost btn-small" onClick={reset}>{t('tx.clear')}</button>}
      </div>

      <ErrorBox error={error} />
      <Panel className={loading && data ? 'is-refreshing' : ''}>
        {!data ? <Loading /> : (
          <>
            <p className="small" style={{ marginBottom: 10, color: 'var(--ink-2)' }}>
              <Trans k="tx.found" vars={{
                n: <strong>{num(data.total)}</strong>, total: <strong>{da(data.somme_montants)}</strong>, enc: <strong>{da(data.somme_encaissee)}</strong>,
              }} />
            </p>
            {data.items.length === 0 ? (
              <p className="muted" style={{ padding: '18px 0' }}>{t('tx.none')}</p>
            ) : (
              <div className="table-wrap tx-wrap">
                <table className="table clickable">
                  <thead>
                    <tr>
                      <th aria-sort={filters.tri.startsWith('date') ? (filters.tri.endsWith('asc') ? 'ascending' : 'descending') : 'none'}>
                        <button onClick={() => sortBy('date')}>{t('tx.date')} <ArrowDownUp size={13} aria-hidden="true" /></button>
                      </th>
                      <th>{t('tx.id')}</th>
                      <th>{t('tx.channel')}</th>
                      <th>{t('tx.till')}</th>
                      <th>{t('tx.status')}</th>
                      <th className="amount" aria-sort={filters.tri.startsWith('montant') ? (filters.tri.endsWith('asc') ? 'ascending' : 'descending') : 'none'}>
                        <button onClick={() => sortBy('montant')}>{t('tx.amount')} <ArrowDownUp size={13} aria-hidden="true" /></button>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((tx) => (
                      <tr key={tx.transaction_id} onClick={() => setSelected(tx.transaction_id)} tabIndex={0}
                        onKeyDown={(e) => e.key === 'Enter' && setSelected(tx.transaction_id)}>
                        <td className="num">{date(tx.transaction_date)} <span className="muted">{time(tx.transaction_date)}</span></td>
                        <td className="id">{tx.transaction_id}</td>
                        <td><ChannelTag channel={tx.payment_channel} label={tx.canal_court} /></td>
                        <td className="small">{tx.caisse_libelle || '—'}</td>
                        <td><StatusBadge status={tx.transaction_status} label={tx.statut_libelle} /></td>
                        <td className="amount">{da(tx.amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <div className="table-cards">
                  {data.items.map((tx) => (
                    <button key={tx.transaction_id} onClick={() => setSelected(tx.transaction_id)}>
                      <strong className="num">{da(tx.amount)}</strong>
                      <span style={{ textAlign: 'end' }}><StatusBadge status={tx.transaction_status} label={tx.statut_libelle} /></span>
                      <span className="small muted">{dateTime(tx.transaction_date)}</span>
                      <span className="small" style={{ textAlign: 'end' }}><ChannelTag channel={tx.payment_channel} label={tx.canal_court} /></span>
                      <span className="small muted ltr">{tx.transaction_id}</span>
                      <span className="small muted" style={{ textAlign: 'end' }}>{tx.caisse_libelle}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
            <div className="pager">
              <span className="small muted">{t('common.page', { p: data.page, n: data.pages })}</span>
              <span style={{ display: 'flex', gap: 8 }}>
                <button className="btn btn-small" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>{t('common.prevPage')}</button>
                <button className="btn btn-small" disabled={page >= data.pages} onClick={() => setPage((p) => p + 1)}>{t('common.nextPage')}</button>
              </span>
            </div>
          </>
        )}
      </Panel>
      {selected && <Detail id={selected} onClose={() => setSelected(null)} />}
    </>
  )
}
