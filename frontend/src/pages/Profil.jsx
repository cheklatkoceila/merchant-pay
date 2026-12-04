import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Layers } from 'lucide-react'
import { api, refreshAll, toast } from '../api'
import { useAuth } from '../auth'
import { useT } from '../i18n'
import { NoticeDialog } from '../components/Google'
import { NotificationsPanel, PasswordPanel } from '../components/AccountPanels'
import { ActivitiesPanel } from '../components/Activities'
import CaissesPanel from '../components/CaissesPanel'
import SubscriptionPanel from '../components/SubscriptionPanel'
import SettingsForm, { ALERT_FIELDS, INFO_FIELDS } from '../components/SettingsForm'
import { PageHead, Panel } from '../components/ui'
import { dateTime, num } from '../format'

export default function Profil() {
  const t = useT()
  const { merchant } = useAuth()
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState(false)
  const st = merchant?.statistiques || {}
  const { hash } = useLocation()
  // /profil#activites : aller au panneau des activités une fois la page affichée (#abonnement : voir SubscriptionPanel)
  useEffect(() => {
    if (hash !== '#activites') return undefined
    const id = setTimeout(() => document.getElementById('activites')?.scrollIntoView({ block: 'start' }), 60)
    return () => clearTimeout(id)
  }, [hash])
  const run = async (path, message) => {
    setBusy(true)
    try { const r = await api(path, { method: 'POST' }); toast(message(r)); refreshAll() } catch (e) { toast(e.message) } finally { setBusy(false) }
  }
  return (
    <>
      <PageHead title={t('prof.title')} text={t('prof.text')} />
      {merchant?.activite && (
        <div className="act-banner" role="note">
          <Layers size={18} aria-hidden="true" />
          <p>{t('act.editing', { nom: merchant.business_name, compte: merchant.compte?.business_name })}</p>
        </div>
      )}
      <div className="grid grid-2" style={{ alignItems: 'start' }}>
        <div className="stack">
          <ActivitiesPanel />
          <Panel title={t('prof.info')}>
            <dl className="kv" style={{ marginBottom: 16 }}>
              <dt>{t('prof.id')}</dt><dd><bdi className="ltr">{merchant?.merchant_id}</bdi></dd>
            </dl>
            <SettingsForm fields={INFO_FIELDS} />
          </Panel>
          <SubscriptionPanel />
          <CaissesPanel />
        </div>
        <div className="stack">
          <Panel title={t('prof.goalThresholds')}>
            <SettingsForm fields={ALERT_FIELDS} />
          </Panel>
          <NotificationsPanel />
          <PasswordPanel />
          <Panel title={t('prof.account')}>
            <dl className="kv">
              <dt>{t('prof.loginMethod')}</dt><dd>{merchant?.auth_provider === 'google' ? t('prof.byGoogle') : t('prof.byEmail')}</dd>
              <dt>{t('prof.emailStatus')}</dt><dd><bdi className="ltr">{merchant?.email}</bdi> <span className="good">{merchant?.email_verified ? t('prof.verified') : ''}</span></dd>
              <dt>{t('prof.consent')}</dt>
              <dd>
                {merchant?.consent_at ? t('prof.consentOn', { date: dateTime(merchant.consent_at) }) : '—'}{' '}
                <button type="button" className="link-btn" onClick={() => setNotice(true)}>{t('register.readNotice')}</button>
              </dd>
              <dt>{t('prof.nTx')}</dt><dd>{num(st.n)}</dd>
              <dt>{t('prof.official')}</dt><dd>{num(st.n_officiel)}</dd>
              {st.premiere && <><dt>{t('prof.first')}</dt><dd>{dateTime(st.premiere)}</dd></>}
              {st.derniere && <><dt>{t('prof.last')}</dt><dd>{dateTime(st.derniere)}</dd></>}
            </dl>
            <p className="small muted" style={{ marginTop: 12 }}>{t('prof.fictive')}</p>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 12 }}>
              {st.n < 50 && (
                <button className="btn btn-small" disabled={busy} onClick={() => run('/simulation/historique', (r) => t('dash.seeded', { n: num(r.ajoutees) }))}>
                  {t('prof.seed')}
                </button>
              )}
              <button className="btn btn-small" disabled={busy} onClick={() => run('/simulation/reinitialiser', (r) => t('demo.resetDone', { n: num(r.supprimees) }))}>
                {t('prof.reset')}
              </button>
            </div>
          </Panel>
        </div>
      </div>
      {notice && <NoticeDialog onClose={() => setNotice(false)} />}
    </>
  )
}
