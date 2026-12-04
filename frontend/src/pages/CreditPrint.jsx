import { useEffect } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { ArrowLeft, Printer } from 'lucide-react'
import { useApi } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { Brand } from '../components/Brand'
import { CreditDial, fmtIndicator } from '../components/CreditKit'
import { ErrorBox, Loading } from '../components/ui'
import { da, date, monthShort, monthsLabel, num, pct } from '../format'

const pad = (n) => String(n).padStart(2, '0')
const today = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}` }

/** Dossier de crédit à présenter à la banque : score, avis, indicateurs, leviers et évolution, mis en page pour
 *  l'impression ou l'enregistrement en PDF. Réservé aux abonnés Merchant Pay Crédit. */
export default function CreditPrint() {
  const { t, lang } = useLang()
  const { merchant, ready } = useAuth()
  const { data, error } = useApi(merchant ? '/credit' : null)
  useEffect(() => {
    const before = document.title
    if (data?.credit) document.title = `${t('crp.title')} ${merchant?.merchant_id || ''} ${today()}`
    return () => { document.title = before }
  }, [data, merchant, t])
  if (ready && !merchant) return <Navigate to="/connexion" replace />
  const c = data?.credit
  const m = data?.modele || {}
  const back = <ArrowLeft size={16} aria-hidden="true" style={{ transform: lang === 'ar' ? 'scaleX(-1)' : undefined }} />
  return (
    <main className="print-page" dir={lang === 'ar' ? 'rtl' : 'ltr'}>
      <div className="print-toolbar no-print">
        <Link className="btn" to="/credit">{back} {t('crp.back')}</Link>
        <span className="small muted">{t('pr.hint')}</span>
        <button type="button" className="btn btn-primary" onClick={() => window.print()} disabled={!c?.score}><Printer size={16} aria-hidden="true" /> {t('crp.print')}</button>
      </div>
      <ErrorBox error={error} />
      {!data ? <Loading /> : !data.abonnement.acces || !c || c.score == null ? (
        <div className="print-doc">
          <h1 className="print-empty-h">{t('crp.title')}</h1>
          <p>{t(!data.abonnement.acces ? 'crp.noAccess' : !c ? 'crp.noCalc' : 'cr.flag.historique_insuffisant')}</p>
          <p style={{ marginTop: 12 }}><Link to="/credit">{t('crp.back')}</Link></p>
        </div>
      ) : (
        <article className="print-doc credit-doc">
          <header className="print-head">
            <Brand slogan={false} size={30} />
            <div className="print-title">
              <h1>{t('crp.title')}</h1>
              <p>{t('crp.sub', { d: date(today()) })}</p>
            </div>
          </header>
          <section className="print-meta">
            <div>
              <strong>{merchant.business_name}</strong>
              {merchant.owner_name && <span>{merchant.owner_name}</span>}
              <span>{[data.commerce.categorie, data.commerce.ville].filter(Boolean).join(', ')}</span>
              {merchant.address && <span>{merchant.address}</span>}
              <span className="ltr">{merchant.merchant_id}</span>
            </div>
            <ul>
              <li>{t('adm.cr.window', { a: date(c.fenetre[0]), b: date(c.fenetre[1]) })}</li>
              {data.dernier_calcul && <li>{t('crp.calcOn', { d: date(data.dernier_calcul.date), n: num(data.dernier_calcul.transactions), p: `${c.score} %` })}</li>}
              <li>{t('cr.model', { nom: t(`cr.mn.${m.modele}`), v: m.version, d: date(m.entraine_le) })}</li>
            </ul>
          </section>

          <section className="cdoc-score">
            <CreditDial score={c.score} tone="print" size={210} animate={false} caption={t(`cr.band.${c.tranche}`)} />
            <div className="cdoc-verdict">
              <h2>{t(`cr.avis.${c.avis}`)}</h2>
              <p>{t(`cr.rel.${c.fiabilite}`)}</p>
              {c.alertes.length > 0 && <ul>{c.alertes.map((a) => <li key={a}>{t(`cr.flag.${a}`)}</li>)}</ul>}
              {c.financement && (
                <p className="cdoc-fin">{t('crp.fin', { montant: da(c.financement.montant), duree: monthsLabel(c.financement.duree_mois) })}</p>
              )}
            </div>
          </section>

          <section className="print-totals cdoc-totals">
            <div><span>{t('cr.chip.ca')}</span><strong className="num">{da(c.resume.ca_mensuel)}</strong></div>
            <div><span>{t('cr.chip.days')}</span><strong className="num">{t('cr.chip.daysValue', { n: num(c.resume.jours_actifs), d: num(c.resume.jours) })}</strong></div>
            <div><span>{t('cr.chip.reject')}</span><strong className="num">{pct(c.resume.taux_rejet, 1)}</strong></div>
            <div><span>{t('cr.chip.tx')}</span><strong className="num">{num(c.resume.transactions)}</strong></div>
          </section>

          <div className="cdoc-cols">
            <section>
              <h3>{t('crp.indicators')}</h3>
              <table className="print-table">
                <thead><tr><th>{t('cr.ind.col')}</th><th className="amount">{t('adm.cr.merchantCol')}</th><th className="amount">{t('cr.ind.ref')}</th></tr></thead>
                <tbody>
                  {c.indicateurs.map((x) => (
                    <tr key={x.indicateur}><td>{t(`cr.f.${x.indicateur}`)}</td><td className="amount">{fmtIndicator(x.indicateur, x.valeur, t)}</td><td className="amount">{fmtIndicator(x.indicateur, x.repere, t)}</td></tr>
                  ))}
                </tbody>
              </table>
            </section>
            <section>
              <h3>{t('cr.history')}</h3>
              <table className="print-table">
                <thead><tr><th>{t('crp.month')}</th><th className="amount">{t('cr.score')}</th></tr></thead>
                <tbody>
                  {c.historique.map((h) => (
                    <tr key={h.date}><td>{monthShort(h.date.slice(0, 7))}</td><td className="amount">{h.score} / 100{h.provisoire ? ` (${t('cr.provisional')})` : ''}</td></tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>

          {(c.explications.leviers.length > 0 || c.explications.forces.length > 0) && (
            <div className="cdoc-cols">
              <section>
                <h3>{t('adm.cr.levers')}</h3>
                {c.explications.leviers.length ? (
                  <ul className="cdoc-list">
                    {c.explications.leviers.map((x) => <li key={x.indicateur}><strong>{t(`cr.f.${x.indicateur}`)}</strong> <span>{t('cr.pts', { n: x.points })}</span><br /><small>{t('crp.val', { v: fmtIndicator(x.indicateur, x.valeur, t) })}, {t('cr.ref', { v: fmtIndicator(x.indicateur, x.repere, t) })}</small></li>)}
                  </ul>
                ) : <p className="small">{t('adm.cr.noLevers')}</p>}
              </section>
              <section>
                <h3>{t('cr.strengths')}</h3>
                {c.explications.forces.length ? (
                  <ul className="cdoc-list">
                    {c.explications.forces.map((x) => <li key={x.indicateur}><strong>{t(`cr.f.${x.indicateur}`)}</strong> <span>{t('cr.ptsAt', { n: x.points })}</span><br /><small>{t('crp.val', { v: fmtIndicator(x.indicateur, x.valeur, t) })}, {t('cr.refLow', { v: fmtIndicator(x.indicateur, x.repere, t) })}</small></li>)}
                  </ul>
                ) : <p className="small">{t('adm.cr.noStrengths')}</p>}
              </section>
            </div>
          )}

          <section className="cdoc-bank">
            <h3>{t('crp.bankBox')}</h3>
            <div className="cdoc-bank-grid">
              <div><span>{t('crp.decision')}</span></div>
              <div><span>{t('crp.amount')}</span></div>
              <div><span>{t('crp.signature')}</span></div>
            </div>
          </section>
          <p className="cdoc-legal">{t('crp.legal')}</p>
          <footer className="print-foot">
            <span>Merchant Pay, FINOVIA ENSM × SATIM</span>
            <span className="ltr">{merchant.merchant_id}</span>
          </footer>
        </article>
      )}
    </main>
  )
}
