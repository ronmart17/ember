import { Bar } from '@/components/common/Bar'
import { ErrorState } from '@/components/common/ErrorState'
import { Segmented } from '@/components/common/Segmented'
import { SketchLines } from '@/components/ui/skeleton'
import { formatDate, percent, plural } from '@/lib/format'
import { useBacktest, useDataInfo, useModelQuality } from '@/lib/queries'
import published from '@/lib/published-results.json'
import { LOW_SAMPLE } from '@/lib/scouting'
import type { BacktestResponse, DataInfo, Method, PredictionMode } from '@/lib/types'
import { type ReactNode, useState } from 'react'
import { Calibration } from './Calibration'
import { PatchWeight } from './PatchWeight'

const MODES: { value: PredictionMode; label: string; knows: string }[] = [
  { value: 'in_draft', label: 'During the draft', knows: 'Burned champions, and every pick and ban made before this one' },
  { value: 'series_aware', label: 'Before the draft', knows: 'Champions burned earlier in the series' },
  { value: 'naive', label: 'Ignoring Fearless', knows: 'Nothing about the series, so it can name burned champions' },
]
const METHODS: { value: Method; label: string }[] = [
  { value: 'ember', label: 'Ember' },
  { value: 'player_most_played', label: "Player's most-played champions" },
  { value: 'global_popularity', label: 'Most popular champions overall' },
]
const GAMES_PER_LOW_SAMPLE = LOW_SAMPLE * 10
const n = (value: number) => value.toLocaleString('en-US')

export function Credibility() {
  const { data: quality, isError, error, refetch } = useModelQuality()
  const { data: info } = useDataInfo()
  const backtest = useBacktest(quality?.available === true)

  return (
    <div className="max-w-4xl">
      <h1 className="text-[40px] leading-[48px] font-extrabold">Model credibility</h1>
      <p className="mt-1 text-base text-soft">
        {info?.source === 'synthetic'
          ? 'The demo teams are fictional, so Ember cannot be right or wrong about them. It was tested on real matches instead.'
          : 'How often Ember was right on real series it had not seen.'}
      </p>
      <div className="mt-7 space-y-12">
        {isError ? (
          <ErrorState title="Accuracy could not be loaded" error={error} onRetry={() => refetch()} />
        ) : backtest.isError ? (
          <ErrorState title="Backtest results could not be loaded" error={backtest.error} onRetry={() => backtest.refetch()} />
        ) : quality && !quality.available ? (
          <Reference demo={info?.source === 'synthetic'} />
        ) : backtest.data ? (
          <Results data={backtest.data} />
        ) : (
          <SketchLines rows={16} />
        )}
        {quality?.available && <PatchWeight />}
        {info && <Coverage info={info} />}
        <Limitations />
      </div>
    </div>
  )
}

interface HitRate {
  ember: number
  baseline: number
  n: number
  series: number
  /** YYYY-MM-DD, or a full timestamp */
  since: string
}

/** The published figures, for when this computer has none of its own. */
function Reference({ demo }: { demo: boolean }) {
  return (
    <div className="space-y-3">
      <p className="text-base">
        <strong className="font-semibold">Measured on GRID data</strong>, see{' '}
        <a
          href="https://github.com/ronmart17/ember/blob/main/docs/METHODOLOGY.md"
          target="_blank"
          rel="noreferrer"
          className="text-ballpoint underline underline-offset-2"
        >
          docs/METHODOLOGY.md
        </a>
        . {demo ? 'These figures are not about the demo teams.' : 'Not measured on this computer yet.'}
      </p>
      <Headline all={published.all} later={published.later} />
      {!demo && <p className="text-soft">To measure it here, run “python -m ember_model --backtest” and start Ember again.</p>}
    </div>
  )
}

function Headline({ all, later }: { all: HitRate; later: HitRate | null | undefined }) {
  return (
    <section aria-labelledby="headline" className="grid grid-cols-[3fr_2fr] border-y border-graphite">
      <div className="py-4 pr-8">
        <h2 id="headline" className="text-xl leading-7">
          The real pick was in Ember's top 5
        </h2>
        <p className="name mt-1 text-[72px] leading-[72px] font-extrabold">{percent(all.ember, 1)}</p>
        <p className="mt-2 text-base">
          The baseline, each player's most-played champions, gets <strong>{percent(all.baseline, 1)}</strong>.
        </p>
        <p className="mt-1 text-soft">
          During the draft, n={n(all.n)} picks from {all.series} series since {formatDate(all.since)}. Always predicted from
          earlier games only.
        </p>
      </div>
      {later && (
        <div className="border-l border-rule-strong py-4 pl-8">
          <h3 className="text-base leading-7">Same measure, only the latest series</h3>
          <p className="name mt-1 text-4xl leading-10">{percent(later.ember, 1)}</p>
          <p className="mt-2">
            Baseline <strong>{percent(later.baseline, 1)}</strong>.
          </p>
          <p className="mt-1 text-soft">
            A part of the figure on the left: n={n(later.n)} picks from {later.series} series since {formatDate(later.since)}.
            The model's settings were chosen on games before that date, so these are the cleanest test.
          </p>
        </div>
      )}
    </section>
  )
}

function Results({ data }: { data: BacktestResponse }) {
  const [mode, setMode] = useState<PredictionMode>('in_draft')
  const { results, start_date, total_series, after_tuning: later } = data.walk_forward
  const ember = results.ember__in_draft
  const baseline = results.player_most_played__in_draft
  const byGame = results[`ember__${mode}`].by_game_number
  const baselineByGame = results[`player_most_played__${mode}`].by_game_number

  return (
    <>
      <Headline
        all={{
          ember: ember.overall.top5,
          baseline: baseline.overall.top5,
          n: ember.overall.n,
          series: total_series ?? 0,
          since: start_date ?? '',
        }}
        later={
          later && {
            ember: later.results.ember__in_draft.overall.top5,
            baseline: later.results.player_most_played__in_draft.overall.top5,
            n: later.results.ember__in_draft.overall.n,
            series: later.series,
            since: later.since,
          }
        }
      />

      <section aria-labelledby="modes">
        <h2 id="modes" className="text-2xl leading-8">
          What the model is allowed to know
        </h2>
        <p className="text-soft">Every method gets the same information, so the comparison is like for like.</p>
        <table className="mt-3 w-full table-fixed">
          <thead>
            <tr className="h-8 border-b-2 border-graphite">
              <th className="w-[31%]">Method</th>
              <th>Top-5 hit rate</th>
              <th className="w-16"><span className="sr-only">Rate</span></th>
              <th className="w-32 text-right">95% interval</th>
              <th className="w-16 text-right">Top 3</th>
              <th className="w-16 text-right">Top 1</th>
              <th className="w-20 text-right">Log loss</th>
            </tr>
          </thead>
          {MODES.map((m) => (
            <tbody key={m.value} className="border-b border-graphite">
              <tr>
                <th scope="rowgroup" colSpan={7} className="pt-2 pb-1">
                  <span className="name text-base text-graphite">{m.label}</span>
                  <span className="ml-2 font-normal">{m.knows}</span>
                </th>
              </tr>
              {METHODS.map(({ value, label }) => {
                const { overall, ci_95: ci } = results[`${value}__${m.value}`]
                return (
                  <tr key={value} className="h-7 border-t border-rule">
                    <td className={value === 'ember' ? 'font-semibold' : undefined}>{label}</td>
                    <td>
                      <Bar value={overall.top5} kind="count" side={value === 'ember' ? 'our' : 'opponent'} />
                    </td>
                    <td className="text-right font-semibold">{percent(overall.top5, 1)}</td>
                    <td className="text-right text-soft">
                      {percent(ci.top5[0], 1)} to {percent(ci.top5[1], 1)}
                    </td>
                    <td className="text-right">{percent(overall.top3, 1)}</td>
                    <td className="text-right">{percent(overall.top1, 1)}</td>
                    <td className="text-right">{overall.log_loss.toFixed(2)}</td>
                  </tr>
                )
              })}
            </tbody>
          ))}
        </table>
        <p className="mt-2 text-soft">
          n={n(ember.overall.n)} picks in every row. Log loss punishes confident mistakes, so lower is better. Fitted once on
          games before {formatDate(data.holdout.split_date ?? '')} and never updated, Ember gets{' '}
          {percent(data.holdout.results.ember__in_draft.overall.top5, 1)} during the draft (baseline{' '}
          {percent(data.holdout.results.player_most_played__in_draft.overall.top5, 1)}, n=
          {n(data.holdout.results.ember__in_draft.overall.n)}): keep the data fresh.
        </p>
      </section>

      <div className="space-y-8">
        <div className="flex items-center gap-4 border-t border-rule-strong pt-4">
          <span>Show the next two for</span>
          <Segmented size="sm" label="Prediction moment" value={mode} options={MODES} onChange={setMode} />
        </div>
        <section aria-labelledby="by-game">
          <h2 id="by-game" className="text-2xl leading-8">
            By game of the series
          </h2>
          <table className="mt-2 w-full table-fixed">
            <thead>
              <tr className="h-8 border-b-2 border-graphite">
                <th className="w-24">Game</th>
                <th>Ember, top 5</th>
                <th className="w-16"><span className="sr-only">Rate</span></th>
                <th className="pl-6">
                  Most-played baseline, top 5
                </th>
                <th className="w-16"><span className="sr-only">Rate</span></th>
                <th className="w-32 text-right">Picks</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(byGame).map(([game, m]) => (
                <tr key={game} className="h-7 border-b border-rule">
                  <td>Game {game}</td>
                  <td>
                    <Bar value={m.top5} kind="count" side="our" />
                  </td>
                  <td className="text-right font-semibold">{percent(m.top5, 1)}</td>
                  <td className="pl-6">
                    <Bar value={baselineByGame[game].top5} kind="count" />
                  </td>
                  <td className="text-right">{percent(baselineByGame[game].top5, 1)}</td>
                  <td className="text-right text-soft">
                    n={n(m.n)}
                    {m.n < GAMES_PER_LOW_SAMPLE && ', low sample'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <Calibration bins={results[`ember__${mode}`].calibration} />
      </div>
    </>
  )
}

function Coverage({ info }: { info: DataInfo }) {
  const rows: [string, ReactNode][] = [
    ['Source', info.source === 'grid' ? 'Match data by GRID' : 'Demo data, fictional teams and players'],
    ['Dates', `${formatDate(info.first_game)} to ${formatDate(info.last_game)}`],
    ['Latest patch', info.latest_patch],
    ['Games', `${n(info.total_games)} in ${n(info.total_series)} series`],
    ['Teams and players', `${plural(info.total_teams, 'team')}, ${plural(info.total_players, 'player')}`],
    ['Picks and bans', n(info.total_draft_actions)],
    ...(info.source === 'grid'
      ? ([
          ['Leagues', 'LCK, LEC, LCS, LTA North and LTA South'],
          ['Not covered', 'LPL, MSI, Worlds, scrims and solo queue'],
        ] as [string, ReactNode][])
      : []),
  ]
  return (
    <section aria-labelledby="coverage">
      <h2 id="coverage" className="text-2xl leading-8">
        Data coverage
      </h2>
      <table className="mt-2 w-full">
        <tbody className="border-t-2 border-graphite">
          {rows.map(([label, value]) => (
            <tr key={label} className="h-7 border-b border-rule">
              <th scope="row" className="w-48">
                {label}
              </th>
              <td>{value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

const LIMITS = [
  ['Settings were chosen on part of the test.', 'How fast old games fade was tuned on games before Mar 1, 2026, and the main test starts earlier. That is why the later series are shown apart.'],
  ['During the draft, we assume you know who is picking.', 'In a real draft a team can hide which player a flexible champion is for.'],
  ['The simulator is not the backtest.', 'Accuracy is measured one pick at a time. Whole simulated series, and the burn, save and ban plan, have not been checked against real ones.'],
  ['Nobody adapts in the simulation.', 'Both teams keep their habits. A coach who changes plan after game 1 is not modelled, and synergies and counters are not either.'],
  ['Ember does not predict winners.', 'Every remaining game is simulated as if it will be played.'],
  ['Small samples stay small.', 'New players and late games have few picks behind them, and lean on what others in the role play.'],
  ['Scrims are your input.', 'What a scrim is worth is a guess. There are no real scrims to test it on, so no figure on this page includes them.'],
  ['Patch changes are your input.', 'The size of a marked buff or nerf is a modest guess, not a measurement.'],
]

function Limitations() {
  return (
    <section aria-labelledby="limits">
      <h2 id="limits" className="text-2xl leading-8">
        Limitations
      </h2>
      <ul className="mt-2 border-t-2 border-graphite">
        {LIMITS.map(([title, text]) => (
          <li key={title} className="border-b border-rule py-2">
            <strong className="font-semibold">{title}</strong> {text}
          </li>
        ))}
      </ul>
    </section>
  )
}
