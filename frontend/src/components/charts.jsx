import {
  Area, Bar, BarChart, CartesianGrid, ComposedChart, LabelList, Line, LineChart, ReferenceDot, ReferenceLine,
  ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis,
} from 'recharts'
import { useLang } from '../i18n'
import { useTheme } from '../theme'
import { axisCompact, da, dateLong, daCompact, dateShort, monthShort, num, pct } from '../format'

/* Les graphiques restent orientés de gauche à droite (le temps s'y lit ainsi), y compris en arabe :
   chaque graphique est enveloppé dans .chart-box (direction: ltr). */

function useAxes() {
  const { palette } = useTheme()
  const axis = {
    tick: { fill: palette.chart.tick, fontSize: 12 },
    tickLine: false,
    axisLine: { stroke: palette.chart.axis },
  }
  return { axis, yAxis: { ...axis, axisLine: false, width: 52, tickFormatter: axisCompact }, palette }
}

const dot = (surface) => ({ r: 4, stroke: surface, strokeWidth: 2 })

/** Infobulle : la valeur d'abord, le nom de la série ensuite, avec une clé en trait. */
function Tip({ active, payload, title, rows, extra }) {
  if (!active || !payload?.length) return null
  const point = payload[0].payload
  return (
    <div className="chart-tooltip" dir="auto">
      <div className="t">{title(point)}</div>
      {extra?.(point)}
      {rows.filter((r) => r.value(point) != null).map((r) => (
        <div className="row" key={r.name}>
          <i className="key" style={{ background: r.color }} />
          <strong>{r.format ? r.format(r.value(point)) : da(r.value(point))}</strong>
          <span>{r.name}{r.note && r.note(point) ? ` (${r.note(point)})` : ''}</span>
        </div>
      ))}
    </div>
  )
}

export function Legend({ items }) {
  return (
    <div className="legend">
      {items.map((it) => (
        <span key={it.label}>
          {it.type === 'line'
            ? <i className="line-key" style={{ background: it.color, opacity: it.opacity ?? 1 }} />
            : it.type === 'dot'
              ? <i className="dot-key" style={{ background: it.color }} />
              : <i className="swatch" style={{ background: it.color, opacity: it.opacity ?? 1 }} />}
          {it.label}
        </span>
      ))}
    </div>
  )
}

/** Encaissé par jour, période actuelle vs période précédente alignée jour à jour. */
export function EvolutionChart({ current, previous, height = 260, anomalies = [] }) {
  const { t } = useLang()
  const { axis, yAxis, palette } = useAxes()
  const hasPrev = Boolean(previous?.some((p) => p.encaisse > 0))
  const byDate = Object.fromEntries((anomalies || []).map((a) => [a.date, a]))
  const data = current.map((p, i) => ({
    label: p.label, date: p.periode, encaisse: p.encaisse, anomalie: byDate[p.periode] || null,
    precedent: hasPrev ? previous?.[i]?.encaisse ?? null : null, datePrec: previous?.[i]?.periode,
  }))
  const marks = data.filter((p) => p.anomalie)
  const interval = Math.max(0, Math.ceil(data.length / 7) - 1)
  const { current: cur, previous: prev } = palette.series
  return (
    <>
      {(hasPrev || marks.length > 0) && (
        <Legend items={[
          { label: t('chart.selected'), color: cur, type: 'line' },
          ...(hasPrev ? [{ label: t('chart.previous'), color: prev, type: 'line' }] : []),
          ...(marks.length ? [{ label: t('chart.anomaly'), color: palette.status?.critical || '#d03b3b', type: 'dot' }] : []),
        ]} />
      )}
      <div className="chart-box">
        <ResponsiveContainer width="100%" height={height}>
          <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={palette.chart.grid} />
            <XAxis dataKey="label" interval={interval} {...axis} />
            <YAxis {...yAxis} />
            <Tooltip cursor={{ stroke: palette.chart.axis }} content={<Tip
              title={(p) => dateLong(p.date)}
              extra={(p) => p.anomalie && <div className={`tip-anomaly ${p.anomalie.sens}`}>{p.anomalie.titre}</div>}
              rows={[
                { name: t('chart.collected'), color: cur, value: (p) => p.encaisse },
                { name: t('chart.usual'), color: palette.chart.axis, value: (p) => p.anomalie?.reference ?? null },
                { name: t('chart.previous'), color: prev, value: (p) => p.precedent, note: (p) => dateShort(p.datePrec) },
              ]} />} />
            <Area type="monotone" dataKey="encaisse" stroke={cur} strokeWidth={2} fill={cur}
              fillOpacity={0.1} dot={false} activeDot={dot(palette.chart.surface)} isAnimationActive={false} />
            {hasPrev && (
              <Line type="monotone" dataKey="precedent" stroke={prev} strokeWidth={1.5} dot={false}
                activeDot={dot(palette.chart.surface)} isAnimationActive={false} />
            )}
            {marks.map((p) => (
              <ReferenceDot key={p.date} x={p.label} y={p.encaisse} r={6} isFront
                fill={p.anomalie.sens === 'bas' ? (palette.status?.critical || '#d03b3b') : (palette.status?.good || '#0ca30c')}
                stroke={palette.chart.surface} strokeWidth={2} />
            ))}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

/** Cumul du mois, projection et fourchette Monte Carlo, avec la ligne d'objectif. */
export function GoalChart({ objectif, height = 220 }) {
  const { t } = useLang()
  const { axis, yAxis, palette } = useAxes()
  const data = objectif.serie.map((d) => ({ ...d, fourchette: d.bas != null ? [d.bas, d.haut] : null }))
  const top = Math.max(objectif.objectif * 1.12, ...data.map((d) => d.haut || d.reel || 0))
  const cur = palette.series.current
  return (
    <>
      <Legend items={[
        { label: t('chart.cumulative'), color: cur, type: 'line' },
        { label: t('chart.projection'), color: cur, type: 'line', opacity: 0.45 },
        { label: t('chart.range'), color: cur, opacity: 0.18 },
      ]} />
      <div className="chart-box">
        <ResponsiveContainer width="100%" height={height}>
          <ComposedChart data={data} margin={{ top: 14, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={palette.chart.grid} />
            <XAxis dataKey="jour" {...axis} interval={4} />
            <YAxis {...yAxis} domain={[0, top]} />
            <Tooltip cursor={{ stroke: palette.chart.axis }} content={<Tip
              title={(p) => dateLong(p.date)}
              rows={[
                { name: t('chart.cumulative'), color: cur, value: (p) => p.reel },
                { name: t('chart.projection'), color: cur, value: (p) => (p.reel == null ? p.prevu : null) },
                { name: t('chart.low'), color: palette.series.previous, value: (p) => (p.reel == null ? p.bas : null) },
                { name: t('chart.high'), color: palette.series.previous, value: (p) => (p.reel == null ? p.haut : null) },
              ]} />} />
            <Area dataKey="fourchette" stroke="none" fill={cur} fillOpacity={0.14} isAnimationActive={false} />
            <ReferenceLine y={objectif.objectif} stroke={palette.chart.ink2} strokeWidth={1}
              label={{ value: t('chart.target', { montant: da(objectif.objectif) }), position: 'insideTopLeft', fill: palette.chart.ink2, fontSize: 12 }} />
            <Line dataKey="reel" stroke={cur} strokeWidth={2} dot={false} isAnimationActive={false} activeDot={dot(palette.chart.surface)} />
            <Line dataKey="prevu" stroke={cur} strokeOpacity={0.45} strokeWidth={2} dot={false}
              isAnimationActive={false} activeDot={dot(palette.chart.surface)} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

/** Barres horizontales par canal : une couleur fixe par canal, nom et valeur affichés.
 *  metric = 'nb' (nombre de transactions) ou 'encaisse' (montant encaissé). */
export function ChannelBars({ canaux, metric = 'nb' }) {
  const { t } = useLang()
  const { channel } = useTheme()
  const value = (c) => (metric === 'nb' ? c.nb : c.encaisse)
  const rows = [...canaux].sort((a, b) => value(b) - value(a))
  const max = Math.max(...rows.map(value), 1)
  return (
    <div className="bars-h">
      {rows.map((c) => (
        <div className="bar-row" key={c.canal} title={`${c.libelle} : ${t('dash.nTransactions', { n: num(c.nb) })}, ${da(c.encaisse)}`}>
          <span className="channel">
            <i className="swatch" style={{ background: channel(c.canal) }} aria-hidden="true" />
            {c.libelle}
          </span>
          <div className="bar-track">
            <div className="bar-fill" style={{ width: `${(value(c) / max) * 100}%`, background: channel(c.canal) }} />
          </div>
          <span className="v">
            {metric === 'nb' ? t('dash.nTransactions', { n: num(c.nb) }) : daCompact(c.encaisse)}
            <small>{pct(metric === 'nb' ? c.part_nb : c.part_encaisse)}</small>
          </span>
        </div>
      ))}
    </div>
  )
}

const shortDay = (lang, name) => (lang === 'ar' ? name : name.slice(0, 3))

/** Encaissé moyen par jour de semaine (dimanche → samedi). */
export function WeekdayBars({ data, height = 190 }) {
  const { t, lang } = useLang()
  const { axis, yAxis, palette } = useAxes()
  const max = Math.max(...data.map((d) => d.encaisse_moyen))
  const rows = data.map((d) => ({ ...d, court: shortDay(lang, d.jour), top: d.encaisse_moyen === max ? axisCompact(max) : '' }))
  return (
    <div className="chart-box">
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={rows} margin={{ top: 22, right: 4, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={palette.chart.grid} />
          <XAxis dataKey="court" {...axis} interval={0} />
          <YAxis {...yAxis} />
          <Tooltip cursor={{ fill: palette.chart.cursor }} content={<Tip title={(p) => p.jour}
            rows={[{ name: t('chart.onAverage'), color: palette.series.current, value: (p) => p.encaisse_moyen }]} />} />
          <Bar dataKey="encaisse_moyen" fill={palette.series.current} radius={[4, 4, 0, 0]} maxBarSize={24} isAnimationActive={false}>
            <LabelList dataKey="top" position="top" fill={palette.chart.ink2} fontSize={12} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

/** Colonnes empilées par statut : ce qui a été tenté et ce qui a réellement été encaissé. */
export function StatusColumns({ serie, height = 300 }) {
  const { t } = useLang()
  const { axis, yAxis, palette, status } = { ...useAxes(), status: useTheme().status }
  const keys = [
    { key: 'encaisse', status: 'Accepted', label: t('chart.accepted') },
    { key: 'rembourse', status: 'Refunded', label: t('chart.refunded') },
    { key: 'rejete', status: 'Declined', label: t('chart.declined') },
    { key: 'annule', status: 'Cancelled', label: t('chart.cancelled') },
  ]
  const interval = Math.max(0, Math.ceil(serie.length / 10) - 1)
  const data = serie.map((p) => ({ ...p, label: p.partiel ? `${p.label}*` : p.label }))
  return (
    <>
      <Legend items={keys.map((k) => ({ label: k.label, color: status(k.status).color }))} />
      <div className="chart-box">
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={palette.chart.grid} />
            <XAxis dataKey="label" interval={interval} {...axis} />
            <YAxis {...yAxis} />
            <Tooltip cursor={{ fill: palette.chart.cursor }} content={<Tip
              title={(p) => (p.partiel ? `${p.label.replace('*', '')} ${t('chart.partial')}` : p.label)}
              rows={keys.map((k) => ({ name: k.label, color: status(k.status).color, value: (p) => p[k.key] }))} />} />
            {keys.map((k, i) => (
              <Bar key={k.key} dataKey={k.key} stackId="s" fill={status(k.status).color} stroke={palette.chart.surface} strokeWidth={1}
                maxBarSize={24} radius={i === keys.length - 1 ? [4, 4, 0, 0] : 0} isAnimationActive={false} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      {data.some((p) => p.partiel) && <p className="small muted" style={{ marginTop: 6 }}>{t('chart.partialNote')}</p>}
    </>
  )
}

/** Deux périodes superposées, alignées par rang de jour. */
export function CompareChart({ s1, s2, label1, label2, height = 240 }) {
  const { t } = useLang()
  const { axis, yAxis, palette } = useAxes()
  const n = Math.max(s1.length, s2.length)
  const data = Array.from({ length: n }, (_, i) => ({
    rang: i + 1, a: s1[i]?.encaisse ?? null, b: s2[i]?.encaisse ?? null, da: s1[i]?.periode, db: s2[i]?.periode,
  }))
  const { current: cur, previous: prev } = palette.series
  return (
    <>
      <Legend items={[{ label: label1, color: cur, type: 'line' }, { label: label2, color: prev, type: 'line' }]} />
      <div className="chart-box">
        <ResponsiveContainer width="100%" height={height}>
          <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={palette.chart.grid} />
            <XAxis dataKey="rang" {...axis} interval={Math.max(0, Math.ceil(n / 8) - 1)} tickFormatter={(v) => t('chart.dayN', { n: v })} />
            <YAxis {...yAxis} />
            <Tooltip cursor={{ stroke: palette.chart.axis }} content={<Tip title={(p) => t('chart.dayOfPeriod', { n: p.rang })}
              rows={[
                { name: label1, color: cur, value: (p) => p.a, note: (p) => (p.da ? dateShort(p.da) : '') },
                { name: label2, color: prev, value: (p) => p.b, note: (p) => (p.db ? dateShort(p.db) : '') },
              ]} />} />
            <Line dataKey="a" stroke={cur} strokeWidth={2} dot={false} isAnimationActive={false} activeDot={dot(palette.chart.surface)} />
            <Line dataKey="b" stroke={prev} strokeWidth={1.5} dot={false} isAnimationActive={false} activeDot={dot(palette.chart.surface)} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

/** Carte d'activité jour de semaine × heure (rampe séquentielle à une teinte). */
export function Heatmap({ heatmap }) {
  const { t, lang } = useLang()
  const { palette } = useTheme()
  const seq = palette.sequential
  const { jours, heures, valeurs, max } = heatmap
  const color = (v) => (v === 0 ? palette.empty : seq[Math.min(seq.length - 1, Math.floor((v / Math.max(max, 1)) * (seq.length - 1)))])
  return (
    <>
      <div className={`heatmap ${lang === 'ar' ? 'heatmap-ar' : ''}`} role="img" aria-label={t('heat.aria')}>
        <span />
        {heures.map((h) => <span className="hlabel" key={h}>{h}</span>)}
        {jours.map((j, r) => (
          <div key={j} style={{ display: 'contents' }}>
            <span className="dlabel">{shortDay(lang, j)}</span>
            {valeurs[r].map((v, h) => (
              <span key={h} className="cell" style={{ background: color(v) }} title={t('heat.cell', { jour: j, h, n: v })} />
            ))}
          </div>
        ))}
      </div>
      <div className="heat-scale">
        <span>{t('heat.less')}</span>
        <span className="ramp">{[0, 2, 4, 6, 8, 10, 12].map((i) => <i key={i} style={{ background: seq[i] }} />)}</span>
        <span>{t('heat.more', { n: max })}</span>
      </div>
    </>
  )
}

/** Fourchette P10–P90 avec médiane, et repère d'objectif. */
export function RangeChart({ rows, goal }) {
  const { t } = useLang()
  const lo = Math.min(...rows.map((r) => r.p10), goal || Infinity) * 0.95
  const hi = Math.max(...rows.map((r) => r.p90), goal || 0) * 1.03
  const x = (v) => `${((v - lo) / (hi - lo)) * 100}%`
  return (
    <div className="stack" style={{ gap: 18 }}>
      {rows.map((r) => (
        <div key={r.label}>
          <div className="range-label"><span>{r.label}</span><span className="num">{daCompact(r.p10)} – {daCompact(r.p90)}</span></div>
          <div className="range" title={t('sim.rangeTip', { label: r.label, lo: da(r.p10), hi: da(r.p90), mid: da(r.p50) })}>
            <div className="track" />
            <div className="band" style={{ left: x(r.p10), width: `calc(${x(r.p90)} - ${x(r.p10)})`, background: r.color, opacity: 0.28 }} />
            <div className="mid" style={{ left: x(r.p50) }} />
            {goal ? <div className="goal" style={{ left: x(goal) }} /> : null}
          </div>
        </div>
      ))}
      {goal ? <div className="small muted">{t('sim.rangeGoal', { goal: da(goal) })}</div> : null}
    </div>
  )
}

/** Petite courbe de tendance hebdomadaire, avec infobulle au survol. */
/** Courbe blanche du bandeau d'accueil : l'encaissé jour par jour sur la période choisie. */
export function HeroSpark({ points, height = '100%' }) {
  const { t } = useLang()
  if (!points || points.length < 2) return null
  return (
    <div className="chart-box hero-spark" role="img" aria-label={t('chart.collected')}>
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={points} margin={{ top: 6, right: 2, bottom: 2, left: 2 }}>
          <defs>
            <linearGradient id="heroFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#ffffff" stopOpacity={0.32} />
              <stop offset="100%" stopColor="#ffffff" stopOpacity={0} />
            </linearGradient>
          </defs>
          <YAxis hide domain={[0, 'dataMax']} />
          <XAxis dataKey="label" hide />
          <Tooltip cursor={{ stroke: 'rgba(255,255,255,0.45)' }} wrapperStyle={{ zIndex: 5 }} content={<Tip
            title={(p) => dateLong(p.periode)}
            rows={[{ name: t('chart.collected'), color: '#0f7b5f', value: (p) => p.encaisse }]} />} />
          <Area type="monotone" dataKey="encaisse" stroke="#ffffff" strokeWidth={2} fill="url(#heroFill)"
            dot={false} activeDot={{ r: 4, fill: '#ffffff', stroke: '#0f7b5f', strokeWidth: 2 }} isAnimationActive={false} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}

export function Sparkline({ points, format, label, height = 44 }) {
  const { t } = useLang()
  const { palette } = useTheme()
  if (!points || points.length < 2) return null
  const cur = palette.series.current
  return (
    <div className="chart-box" role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={points} margin={{ top: 6, right: 6, bottom: 4, left: 6 }}>
          <YAxis hide domain={['dataMin', 'dataMax']} />
          <Tooltip cursor={{ stroke: palette.chart.axis }} wrapperStyle={{ zIndex: 5 }} content={<Tip
            title={(p) => t('ind.weekOf', { date: dateShort(p.semaine) })}
            rows={[{ name: '', color: cur, value: (p) => p.v, format }]} />} />
          <Line dataKey="v" stroke={cur} strokeWidth={2} isAnimationActive={false}
            dot={(props) => (props.index === points.length - 1
              ? <circle key="last" cx={props.cx} cy={props.cy} r={3.5} fill={cur} stroke={palette.chart.surface} strokeWidth={1.5} />
              : <g key={props.index} />)}
            activeDot={dot(palette.chart.surface)} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}


/** Projection sur 12 mois : activité actuelle maintenue (ligne) et scénario simulé (aire), gain cumulé en infobulle. */
export function ProjectionChart({ serie, height = 240 }) {
  const { t } = useLang()
  const { axis, yAxis, palette } = useAxes()
  const { current: cur, previous: prev } = palette.series
  const data = serie.map((p) => ({ ...p, label: monthShort(p.mois) }))
  return (
    <>
      <Legend items={[
        { label: t('sim.projScenario'), color: cur, type: 'line' },
        { label: t('sim.projCurrent'), color: prev, type: 'line' },
      ]} />
      <div className="chart-box">
        <ResponsiveContainer width="100%" height={height}>
          <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={palette.chart.grid} />
            <XAxis dataKey="label" interval={0} {...axis} tick={{ ...axis.tick, fontSize: 11 }} />
            <YAxis {...yAxis} />
            <Tooltip cursor={{ stroke: palette.chart.axis }} content={<Tip
              title={(p) => p.libelle}
              rows={[
                { name: t('sim.projScenario'), color: cur, value: (p) => p.simule },
                { name: t('sim.projCurrent'), color: prev, value: (p) => p.actuel },
                { name: t('sim.projCumul'), color: palette.chart.axis, value: (p) => p.gain_cumule },
              ]} />} />
            <Area type="monotone" dataKey="simule" stroke={cur} strokeWidth={2} fill={cur} fillOpacity={0.12} dot={false}
              activeDot={dot(palette.chart.surface)} isAnimationActive={false} />
            <Line type="monotone" dataKey="actuel" stroke={prev} strokeWidth={1.5} strokeDasharray="5 4" dot={false}
              activeDot={dot(palette.chart.surface)} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

/** Score de crédit à la fin de chaque mois (0 à 100), avec le seuil d'accord à 50. Point creux : score provisoire. */
export function CreditHistoryChart({ points, height = 210 }) {
  const { t } = useLang()
  const { axis, palette } = useAxes()
  const cur = palette.series.current
  const data = points.map((p) => ({ ...p, label: monthShort(p.date.slice(0, 7)) }))
  return (
    <>
      <Legend items={[
        { label: t('cr.score'), color: cur, type: 'line' },
        { label: t('cr.threshold'), color: palette.chart.tick, type: 'line', opacity: 0.6 },
      ]} />
      <div className="chart-box" role="img" aria-label={t('cr.historyAria', { list: data.map((p) => `${p.label} ${p.score}`).join(', ') })}>
        <ResponsiveContainer width="100%" height={height}>
          <LineChart data={data} margin={{ top: 10, right: 22, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={palette.chart.grid} />
            <XAxis dataKey="label" interval={0} padding={{ left: 12, right: 12 }} {...axis} />
            <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} {...axis} axisLine={false} width={34} />
            <ReferenceLine y={50} stroke={palette.chart.tick} strokeDasharray="4 4" strokeOpacity={0.6} />
            <Tooltip cursor={{ stroke: palette.chart.axis }} content={<Tip
              title={(p) => dateLong(p.date)}
              rows={[{ name: t('cr.score'), color: cur, value: (p) => p.score, format: (v) => `${num(v)} / 100`,
                note: (p) => (p.provisoire ? t('cr.provisional') : null) }]} />} />
            <Line type="monotone" dataKey="score" stroke={cur} strokeWidth={2} isAnimationActive={false}
              dot={(props) => (
                <circle key={props.index} cx={props.cx} cy={props.cy} r={4.5} strokeWidth={2}
                  stroke={cur} fill={props.payload.provisoire ? palette.chart.surface : cur} />
              )}
              activeDot={dot(palette.chart.surface)} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}


/** Vue globale : encaissé de chaque mois, une colonne par activité (couleur fixe par activité). */
export function ActivityMonthChart({ months, series, height = 260 }) {
  const { t } = useLang()
  const { axis, yAxis, palette } = useAxes()
  const data = months.map((m) => ({ label: monthShort(m.periode.slice(0, 7)), partiel: m.partiel, ...m.valeurs }))
  return (
    <>
      <Legend items={series.map((x) => ({ label: x.name, color: x.color }))} />
      <div className="chart-box">
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barGap={2} barCategoryGap="22%">
            <CartesianGrid vertical={false} stroke={palette.chart.grid} />
            <XAxis dataKey="label" {...axis} interval={0} />
            <YAxis {...yAxis} />
            <Tooltip cursor={{ fill: palette.chart.cursor }} content={<Tip
              title={(p) => (p.partiel ? `${p.label} · ${t('gv.partial')}` : p.label)}
              rows={series.map((x) => ({ name: x.name, color: x.color, value: (p) => p[x.id] ?? null }))} />} />
            {series.map((x) => (
              <Bar key={x.id} dataKey={x.id} name={x.name} fill={x.color} radius={[4, 4, 0, 0]} maxBarSize={22} isAnimationActive={false} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </>
  )
}

const signed = (n, d = 0) => { const r = Number(n.toFixed(d)); return `${r > 0 ? '+' : r < 0 ? '−' : ''}${num(Math.abs(r), d)}` }
const KM_FORMAT = {
  ca_mensuel_rel: (v) => `×${num(Math.exp(v), Math.exp(v) < 1 ? 2 : 0)}`,
  jours_actifs_rel: (v) => signed(v * 30),
  taux_rejet_rel: (v) => signed(v * 100),
}
// graduations lisibles : multiples de la médiane (échelle logarithmique), jours par mois, points de rejet
const KM_TICKS = {
  ca_mensuel_rel: [0.1, 0.25, 0.5, 1, 2, 4, 8].map(Math.log),
  jours_actifs_rel: [-25, -20, -15, -10, -5, 0, 5, 10, 15].map((d) => d / 30),
  taux_rejet_rel: [-20, -10, 0, 10, 20, 30, 40, 50].map((p) => p / 100),
}
const KM_INDEX = { ca_mensuel_rel: 0, jours_actifs_rel: 1, taux_rejet_rel: 2 }

/** Étiquette « crédit accordé » : les 300 commerces de référence selon deux des trois critères K-Means,
 *  colorés selon leur étiquette (1 ou 0), les deux centres de groupe et le point du commerçant. */
export function SegmentationScatter({ seg, you, x = 'ca_mensuel_rel', y = 'taux_rejet_rel', height = 300 }) {
  const { t } = useLang()
  const { axis, palette } = useAxes()
  const { theme } = useTheme()
  const ok = theme === 'dark' ? '#3987e5' : '#2a78d6'
  const ko = theme === 'dark' ? '#d95926' : '#eb6834'
  const pts = (label) => seg.points.filter((p) => p[3] === label).map((p) => ({ x: p[KM_INDEX[x]], y: p[KM_INDEX[y]] }))
  const centers = [
    { x: seg.centre_sain[x], y: seg.centre_sain[y], label: t('calc.seg.centerOk') },
    { x: seg.centre_fragile[x], y: seg.centre_fragile[y], label: t('calc.seg.centerKo') },
  ]
  const me = you ? [{ x: you.valeurs[x], y: you.valeurs[y] }] : []
  const all = [...seg.points.map((p) => p[KM_INDEX[x]]), ...me.map((p) => p.x)]
  const allY = [...seg.points.map((p) => p[KM_INDEX[y]]), ...me.map((p) => p.y)]
  const q = (arr, a) => { const s2 = [...arr].sort((m, n) => m - n); return s2[Math.min(s2.length - 1, Math.max(0, Math.round(a * (s2.length - 1))))] }
  // bornes robustes (quelques valeurs extrêmes ne doivent pas écraser le nuage), arrondies aux graduations
  const dom = (arr, mine, key) => {
    const lo = Math.min(q(arr, 0.01), ...(mine ?? []))
    const hi = Math.max(q(arr, 0.99), ...(mine ?? []))
    const ticks = KM_TICKS[key]
    const a = [...ticks].reverse().find((v) => v <= lo) ?? lo
    const b = ticks.find((v) => v >= hi) ?? hi
    return { domain: [a, b], ticks: ticks.filter((v) => v >= a - 1e-9 && v <= b + 1e-9) }
  }
  const dx = dom(all, me.map((p) => p.x), x)
  const dy = dom(allY, me.map((p) => p.y), y)
  const fx = KM_FORMAT[x]
  const fy = KM_FORMAT[y]
  const unit = (k) => t(`calc.seg.unit.${k}`)
  return (
    <>
      <Legend items={[
        { label: t('calc.seg.l1'), color: ok, type: 'dot' },
        { label: t('calc.seg.l0'), color: ko, type: 'dot' },
        { label: t('calc.seg.center'), color: palette.chart.ink2, type: 'dot' },
        ...(you ? [{ label: t('calc.seg.you'), color: palette.gold, type: 'dot' }] : []),
      ]} />
      <p className="km-axis km-axis-y">{t(`calc.seg.axis.${y}`)} ({unit(y)})</p>
      <div className="chart-box" role="img" aria-label={t('calc.seg.aria', { x: t(`calc.seg.axis.${x}`), y: t(`calc.seg.axis.${y}`), n: seg.commercants })}>
        <ResponsiveContainer width="100%" height={height}>
          <ScatterChart margin={{ top: 10, right: 14, bottom: 4, left: 4 }}>
            <CartesianGrid stroke={palette.chart.grid} />
            <XAxis type="number" dataKey="x" domain={dx.domain} ticks={dx.ticks} tickFormatter={fx} {...axis} allowDataOverflow />
            <YAxis type="number" dataKey="y" domain={dy.domain} ticks={dy.ticks} tickFormatter={fy} {...axis} width={44} allowDataOverflow />
            <ZAxis range={[36, 36]} />
            <Tooltip cursor={false} content={({ active, payload }) => {
              if (!active || !payload?.length) return null
              const p = payload[0].payload
              return (
                <div className="chart-tooltip" dir="auto">
                  {p.label && <div className="t">{p.label}</div>}
                  <div className="row"><strong>{fx(p.x)}</strong><span>{t(`calc.seg.axis.${x}`)}</span></div>
                  <div className="row"><strong>{fy(p.y)}</strong><span>{t(`calc.seg.axis.${y}`)}</span></div>
                </div>
              )
            }} />
            <Scatter data={pts(0)} fill={ko} fillOpacity={0.55} isAnimationActive={false} />
            <Scatter data={pts(1)} fill={ok} fillOpacity={0.55} isAnimationActive={false} />
            <Scatter data={centers} isAnimationActive={false}
              shape={(props) => <path d={`M${props.cx - 7},${props.cy}h14M${props.cx},${props.cy - 7}v14`} stroke={palette.chart.ink2} strokeWidth={3} strokeLinecap="round" />} />
            {you && (
              <Scatter data={me.map((p) => ({ ...p, label: t('calc.seg.you') }))} isAnimationActive={false}
                shape={(props) => (
                  <g>
                    <circle cx={props.cx} cy={props.cy} r={12} fill={palette.gold} fillOpacity={0.25} />
                    <circle cx={props.cx} cy={props.cy} r={7} fill={palette.gold} stroke={palette.chart.ink} strokeWidth={2} />
                    <text x={props.cx + 15} y={props.cy + 4} fontSize={13} fontWeight={800} fill={palette.chart.ink}
                      stroke={palette.chart.surface} strokeWidth={4} paintOrder="stroke">{t('calc.seg.you')}</text>
                  </g>
                )} />
            )}
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="km-axis km-axis-x">{t(`calc.seg.axis.${x}`)} ({unit(x)})</p>
    </>
  )
}
