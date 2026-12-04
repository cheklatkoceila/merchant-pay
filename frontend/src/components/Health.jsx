import { HeartPulse } from 'lucide-react'
import { useApi } from '../api'
import { useT } from '../i18n'
import { BAND_COLOR, Ring } from './Brand'
import { Loading, Panel } from './ui'

const barColor = (s) => (s >= 75 ? '#0ca30c' : s >= 60 ? '#19a67e' : s >= 45 ? '#e0a100' : '#d03b3b')

/** Score de santé du commerce : un chiffre de 0 à 100, cinq facteurs expliqués et un conseil pour chaque point faible. */
export default function HealthPanel({ compact = false }) {
  const t = useT()
  const { data: h } = useApi('/sante')
  return (
    <Panel title={t('hs.title')} subtitle={t('hs.subtitle')} actions={<HeartPulse size={20} aria-hidden="true" style={{ color: 'var(--brand)' }} />}>
      {!h ? <Loading /> : h.score == null ? <p className="muted">{h.resume}</p> : (
        <>
          <div className="health-head">
            <Ring value={h.score / 100} size={88} stroke={9} color={BAND_COLOR[h.niveau]} track="var(--surface-2)" label={t('hs.aria', { n: h.score })}>
              <strong style={{ fontSize: 24 }}>{h.score}</strong><span>/100</span>
            </Ring>
            <div>
              <h3 className={`band-${h.niveau}`}>{h.libelle}</h3>
              <p>{h.resume}</p>
            </div>
          </div>
          {h.facteurs.slice(0, compact ? 3 : 5).map((f) => (
            <div className="factor" key={f.cle}>
              <span className="f-name">{f.nom} <span className="muted small">({f.poids} %)</span></span>
              <span className="f-score">{f.score}</span>
              <span className="f-bar"><i style={{ width: `${f.score}%`, background: barColor(f.score) }} /></span>
              <span className="f-value">{f.valeur}</span>
              {f.conseil && <span className="f-tip">{f.conseil}</span>}
            </div>
          ))}
        </>
      )}
    </Panel>
  )
}
