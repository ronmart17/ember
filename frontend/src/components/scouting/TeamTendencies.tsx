import { ChampionIcon } from '@/components/common/ChampionIcon'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import type { DateWindow } from '@/lib/api'
import { percent, plural } from '@/lib/format'
import { useTendencies } from '@/lib/queries'
import type { Side } from '@/lib/scouting'
import type { ChampionCount } from '@/lib/types'
import { cn } from '@/lib/utils'
import { lazy, Suspense } from 'react'

// Keeps the chart library out of the first load
const FearlessSpendCurve = lazy(() => import('./FearlessSpendCurve'))

const ROWS = 8

export function TeamTendencies({ teamId, window, side }: { teamId: string; window: DateWindow; side: Side }) {
  const query = useTendencies(teamId, window)
  const t = query.data

  if (query.isError) {
    return <ErrorState title="Draft habits could not be loaded" error={query.error} onRetry={() => query.refetch()} />
  }
  return (
    <section aria-labelledby="tendencies-heading">
      <h2 id="tendencies-heading" className="text-base font-semibold">
        Draft habits
      </h2>
      <p className="mt-0.5 mb-3 text-sm text-ember-muted">
        {t ? `Share of ${plural(t.game_count, 'drafted game')}` : 'Loading drafts'}
      </p>
      {!t ? (
        <Skeleton className="h-96 rounded-md" />
      ) : t.game_count === 0 ? (
        <p className="rounded-md border border-ember-border bg-ember-surface p-5 text-sm text-ember-muted">
          No drafts recorded for this team in the selected dates.
        </p>
      ) : (
        <div className="grid grid-cols-[1fr_1fr_1fr_1.5fr] gap-6 rounded-md border border-ember-border bg-ember-surface p-5">
          <Ranking title={side === 'our' ? 'We ban' : 'They ban'} verb="Banned" items={t.bans} games={t.game_count} side={side} />
          <Ranking
            title={side === 'our' ? 'We pick early' : 'They pick early'}
            verb="Taken in the first three picks of the draft"
            items={t.first_rotation_picks}
            games={t.game_count}
            side={side}
          />
          <Ranking
            title={side === 'our' ? 'Banned against us' : 'Banned against them'}
            verb="Banned by opponents"
            items={t.opponent_bans}
            games={t.game_count}
            side={side}
          />
          <Suspense fallback={<Skeleton className="h-96" />}>
            <FearlessSpendCurve tendencies={t} side={side} />
          </Suspense>
        </div>
      )}
    </section>
  )
}

function Ranking(props: { title: string; verb: string; items: ChampionCount[]; games: number; side: Side }) {
  const { title, verb, items, games, side } = props
  return (
    <div className="min-w-0">
      <h3 className="mb-3 text-sm font-semibold">{title}</h3>
      <ol className="space-y-1">
        {items.slice(0, ROWS).map(({ champion, count }) => (
          <li key={champion}>
            <Tip content={`${verb} in ${count} of ${plural(games, 'game')}`}>
              <div tabIndex={0} className="flex items-center gap-2.5 rounded-sm py-1">
                <ChampionIcon name={champion} size={28} />
                <div className="min-w-0 flex-1">
                  <div className="flex justify-between gap-2 text-xs">
                    <span className="truncate font-medium">{champion}</span>
                    <span className="num">{percent(count / games)}</span>
                  </div>
                  <div className="mt-1 h-1 rounded-full bg-ember-surface-2">
                    <div
                      className={cn('h-full rounded-full', side === 'our' ? 'bg-ember-sky' : 'bg-ember-opponent')}
                      style={{ width: percent(count / games) }}
                    />
                  </div>
                </div>
              </div>
            </Tip>
          </li>
        ))}
      </ol>
    </div>
  )
}
