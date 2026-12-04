import { useState } from 'react'
import { Printer } from 'lucide-react'
import { useApi } from '../api'
import { useLang, useT } from '../i18n'
import { Brand } from '../components/Brand'
import { ChannelBars, EvolutionChart } from '../components/charts'
import { Delta, ErrorBox, Loading, Meter, PageHead } from '../components/ui'
import { da, date, dateTime, joinParts, num, pct } from '../format'

/** Rapport mensuel imprimable (ou enregistrable en PDF) : à remettre au comptable, à la banque ou à un associé. */
export default function Rapport() {
  const { lang } = useLang()
  // en français, le mois s'écrit en minuscule au milieu d'une phrase
  const inSentence = (x) => (lang === 'fr' && x ? x.charAt(0).toLowerCase() + x.slice(1) : x)
  const t = useT()
  const [mois, setMois] = useState(null)
  const { data: r, error, loading } = useApi('/rapport', mois ? { mois } : undefined)
  const k = r?.indicateurs
  const v = r?.variations
  const tiles = r && [
    { label: t('ind.montant_encaisse.name'), value: da(k.montant_encaisse), d: v.montant_encaisse.variation_pct },
    { label: t('kpi.nbTransactions'), value: num(k.nb_transactions), d: v.nb_transactions.variation_pct },
    { label: t('dash.basket'), value: da(k.panier_moyen), d: v.panier_moyen.variation_pct },
    { label: t('kpi.rejectRate'), value: pct(k.taux_rejet, 1), d: v.taux_rejet.ecart, rate: true, good: 'down' },
    { label: t('enc.declined'), value: da(k.montant_rejete), d: v.montant_rejete.variation_pct, good: 'down' },
    { label: t('enc.refunded'), value: da(k.montant_rembourse), d: v.montant_rembourse.variation_pct, good: 'down' },
    { label: t('enc.cancelled'), value: da(k.montant_annule), d: v.montant_annule.variation_pct, good: 'down' },
    { label: t('ind.ventes_brutes.name'), value: da(k.ventes_brutes), d: v.ventes_brutes.variation_pct },
  ]
  return (
    <>
      <div className="no-print">
        <PageHead title={t('rep.title')} text={t('rep.text')}>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <label htmlFor="rep-mois" className="sr-only">{t('rep.month')}</label>
            <select id="rep-mois" className="input" style={{ width: 200 }} value={mois || r?.mois || ''} onChange={(e) => setMois(e.target.value)}>
              {(r?.mois_disponibles || []).map((m) => <option key={m.mois} value={m.mois}>{m.libelle}</option>)}
            </select>
            <button className="btn btn-primary" onClick={() => window.print()} disabled={!r}><Printer size={17} aria-hidden="true" /> {t('rep.print')}</button>
          </div>
        </PageHead>
      </div>
      <ErrorBox error={error} />
      {!r ? <Loading /> : (
        <article className={`report ${loading ? 'is-refreshing' : ''}`}>
          <header className="report-head">
            <div>
              <Brand slogan={false} />
              <h2 style={{ marginTop: 14 }}>{t('rep.heading', { mois: inSentence(r.libelle) })}</h2>
              <p className="muted">{r.complet ? t('rep.complete', { debut: date(r.periode.debut), fin: date(r.periode.fin) }) : t('rep.partial', { debut: date(r.periode.debut), fin: date(r.periode.fin) })}</p>
            </div>
            <dl className="kv" style={{ fontSize: 13.5 }}>
              <dt>{t('rep.merchant')}</dt><dd><strong>{r.commercant.business_name}</strong></dd>
              <dt>{t('rep.manager')}</dt><dd>{r.commercant.owner_name || '—'}</dd>
              <dt>{t('rep.activity')}</dt><dd>{joinParts(r.commercant.categorie_libelle, r.commercant.city)}</dd>
              <dt>{t('prof.id')}</dt><dd><bdi className="ltr">{r.commercant.merchant_id}</bdi></dd>
            </dl>
          </header>

          <div className="report-grid">
            {tiles.map((x) => (
              <div className="report-kpi" key={x.label}>
                <span>{x.label}</span>
                <strong className="num">{x.value}</strong>
                <em>{r.precedent.nb_transactions ? <><Delta value={x.d} rate={x.rate} goodWhen={x.good || 'up'} /> {t('rep.vs', { mois: inSentence(r.libelle_precedent) })}</> : t('common.noPrev')}</em>
              </div>
            ))}
          </div>

          <h3>{t('rep.evolution')}</h3>
          <EvolutionChart current={r.serie} previous={[]} height={220} />

          <div className="grid grid-2" style={{ marginTop: 8 }}>
            <div>
              <h3>{t('dash.channels')}</h3>
              <ChannelBars canaux={r.canaux} metric="encaisse" />
            </div>
            <div>
              <h3>{t('ind.ch.objectif')}</h3>
              {r.objectif.montant ? (
                <>
                  <Meter value={r.objectif.progression} done={Boolean(r.objectif.atteint_le)} label={t('ind.progression_objectif.name')} />
                  <p style={{ marginTop: 8, fontSize: 14 }}>
                    {t('rep.goalLine', { pct: pct(r.objectif.progression), objectif: da(r.objectif.montant) })}{' '}
                    {r.objectif.atteint_le ? <strong className="good">{t('rep.goalReached', { date: date(r.objectif.atteint_le) })}</strong> : ''}
                  </p>
                </>
              ) : <p className="muted">{t('dash.noGoal')}</p>}
              {r.sante.score != null && (
                <>
                  <h3>{t('hs.title')}</h3>
                  <p style={{ fontSize: 14 }}><strong>{r.sante.score}/100, {r.sante.libelle}.</strong> {r.sante.resume}</p>
                </>
              )}
            </div>
          </div>

          {r.pics && (
            <>
              <h3>{t('dash.peaks')}</h3>
              <p style={{ fontSize: 14 }}>
                {t('rep.peaks', { jour: r.pics.meilleur_jour_semaine || '—', debut: r.pics.creneau_de_pointe.debut, fin: r.pics.creneau_de_pointe.fin, part: pct(r.pics.creneau_de_pointe.part_transactions) })}
              </p>
            </>
          )}

          <h3>{t('rep.alerts')}</h3>
          {r.alertes.length === 0 ? <p className="muted">{t('rep.noAlerts')}</p> : (
            <ul className="synth-list">{r.alertes.map((a) => <li key={a.id}><strong>{a.titre}</strong> ({date(a.date)}) : {a.message}</li>)}</ul>
          )}
          <h3>{t('al.recos')}</h3>
          <ul className="synth-list">{r.recommandations.slice(0, 4).map((x) => <li key={x.id}><strong>{x.titre}</strong> : {x.message}</li>)}</ul>

          <footer className="report-foot">
            <span>{t('rep.generated', { date: dateTime(r.genere_le) })}</span>
            <span>{t('rep.footer')}</span>
          </footer>
        </article>
      )}
    </>
  )
}
