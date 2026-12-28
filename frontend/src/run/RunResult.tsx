import type { RunDetailOut } from '../api'
import { readRun } from '../data/feelings'
import { useResource } from '../data/useResource'
import { bpm, km, pace, raceTime, type Said } from '../format'
import { BLOCK_NAMES } from '../plan/names'
import Spoken from '../ui/Spoken'
import FeedbackPanel from './FeedbackPanel'
import RunChart from './RunChart'
import RunNote from './RunNote'

type Block = RunDetailOut['blocks'][number]
type Figure = RunDetailOut['figures'][number]

// A verdict is a word, with an icon when the Bloc was judged (UX-DR33): never a
// colour alone.
const VERDICTS: Record<Block['verdict'], { icon: string; word: string }> = {
  respected: { icon: '✓', word: 'respecté' },
  off_target: { icon: '✗', word: 'hors cible' },
  not_judged: { icon: '', word: 'non jugé' },
}
const FEELING_ICONS = { easy: '😌', normal: '😐', hard: '🥵' } as const
const FIGURE_NAMES: Record<Figure['kind'], string> = {
  pace_vs_target: 'Allure des Blocs rapides',
  time_in_zone: 'Temps dans la zone',
  distance: 'Distance',
  average_pace: 'Allure moyenne',
  average_hr: 'FC moyenne',
  hr_at_pace: 'FC à allure comparable',
  decoupling: 'Découplage allure / FC',
  chrono: 'Chrono à ta montre',
}
// Trends of fond (story 4.18): shown with their word, never judged.
const TRENDS: ReadonlySet<Figure['kind']> = new Set(['hr_at_pace', 'decoupling'])

function measured(block: Block): Said | null {
  if (block.measured === null) return null
  if (block.basis === 'hr') return { text: `${block.measured} % du temps dans la zone`, spoken: `${block.measured} pour cent du temps dans la zone` }
  return pace(block.measured)
}

function target(block: Block): Said {
  if (block.basis === 'hr') return { text: `${block.low || '…'}–${block.high} bpm`, spoken: `${block.low} à ${block.high} battements par minute` }
  const fast = pace(block.low)
  const slow = pace(block.high)
  return { text: `${fast.text.replace(' /km', '')}–${slow.text}`, spoken: `${fast.spoken} à ${slow.spoken}` }
}

function value(figure: Figure): Said {
  switch (figure.kind) {
    case 'distance':
      return { text: km(figure.value), spoken: km(figure.value) }
    case 'average_hr':
      return bpm(figure.value)
    case 'time_in_zone':
    case 'decoupling':
      return { text: `${figure.value} %`, spoken: `${figure.value} pour cent` }
    case 'chrono':
      return raceTime(figure.value)
    case 'hr_at_pace':
      return figure.low !== null
        ? {
            text: `${figure.value} bpm (${figure.low} avant)`,
            spoken: `${figure.value} battements par minute, contre ${figure.low} les semaines d’avant`,
          }
        : bpm(figure.value)
    default:
      return pace(figure.value)
  }
}

function BlockRow({ block }: { block: Block }) {
  const verdict = VERDICTS[block.verdict]
  const got = measured(block)
  return (
    <li className="block-step">
      <span className="list-row__label">
        {BLOCK_NAMES[block.kind] ?? block.kind} {block.index + 1}
      </span>
      <span className="list-row__sub">
        <span className={`verdict verdict--${block.verdict}`}>
          {verdict.icon && <span aria-hidden="true">{verdict.icon} </span>}
          {verdict.word}
        </span>
        {got && (
          <>
            {' · '}
            <Spoken said={got} />
          </>
        )}
        {' · cible '}
        <Spoken said={target(block)} />
        {block.basis === 'raw' && ' · allure brute'}
        {block.drift && ' · dérive cardiaque normale en fin de sortie longue'}
      </span>
    </li>
  )
}

// The run of a Séance réalisée (stories 4.4 to 4.6): after the Ressenti only.
export default function RunResult({ runId }: { runId: string }) {
  const run = useResource(`run:${runId}`, () => readRun(runId))
  if (!run.data) return null
  const r = run.data.run
  if (!r)
    return (
      <>
        <section className="section">
          <p className="meta">Donne d’abord ton Ressenti : tes chiffres s’affichent ensuite.</p>
        </section>
        <RunNote runId={runId} />
      </>
    )
  const [main, ...secondary] = r.figures
  return (
    <>
      {!r.race && (
        <section className="section" aria-labelledby="state-of-day">
          <h2 id="state-of-day" className="section-label">
            État du jour
          </h2>
          <p className="body state-of-day">
            <span aria-hidden="true">{FEELING_ICONS[r.state.feeling]} </span>
            {r.state.label}
          </p>
        </section>
      )}
      <FeedbackPanel runId={runId} />
      {!r.race && (
      <section className="section" aria-labelledby="compliance">
        <h2 id="compliance" className="section-label">
          Bloc par Bloc
        </h2>
        {r.global_reason ? (
          <p className="body">{r.global_reason}</p>
        ) : (
          <>
            {r.score_pct !== null && (
              <p className="body">
                {r.respected ? 'Séance respectée' : 'Séance non respectée'} · {r.score_pct} % des Blocs jugés
              </p>
            )}
            <ol className="list">
              {r.blocks.map((b) => (
                <BlockRow key={b.index} block={b} />
              ))}
            </ol>
          </>
        )}
        <p className="meta">
          {r.temperature_c !== null ? `${r.temperature_c.toLocaleString('fr-FR')} °C` : 'Température non disponible'}
          {r.raw_pace && ' · jugé sur l’allure brute, sans correction du dénivelé'}
        </p>
      </section>
      )}
      <RunChart chart={r.chart} />
      {main && (
        <section className="section" aria-labelledby="your-data">
          <h2 id="your-data" className="section-label">
            Tes données
          </h2>
          <p className="figure-main">
            <span className="list-row__sub">{FIGURE_NAMES[main.kind]}</span>
            <span className="figure-main__value">
              <Spoken said={value(main)} />
            </span>
            {main.kind === 'chrono' && main.low !== null && (
              <span className="list-row__sub">
                {' visé '}
                <Spoken said={raceTime(main.low)} />
              </span>
            )}
            {main.kind === 'pace_vs_target' && main.low !== null && main.high !== null && (
              <span className="list-row__sub">
                {' cible '}
                <Spoken said={target({ basis: 'gap', low: main.low, high: main.high } as Block)} />
              </span>
            )}
          </p>
          <ul className="list">
            {secondary.map((f) => (
              <li key={f.kind} className="list-row">
                <span className="list-row__label">
                  {FIGURE_NAMES[f.kind]}
                  {TRENDS.has(f.kind) && <span className="tag"> · tendance</span>}
                </span>
                <span className="list-row__sub">
                  <Spoken said={value(f)} />
                </span>
              </li>
            ))}
          </ul>
          <a className="run-link" href={r.intervals_url} target="_blank" rel="noreferrer">
            Voir dans intervals.icu
          </a>
        </section>
      )}
      <RunNote runId={runId} />
    </>
  )
}
