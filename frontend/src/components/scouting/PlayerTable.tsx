import { Bar } from '@/components/common/Bar'
import { ChampionIcon } from '@/components/common/ChampionIcon'
import { CrossOut } from '@/components/common/CrossOut'
import { Tip } from '@/components/ui/tooltip'
import { formatDate, percent, plural } from '@/lib/format'
import { COMFORT_GAMES, isSignature, LOW_SAMPLE, whyNote } from '@/lib/scouting'
import type { ChampionStat, LatestSeries, PlayerPool, PlayerPrediction } from '@/lib/types'
import { cn } from '@/lib/utils'
import type { ReactNode } from 'react'
import { LastSeriesMark, RoleName, SignatureMark } from './marks'

const ROWS = 5

interface PlayerTableProps {
  players: PlayerPool[]
  predictions: Map<string, PlayerPrediction>
  latestSeries: LatestSeries | null | undefined
  burned: string[]
}

/** One ruled table for the whole lineup; each player is a five-line block. */
export function PlayerTable({ players, predictions, latestSeries, burned }: PlayerTableProps) {
  // One scale for every bar, so lengths compare across players
  const maxProbability = Math.max(
    0.01,
    ...players.flatMap((p) => predictions.get(p.player_id)?.predictions.map((c) => c.probability) ?? []),
  )
  return (
    <table className="w-full table-fixed">
      <caption className="sr-only">Next game prediction and comfort champions for each player</caption>
      <colgroup>
        <col className="w-[20%]" />
        <col className="w-[18%]" />
        <col className="w-[15%]" />
        <col className="w-[7%]" />
        <col className="w-[3%]" />
        <col />
        <col className="w-[6%]" />
        <col className="w-[6%]" />
        <col className="w-[10%]" />
      </colgroup>
      <thead>
        <tr className="h-8 border-b-2 border-graphite align-bottom [&>th]:pb-1">
          <th>Player</th>
          <th colSpan={2} className="font-semibold text-graphite">
            Next game prediction
          </th>
          <th className="text-right">Chance</th>
          <th aria-hidden />
          <th className="font-semibold text-graphite">Comfort champions</th>
          <th className="text-right">Games</th>
          <th className="text-right">Won</th>
          <th className="text-right">Last played</th>
        </tr>
      </thead>
      {players.map((p) => (
        <PlayerRows
          key={p.player_id}
          player={p}
          prediction={predictions.get(p.player_id)}
          latestSeries={latestSeries}
          burned={burned}
          maxProbability={maxProbability}
        />
      ))}
    </table>
  )
}

interface PlayerRowsProps {
  player: PlayerPool
  prediction: PlayerPrediction | undefined
  latestSeries: LatestSeries | null | undefined
  burned: string[]
  maxProbability: number
}

function PlayerRows({ player, prediction, latestSeries, burned, maxProbability }: PlayerRowsProps) {
  const { player_name: name, comfort_count: comfortCount, unique_champions: unique, total_games: games } = player
  const statOf = new Map(player.champions.map((c) => [c.champion, c]))
  const lastSeriesGame = new Map(prediction?.last_series_picks.map((p) => [p.champion, p.game_number]))
  const comfort = player.champions.filter((c) => c.games >= COMFORT_GAMES)
  const picks = prediction?.predictions ?? []
  const covered = picks.reduce((sum, p) => sum + p.probability, 0)
  const low = games < LOW_SAMPLE
  const top = picks[0]?.champion
  const note = whyNote({
    top,
    stat: top ? statOf.get(top) : undefined,
    playedLastSeries: Boolean(top && lastSeriesGame.has(top)),
    lowSample: low,
    burnedFavourite: comfort[0] && burned.includes(comfort[0].champion) ? comfort[0].champion : undefined,
  })
  const sample = prediction && (
    <p className="text-soft">
      Model sample: {plural(prediction.total_games, 'official game')}, worth {prediction.effective_games} after recency
      weighting.
    </p>
  )

  const history = (champion: string, stat: ChampionStat | undefined): ReactNode => (
    <>
      {stat ? (
        <p>
          {plural(stat.games, 'game')}, {stat.wins} won ({percent(stat.win_rate)}). Last played{' '}
          {formatDate(stat.last_played)}.
        </p>
      ) : (
        <p>No games on it in the selected dates.</p>
      )}
      {lastSeriesGame.has(champion) && latestSeries && (
        <p>
          Played in game {lastSeriesGame.get(champion)} of the last series, vs {latestSeries.opponent_name} on{' '}
          {formatDate(latestSeries.date)}.
        </p>
      )}
    </>
  )
  const marks = (champion: string) => {
    const stat = statOf.get(champion)
    return (
      <>
        {stat && isSignature(stat) && <SignatureMark />}
        {lastSeriesGame.has(champion) && <LastSeriesMark />}
      </>
    )
  }

  return (
    <tbody aria-label={name} className="border-b border-graphite">
      {Array.from({ length: ROWS }, (_, i) => {
        const pick = picks[i]
        const c = comfort[i]
        const isBurned = c !== undefined && burned.includes(c.champion)
        const pickTip = pick && (
          <>
            <p className="font-semibold">
              {percent(pick.probability, 1)} chance that {name} picks {pick.champion}
            </p>
            {sample}
            {history(pick.champion, statOf.get(pick.champion))}
          </>
        )
        const comfortTip = c && (
          <>
            <p className="font-semibold">{c.champion}</p>
            {history(c.champion, c)}
            {isBurned && <p>Burned in this series.</p>}
          </>
        )
        return (
          <tr key={i} className="h-6 [&>td:not([rowspan])]:border-b [&>td:not([rowspan])]:border-rule">
            {i === 0 && (
              <td rowSpan={ROWS + 1} className="py-2 pr-5 align-top">
                <h3 className="truncate text-[22px] leading-6 print:text-[17px]">{name}</h3>
                <p className="mt-0.5 text-soft">
                  <RoleName role={player.role} />, {plural(games, 'game')}
                </p>
                <Tip
                  content={`${plural(comfortCount, 'champion')} with ${COMFORT_GAMES} or more games, out of ${unique} played in ${plural(games, 'game')}`}
                >
                  <p tabIndex={0}>
                    <strong>{comfortCount}</strong> comfort of {unique} played
                  </p>
                </Tip>
                {note && <p className="note mt-1.5">{note}</p>}
              </td>
            )}
            {pick ? (
              <>
                <td>
                  <Tip content={pickTip}>
                    <span tabIndex={0} className="flex items-center gap-2">
                      <ChampionIcon name={pick.champion} />
                      <span className={cn('truncate', i === 0 && 'highlight font-semibold')}>{pick.champion}</span>
                      {marks(pick.champion)}
                    </span>
                  </Tip>
                </td>
                <td className="pl-2">
                  <Bar value={pick.probability / maxProbability} kind="estimate" low={low} />
                </td>
                <td className="text-right font-medium">
                  <Tip content={pickTip}>
                    <span>{percent(pick.probability)}</span>
                  </Tip>
                </td>
              </>
            ) : (
              <td colSpan={3}>{!prediction && <span className="block h-px w-3/4 bg-rule-strong" />}</td>
            )}
            <td className="border-b-0!" />
            {c ? (
              <>
                <td>
                  <Tip content={comfortTip}>
                    <span tabIndex={0} className="flex items-center gap-2">
                      <ChampionIcon name={c.champion} className={cn('transition-[filter]', isBurned && 'opacity-60 grayscale')} />
                      <CrossOut burned={isBurned}>{c.champion}</CrossOut>
                      {marks(c.champion)}
                    </span>
                  </Tip>
                </td>
                {[c.games, percent(c.win_rate), formatDate(c.last_played)].map((value, column) => (
                  <td key={column} className={cn('text-right whitespace-nowrap', column === 2 && 'text-soft')}>
                    <Tip content={comfortTip}>
                      <span>{value}</span>
                    </Tip>
                  </td>
                ))}
              </>
            ) : (
              <td colSpan={4} className="text-soft">
                {i === 0 && `No champion with ${COMFORT_GAMES} or more games in these dates`}
              </td>
            )}
          </tr>
        )
      })}
      <tr className="h-7 text-soft">
        <td colSpan={3}>
          {picks.length > 0 && (
            <Tip
              content={
                <>
                  <p>
                    The chances above add up to {percent(covered, 1)}. The rest is spread over champions {name} is less
                    likely to pick.
                  </p>
                  {sample}
                </>
              }
            >
              <span tabIndex={0}>
                These {picks.length} cover {percent(covered)} of likely picks
              </span>
            </Tip>
          )}
          {low && <strong className="ml-2 font-semibold text-graphite">Low sample</strong>}
        </td>
        <td />
        <td colSpan={4}>{comfort.length > ROWS && `${comfort.length - ROWS} more comfort champions`}</td>
      </tr>
    </tbody>
  )
}
