import type { RunDetailOut } from '../api'
import { pace } from '../format'

type Chart = RunDetailOut['chart']
type Point = Chart['points'][number]

const W = 320
const H = 140
const PAD = { left: 40, right: 8, top: 8, bottom: 20 }

const paceText = (s: number) => pace(s).text.replace(' /km', '')

function scale(min: number, max: number, from: number, to: number) {
  const span = max - min || 1
  return (v: number) => from + ((v - min) / span) * (to - from)
}

// One series, one axis (never two scales on one graph): a long run stacks two.
function Line({
  points,
  value,
  label,
  format,
  band,
  invert,
}: {
  points: Point[]
  value: (p: Point) => number | null
  label: string
  format: (v: number) => string
  band?: { low: number; high: number }
  invert?: boolean // pace: faster is higher on the graph
}) {
  const values = points.map(value).filter((v): v is number => v !== null)
  if (values.length < 2) return <p className="meta">{label} : données insuffisantes.</p>
  let min = Math.min(...values, ...(band ? [band.low || band.high, band.high] : []))
  let max = Math.max(...values, ...(band ? [band.high] : []))
  if (min === max) {
    min -= 1
    max += 1
  }
  const y = invert ? scale(min, max, PAD.top, H - PAD.bottom) : scale(min, max, H - PAD.bottom, PAD.top)
  const t0 = points[0].t_s
  const t1 = points[points.length - 1].t_s
  const x = scale(t0, t1, PAD.left, W - PAD.right)
  // A hole where a minute has no value: the line breaks rather than inventing it.
  let d = ''
  let pen = false
  for (const p of points) {
    const v = value(p)
    if (v === null) {
      pen = false
      continue
    }
    d += `${pen ? 'L' : 'M'}${x(p.t_s).toFixed(1)},${y(v).toFixed(1)} `
    pen = true
  }
  const summary =
    `${label} de ${format(Math.min(...values))} à ${format(Math.max(...values))}` +
    (band ? `, zone ${band.low ? format(band.low) : '…'} à ${format(band.high)}` : '') +
    `, sur ${Math.round((t1 - t0) / 60)} minutes.`
  return (
    <figure className="run-chart">
      <figcaption className="section-label">{label}</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={summary}>
        {band && (
          <rect
            className="run-chart__band"
            x={PAD.left}
            width={W - PAD.left - PAD.right}
            y={Math.min(y(band.low || min), y(band.high))}
            height={Math.abs(y(band.high) - y(band.low || min))}
          />
        )}
        <line className="run-chart__axis" x1={PAD.left} x2={W - PAD.right} y1={H - PAD.bottom} y2={H - PAD.bottom} />
        <text className="run-chart__tick" x={PAD.left - 4} y={y(max) + 4} textAnchor="end">
          {format(max)}
        </text>
        <text className="run-chart__tick" x={PAD.left - 4} y={y(min) + 4} textAnchor="end">
          {format(min)}
        </text>
        <text className="run-chart__tick" x={W - PAD.right} y={H - 4} textAnchor="end">
          {Math.round((t1 - t0) / 60)} min
        </text>
        <path className="run-chart__line" d={d} />
      </svg>
    </figure>
  )
}

function Reps({ chart }: { chart: Chart }) {
  const reps = chart.reps
  const all = reps.flatMap((r) => [r.pace_s_per_km, r.low, r.high])
  const min = Math.min(...all) - 5
  const max = Math.max(...all) + 5
  const y = scale(min, max, PAD.top, H - PAD.bottom) // faster higher
  const step = (W - PAD.left - PAD.right) / reps.length
  const off = reps.filter((r) => r.off_target)
  const summary =
    `Allure de ${reps.length} répétitions, cible ${paceText(reps[0].low)} à ${pace(reps[0].high).text}. ` +
    (off.length
      ? off.map((r) => `Répétition ${r.number} hors cible à ${pace(r.pace_s_per_km).text}.`).join(' ')
      : 'Toutes dans la cible.')
  return (
    <figure className="run-chart">
      <figcaption className="section-label">Allure par répétition</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={summary}>
        {reps.map((r, i) => {
          const cx = PAD.left + step * (i + 0.5)
          return (
            <g key={r.number}>
              <rect
                className="run-chart__band"
                x={cx - step * 0.35}
                width={step * 0.7}
                y={y(r.low)}
                height={Math.max(2, y(r.high) - y(r.low))}
                rx={4}
              />
              <circle className={`run-chart__dot${r.off_target ? ' run-chart__dot--off' : ''}`} cx={cx} cy={y(r.pace_s_per_km)} r={5}>
                <title>{`Répétition ${r.number} : ${pace(r.pace_s_per_km).text}${r.off_target ? ', hors cible' : ''}`}</title>
              </circle>
              {r.off_target && (
                <text className="run-chart__mark" x={cx + 8} y={y(r.pace_s_per_km) + 4}>
                  ✗
                </text>
              )}
              <text className="run-chart__tick" x={cx} y={H - 4} textAnchor="middle">
                {r.number}
              </text>
            </g>
          )
        })}
        <text className="run-chart__tick" x={PAD.left - 4} y={y(max) + 4} textAnchor="end">
          {paceText(max)}
        </text>
        <text className="run-chart__tick" x={PAD.left - 4} y={y(min) + 4} textAnchor="end">
          {paceText(min)}
        </text>
      </svg>
    </figure>
  )
}

// The graph of the run (story 4.17, UX-DR37); VoiceOver reads its summary (UX-DR47).
export default function RunChart({ chart }: { chart: Chart }) {
  if (chart.kind === 'none') return <p className="meta">{chart.message}</p>
  const hr = (p: Point) => p.hr
  const speed = (p: Point) => p.pace_s_per_km
  const bpm = (v: number) => `${v} bpm`
  return (
    <section className="section" aria-labelledby="run-chart">
      <h2 id="run-chart" className="section-label">
        Ta course en graphe
      </h2>
      {chart.kind === 'reps' && <Reps chart={chart} />}
      {(chart.kind === 'hr_pace' || chart.kind === 'hr') && (
        <Line
          points={chart.points}
          value={hr}
          label="Fréquence cardiaque"
          format={bpm}
          band={chart.hr_high !== null ? { low: chart.hr_low ?? 0, high: chart.hr_high } : undefined}
        />
      )}
      {(chart.kind === 'hr_pace' || chart.kind === 'pace') && (
        <Line points={chart.points} value={speed} label="Allure" format={paceText} invert />
      )}
    </section>
  )
}
