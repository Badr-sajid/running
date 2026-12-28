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
const FEELING_WORDS = { easy: 'facile', normal: 'normal', hard: 'dur' } as const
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
    <li className="bloc-row">
      <span className="bloc-row__name">
        {BLOCK_NAMES[block.kind] ?? block.kind} {block.index + 1}
        <small>
          cible <Spoken said={target(block)} />
          {block.basis === 'raw' && ' · allure brute'}
        </small>
        {block.drift && <small>Dérive cardiaque normale en fin de sortie longue : hors du verdict.</small>}
      </span>
      <span className="bloc-row__target">
        {got && (
          <strong>
            <Spoken said={got} />
          </strong>
        )}
        <span className={`verdict verdict--${block.verdict}`}>
          {verdict.icon && <span aria-hidden="true">{verdict.icon} </span>}
          {verdict.word}
        </span>
      </span>
    </li>
  )
}

type Props = { runId: string; purpose?: string; sensations?: string }

// The run of a Séance réalisée (stories 4.4 to 4.6), after the Ressenti only, in the
// order of the key mockup: state of the day, avis, data, graph, Bloc by Bloc, notes.
export default function RunResult({ runId, purpose, sensations }: Props) {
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
      <div className="chips-row">
        <span className="badge">
          <span aria-hidden="true">{FEELING_ICONS[r.state.feeling]} </span>
          {FEELING_WORDS[r.state.feeling]}
        </span>
        {!r.race && r.respected !== null && r.respected !== undefined && (
          <span className={`badge ${r.respected ? 'badge--ok' : 'badge--ko'}`}>
            {r.respected ? '✓ réalisée · respectée' : '✗ réalisée · non respectée'}
          </span>
        )}
        {!r.race && r.score_pct !== null && <span className="badge">Conformité {r.score_pct} %</span>}
      </div>
      {!r.race && (
        <p className="expected-feel">
          <b>État du jour</b> — <span>{r.state.label}</span>
        </p>
      )}
      <FeedbackPanel runId={runId} />
      {main && (
        <section className="section" aria-labelledby="your-data">
          <h2 id="your-data" className="section-label">
            Tes données
          </h2>
          <div>
            <p className="figure-main__value">
              <Spoken said={value(main)} />
            </p>
            <p className="body-sm">
              {FIGURE_NAMES[main.kind]}
              {main.kind === 'chrono' && main.low !== null && (
                <>
                  {' · visé '}
                  <Spoken said={raceTime(main.low)} />
                </>
              )}
              {main.kind === 'pace_vs_target' && main.low !== null && main.high !== null && (
                <>
                  {' · cible '}
                  <Spoken said={target({ basis: 'gap', low: main.low, high: main.high } as Block)} />
                </>
              )}
            </p>
          </div>
          <ul className="metric-tiles">
            {secondary.map((f) => (
              <li key={f.kind} className="metric-tile">
                <span>
                  {FIGURE_NAMES[f.kind]}
                  {TRENDS.has(f.kind) && <span className="tag"> · tendance</span>}
                </span>
                <strong>
                  <Spoken said={value(f)} />
                </strong>
              </li>
            ))}
          </ul>
        </section>
      )}
      <RunChart chart={r.chart} />
      {main && (
        <a className="button-text button-text--start" href={r.intervals_url} target="_blank" rel="noreferrer">
          Voir dans intervals.icu
        </a>
      )}
      {!r.race && (
        <section className="section" aria-labelledby="compliance">
          <h2 id="compliance" className="section-label">
            Bloc par Bloc
          </h2>
          {(purpose || sensations) && (
            <p className="expected-feel">
              {purpose} {sensations && <b>Sensations</b>} {sensations && `— ${sensations}`}
            </p>
          )}
          <p className="body-sm">
            {r.temperature_c !== null ? `${r.temperature_c.toLocaleString('fr-FR')} °C pendant la course` : 'Température non disponible'}
            {r.raw_pace && ' · jugé sur l’allure brute : pas d’allure ajustée à la pente.'}
          </p>
          {r.global_reason ? (
            <p className="banner">{r.global_reason}</p>
          ) : (
            <ol className="bloc-card">
              {r.blocks.map((b) => (
                <BlockRow key={b.index} block={b} />
              ))}
            </ol>
          )}
        </section>
      )}
      <RunNote runId={runId} />
    </>
  )
}
