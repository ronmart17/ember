import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Skeleton } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import { formatDate, percent, plural } from '@/lib/format'
import { COMFORT_GAMES, isSignature, type Side } from '@/lib/scouting'
import type { ChampionStat, LatestSeries, PlayerPool, PlayerPrediction } from '@/lib/types'
import { cn } from '@/lib/utils'
import { AnimatePresence, motion } from 'framer-motion'
import { Flame, Star } from 'lucide-react'
import { RoleBadge, RoleName } from './RoleBadge'

const COMFORT_ROWS = 5

export function SignatureMark() {
  return <Star className="size-3 shrink-0 fill-ember-warning text-ember-warning" role="img" aria-label="Signature pick" />
}
export function RecentBurnMark() {
  return <Flame className="size-3 shrink-0 text-ember-fire" role="img" aria-label="Recently burned" />
}

interface PlayerCardProps {
  player: PlayerPool
  prediction: PlayerPrediction | undefined
  latestSeries: LatestSeries | null | undefined
  burned: string[]
  side: Side
  /** Shared by all cards so bar lengths compare across players */
  maxProbability: number
  index: number
}

export function PlayerCard(props: PlayerCardProps) {
  const { player, prediction, latestSeries, burned, side, maxProbability, index } = props
  const statOf = new Map(player.champions.map((c) => [c.champion, c]))
  const recentGame = new Map(prediction?.last_series_picks.map((p) => [p.champion, p.game_number]))
  const comfort = player.champions.filter((c) => c.games >= COMFORT_GAMES)

  const marks = (champion: string) => {
    const stat = statOf.get(champion)
    return (
      <>
        {stat && isSignature(stat) && <SignatureMark />}
        {recentGame.has(champion) && <RecentBurnMark />}
      </>
    )
  }
  const recentNote = (champion: string) =>
    recentGame.has(champion) &&
    latestSeries && (
      <p className="text-ember-muted">
        Played in game {recentGame.get(champion)} of the last series, vs {latestSeries.opponent_name} on{' '}
        {formatDate(latestSeries.date)}.
      </p>
    )
  const record = (stat: ChampionStat | undefined) =>
    stat ? (
      <p>
        {plural(stat.games, 'game')}, {stat.wins} won ({percent(stat.win_rate)}). Last played{' '}
        {formatDate(stat.last_played)}.
      </p>
    ) : (
      <p>No games on it in the selected dates.</p>
    )

  return (
    <motion.article
      aria-label={player.player_name}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: index * 0.04 }}
      whileHover={{ y: -2 }}
      className="min-w-0 rounded-md border border-ember-border bg-ember-surface p-3.5 hover:border-ember-muted/40"
    >
      <header className="flex items-center gap-2.5">
        <RoleBadge role={player.role} side={side} />
        <div className="min-w-0">
          <h3 className="truncate text-[15px] leading-tight font-semibold">{player.player_name}</h3>
          <p className="text-xs text-ember-muted">
            <RoleName role={player.role} />, <span className="num">{player.total_games}</span>{' '}
            {player.total_games === 1 ? 'game' : 'games'}
          </p>
        </div>
      </header>

      <PoolDepth player={player} side={side} />

      <h4 className="eyebrow mt-4 mb-2">Next game prediction</h4>
      {prediction ? (
        <ol className="space-y-0.5">
          <AnimatePresence initial={false} mode="popLayout">
            {prediction.predictions.map(({ champion, probability }) => (
              <motion.li
                key={champion}
                layout
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                <Tip
                  content={
                    <>
                      <p className="font-semibold">
                        {percent(probability, 1)} chance that {player.player_name} picks {champion}
                      </p>
                      <p className="text-ember-muted">
                        Model sample: {plural(prediction.total_games, 'official game')}, worth{' '}
                        {prediction.effective_games} after recency weighting.
                      </p>
                      {record(statOf.get(champion))}
                      {recentNote(champion)}
                    </>
                  }
                >
                  <div tabIndex={0} className="flex items-center gap-2 rounded-sm py-1">
                    <ChampionIcon name={champion} size={28} />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1 text-xs">
                        <span className="truncate font-medium">{champion}</span>
                        {marks(champion)}
                        <span className="num ml-auto pl-1">{percent(probability)}</span>
                      </div>
                      <div className="mt-1 h-1 overflow-hidden rounded-full bg-ember-surface-2">
                        <motion.div
                          className={cn('h-full rounded-full', side === 'our' ? 'bg-ember-sky' : 'bg-ember-opponent')}
                          initial={{ width: 0 }}
                          animate={{ width: percent(probability / maxProbability, 1) }}
                        />
                      </div>
                    </div>
                  </div>
                </Tip>
              </motion.li>
            ))}
          </AnimatePresence>
        </ol>
      ) : (
        <div className="space-y-2">
          {Array.from({ length: 5 }, (_, i) => (
            <Skeleton key={i} className="h-8" />
          ))}
        </div>
      )}

      <h4 className="eyebrow mt-4 mb-2">Comfort champions</h4>
      {comfort.length === 0 ? (
        <p className="text-xs text-ember-muted">No champion with {COMFORT_GAMES} or more games in these dates.</p>
      ) : (
        <ul className="space-y-0.5">
          {comfort.slice(0, COMFORT_ROWS).map((c) => {
            const isBurned = burned.includes(c.champion)
            return (
              <li key={c.champion}>
                <Tip
                  content={
                    <>
                      <p className="font-semibold">{c.champion}</p>
                      {record(c)}
                      {isBurned && <p>Burned in this series.</p>}
                      {recentNote(c.champion)}
                    </>
                  }
                >
                  <div tabIndex={0} className="flex items-center gap-2 rounded-sm py-1 text-xs">
                    <ChampionIcon name={c.champion} size={24} className={cn(isBurned && 'opacity-50 grayscale')} />
                    <span className={cn('truncate', isBurned && 'text-ember-muted line-through')}>{c.champion}</span>
                    {marks(c.champion)}
                    <span className="num ml-auto pl-1 text-right whitespace-nowrap text-ember-muted">
                      {c.games}g <span className="text-ember-text">{percent(c.win_rate)}</span>
                    </span>
                  </div>
                </Tip>
              </li>
            )
          })}
        </ul>
      )}
      {comfort.length > COMFORT_ROWS && (
        <p className="mt-1.5 text-xs text-ember-muted">and {comfort.length - COMFORT_ROWS} more</p>
      )}
    </motion.article>
  )
}

function PoolDepth({ player, side }: { player: PlayerPool; side: Side }) {
  const { comfort_count: comfort, unique_champions: unique, total_games: games } = player
  return (
    <Tip
      content={`${plural(comfort, 'champion')} with ${COMFORT_GAMES}+ games, out of ${unique} played in ${plural(games, 'game')}`}
    >
      <div tabIndex={0} className="mt-3 rounded-sm">
        <div className="flex justify-between text-xs text-ember-muted">
          <span>Pool depth</span>
          <span>
            <span className="num font-semibold text-ember-text">{comfort}</span> of <span className="num">{unique}</span>
          </span>
        </div>
        <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-ember-surface-2">
          <div
            className={cn('h-full rounded-full', side === 'our' ? 'bg-ember-sky' : 'bg-ember-opponent')}
            style={{ width: percent(unique ? comfort / unique : 0) }}
          />
        </div>
      </div>
    </Tip>
  )
}

export function PlayerCardSkeleton() {
  return (
    <div className="rounded-md border border-ember-border bg-ember-surface p-3.5">
      <div className="flex items-center gap-2.5">
        <Skeleton className="size-9" />
        <div className="flex-1 space-y-2">
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-3 w-1/2" />
        </div>
      </div>
      <Skeleton className="mt-4 h-5" />
      <div className="mt-6 space-y-3">
        {Array.from({ length: 10 }, (_, i) => (
          <Skeleton key={i} className="h-7" />
        ))}
      </div>
    </div>
  )
}
