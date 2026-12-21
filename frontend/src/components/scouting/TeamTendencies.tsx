import { Bar } from '@/components/common/Bar'
import { ChampionIcon } from '@/components/common/ChampionIcon'
import { ErrorState } from '@/components/common/ErrorState'
import { SketchLines } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import type { DateWindow } from '@/lib/api'
import { percent, plural } from '@/lib/format'
import { useTendencies } from '@/lib/queries'
import { LOW_SAMPLE, type Side } from '@/lib/scouting'
import type { ChampionCount } from '@/lib/types'
import { lazy, Suspense } from 'react'

// Keeps the chart library out of the first load
const FearlessSpendCurve = lazy(() => import('./FearlessSpendCurve'))

const ROWS = 10

export function TeamTendencies({ teamId, window, side }: { teamId: string; window: DateWindow; side: Side }) {
  const query = useTendencies(teamId, window)
  const t = query.data

  if (query.isError) {
    return <ErrorState title="Draft habits could not be loaded" error={query.error} onRetry={() => query.refetch()} />
  }
  const ours = side === 'our'
  return (
    <section aria-labelledby="tendencies-heading" className="print:break-before-page">
      <h2 id="tendencies-heading" className="text-2xl leading-8">
        Draft habits
      </h2>
      <p className="text-soft">
        {t ? `Share of ${plural(t.game_count, 'drafted game')}` : 'Loading drafts'}
        {t && t.game_count > 0 && t.game_count < LOW_SAMPLE && (
          <strong className="ml-2 font-semibold text-graphite">Low sample</strong>
        )}
      </p>
      {!t ? (
        <SketchLines rows={10} className="mt-3" />
      ) : t.game_count === 0 ? (
        <p className="mt-3 border-t border-graphite pt-3">No drafts recorded for this team in the selected dates.</p>
      ) : (
        <div className="mt-3 grid grid-cols-[1fr_1fr_1fr_1.35fr] gap-8 border-t-2 border-graphite pt-3 print:grid-cols-3 print:gap-5 print:[&>:last-child]:col-span-3">
          <Ranking title={ours ? 'We ban' : 'They ban'} verb="Banned" items={t.bans} games={t.game_count} side={side} />
          <Ranking
            title={ours ? 'We pick early' : 'They pick early'}
            verb="Taken in the first three picks of the draft"
            items={t.first_rotation_picks}
            games={t.game_count}
            side={side}
          />
          <Ranking
            title={ours ? 'Banned against us' : 'Banned against them'}
            verb="Banned by opponents"
            items={t.opponent_bans}
            games={t.game_count}
            side={side}
          />
          <Suspense fallback={<SketchLines rows={10} />}>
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
      <h3 className="text-base leading-6">{title}</h3>
      <table className="mt-1 w-full table-fixed border-t border-graphite">
        <tbody>
          {items.slice(0, ROWS).map(({ champion, count }) => (
            <tr key={champion} className="h-8 border-b border-rule">
              <td className="w-[52%]">
                <Tip content={`${verb} in ${count} of ${plural(games, 'game')}`}>
                  <span tabIndex={0} className="flex items-center gap-2">
                    <ChampionIcon name={champion} />
                    <span className="truncate">{champion}</span>
                  </span>
                </Tip>
              </td>
              <td>
                <Bar value={count / games} kind="count" low={games < LOW_SAMPLE} side={side} />
              </td>
              <td className="w-11 text-right font-medium">
                <Tip content={`${verb} in ${count} of ${plural(games, 'game')}`}>
                  <span>{percent(count / games)}</span>
                </Tip>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
