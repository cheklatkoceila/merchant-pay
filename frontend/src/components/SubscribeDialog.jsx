import { useState } from 'react'
import { BadgeCheck } from 'lucide-react'
import { api, toast } from '../api'
import { useLang } from '../i18n'
import { Modal } from './ui'
import { da, date } from '../format'

/** Confirmation de l'abonnement (paiement simulé : aucune donnée de carte n'est demandée). */
export default function SubscribeDialog({ sub, onClose, onDone }) {
  const { t } = useLang()
  const [busy, setBusy] = useState(false)
  const inTrial = sub.statut === 'essai'
  const confirm = async () => {
    setBusy(true)
    try {
      await api('/abonnement/souscrire', { method: 'POST' })
      toast(t('cr.subscribed'))
      onDone?.()
      onClose()
    } catch (e) { toast(e.message) } finally { setBusy(false) }
  }
  return (
    <Modal title={t('sub.confirmTitle')} onClose={onClose} labelledBy="sub-confirm-title" actions={(
      <>
        <button type="button" className="btn" onClick={onClose}>{t('common.cancel')}</button>
        <button type="button" className="btn btn-primary" onClick={confirm} disabled={busy}><BadgeCheck size={16} aria-hidden="true" /> {t('sub.confirm')}</button>
      </>
    )}>
      <div className="sub-confirm">
        <div className="sub-confirm-price"><strong className="num">{da(sub.prix)}</strong><span>{t('cr.t.month')}</span></div>
        <p>{inTrial ? t('sub.confirmTrial', { d: date(sub.fin_essai) }) : t('sub.confirmText')}</p>
        <p className="small muted">{t('sub.demo')}</p>
      </div>
    </Modal>
  )
}

