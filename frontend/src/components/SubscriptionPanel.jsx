import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Sparkles } from 'lucide-react'
import { api, refreshAll, toast, useApi } from '../api'
import { useLang } from '../i18n'
import SubscribeDialog from './SubscribeDialog'
import { ErrorBox, Loading, Modal, Panel } from './ui'
import { da, date } from '../format'

/** Abonnement « Merchant Pay Crédit » dans le profil : statut, prix, dates, essai, souscription, résiliation, échéances.
 *  Les prélèvements sont simulés : aucune donnée de carte n'est demandée. */
export default function SubscriptionPanel() {
  const { t } = useLang()
  const { data, error, loading, reload } = useApi('/abonnement')
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState(false)
  const [cancel, setCancel] = useState(false)
  const location = useLocation()
  useEffect(() => {
    if (data && location.hash === '#abonnement') document.getElementById('abonnement')?.scrollIntoView({ block: 'start' })
  }, [data, location.hash])
  const done = () => { reload(); refreshAll() }
  const trial = async () => {
    setBusy(true)
    try { await api('/abonnement/essai', { method: 'POST' }); toast(t('cr.activated')); done() } catch (e) { toast(e.message) } finally { setBusy(false) }
  }
  const resign = async () => {
    setBusy(true)
    try {
      const r = await api('/abonnement/resilier', { method: 'POST' })
      toast(t('sub.canceled', { d: date(r?.fin_acces || data.fin_periode || data.fin_essai) }))
      setCancel(false)
      done()
    } catch (e) { toast(e.message) } finally { setBusy(false) }
  }
  const s = data
  const until = s ? (s.fin_acces || s.fin_periode || s.fin_essai) : null
  return (
    <Panel id="abonnement" title={t('sub.title')} subtitle={t('sub.sub')} className="sub-panel"
      actions={<Sparkles size={20} aria-hidden="true" style={{ color: 'var(--gold-ink)' }} />}>
      {!s ? (loading ? <Loading /> : <ErrorBox error={error} />) : (
        <>
          {!s.statut ? <p>{t('sub.none', { n: s.essai_jours })}</p> : (
            <dl className="kv sub-kv">
              <dt>{t('sub.status')}</dt>
              <dd><span className={`sub-chip st-${s.statut}`}>{t(`sub.st.${s.statut}`)}</span></dd>
              <dt>{t('sub.price')}</dt>
              <dd className="num">{da(s.prix)} {t('cr.t.month')}</dd>
              {s.statut === 'essai' && <><dt>{t('sub.trialEnd')}</dt><dd>{date(s.fin_essai)} ({t('cr.trialLeft', { n: s.jours_restants ?? 0 })})</dd></>}
              {s.statut === 'actif' && s.prochain_prelevement && <><dt>{t('sub.next')}</dt><dd>{date(s.prochain_prelevement)}</dd></>}
              {(s.statut === 'resilie' || s.statut === 'expire') && until && <><dt>{t('sub.until')}</dt><dd>{date(until)}</dd></>}
            </dl>
          )}
          <div className="sub-actions">
            {s.acces && <Link className="btn btn-primary" to="/credit">{t('sub.open')}</Link>}
            {s.essai_disponible && <button type="button" className="btn btn-gold" onClick={trial} disabled={busy}>{t('sub.trial', { n: s.essai_jours })}</button>}
            {s.statut !== 'actif' && <button type="button" className="btn" onClick={() => setConfirm(true)} disabled={busy}>{t('sub.subscribe')}</button>}
            {(s.statut === 'actif' || s.statut === 'essai') && <button type="button" className="btn btn-danger" onClick={() => setCancel(true)} disabled={busy}>{t('sub.cancel')}</button>}
          </div>
          {s.paiements?.length > 0 && (
            <>
              <h3 className="sub-h">{t('sub.payments')}</h3>
              <ul className="req-list">
                {s.paiements.map((p) => (
                  <li key={p.id}>
                    <div className="req-main">
                      <strong className="num">{da(p.amount_da)}</strong>
                      <span className="req-status st-accordee">{t('sub.paid')}</span>
                    </div>
                    <span className="small muted">{t('sub.period', { a: date(p.period_start), b: date(p.period_end) })}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
          <p className="small muted" style={{ marginTop: 12 }}>{t('sub.demo')}</p>
        </>
      )}
      {confirm && s && <SubscribeDialog sub={s} onClose={() => setConfirm(false)} onDone={done} />}
      {cancel && s && (
        <Modal title={t('sub.cancel')} onClose={() => setCancel(false)} labelledBy="sub-cancel-title" actions={(
          <>
            <button type="button" className="btn" onClick={() => setCancel(false)}>{t('common.cancel')}</button>
            <button type="button" className="btn btn-danger" onClick={resign} disabled={busy}>{t('sub.cancel')}</button>
          </>
        )}>
          <p>{t('sub.cancelConfirm', { d: date(until) })}</p>
        </Modal>
      )}
    </Panel>
  )
}
