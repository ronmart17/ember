import { ChampionIcon } from '@/components/common/ChampionIcon'
import { ErrorState } from '@/components/common/ErrorState'
import { SketchLines } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import type { DateWindow } from '@/lib/api'
import { formatDate, plural } from '@/lib/format'
import { useHeadToHead } from '@/lib/queries'
import { LOW_SAMPLE } from '@/lib/scouting'
import type { HeadToHead as HeadToHeadData, TeamSummary } from '@/lib/types'
import { cn } from '@/lib/utils'

const ROWS = 5

interface HeadToHeadProps {
  our: TeamSummary
  opponent: TeamSummary
  window: DateWindow
}

/** What happened the other times these two teams met. */
export function HeadToHead({ our, opponent, window }: HeadToHeadProps) {
  const { data, isError, error, refetch } = useHeadToHead(our.team_id, opponent.team_id, window)
  return (
    <section aria-labelledby="h2h-heading" className="mt-8 border-t-2 border-graphite pt-4">
      <h2 id="h2h-heading" className="text-xl leading-7">
        Head to head
      </h2>
      {isError ? (
        <ErrorState title="Past meetings could not be loaded" error={error} onRetry={() => refetch()} />
      ) : !data ? (
        <SketchLines rows={6} className="mt-3" />
      ) : data.meetings.length === 0 ? (
        <p className="mt-1 text-soft">
          {our.name} and {opponent.name} have not met in {window.dateFrom || window.dateTo ? 'the selected dates' : 'this dataset'}.
        </p>
      ) : (
        <Record data={data} our={our.name} opponent={opponent.name} />
      )}
    </section>
  )
}

function Record({ data, our, opponent }: { data: HeadToHeadData; our: string; opponent: string }) {
  const [last] = data.meetings
  const winner = (a: number, b: number) => (a > b ? our : opponent)
  const score = (a: number, b: number) => `${Math.max(a, b)} to ${Math.min(a, b)}`
  const earlier = data.meetings.length - ROWS

  return (
    <div className="mt-2 grid grid-cols-[1fr_1.5fr_1.5fr] gap-10">
      <div>
        <p className="name text-[34px] leading-10">
          <span className="text-ballpoint">{data.series_wins_a}</span> to {data.series_wins_b}
        </p>
        <p>in {plural(data.meetings.length, 'series', 'series')}</p>
        <p className="mt-1 text-soft">
          {data.game_wins_a} to {data.game_wins_b} in {plural(data.games, 'game')}
          {data.games < LOW_SAMPLE && <strong className="ml-2 font-semibold text-graphite">Low sample</strong>}
        </p>
        <p className="mt-3">
          Last meeting {formatDate(last.date)}, {winner(last.wins_a, last.wins_b)} won {score(last.wins_a, last.wins_b)}
        </p>
      </div>

      <div>
        <table className="w-full">
          <thead>
            <tr className="h-7 border-b border-graphite">
              <th className="w-28">Series</th>
              <th>Winner</th>
              <th className="w-16 text-right">Games</th>
            </tr>
          </thead>
          <tbody>
            {data.meetings.slice(0, ROWS).map((m) => (
              <tr key={m.series_id} className="h-7 border-b border-rule">
                <td className="text-soft">{formatDate(m.date)}</td>
                <td className={cn('font-medium', m.wins_a > m.wins_b && 'text-ballpoint')}>{winner(m.wins_a, m.wins_b)}</td>
                <td className="text-right whitespace-nowrap">{score(m.wins_a, m.wins_b)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {earlier > 0 && <p className="mt-1 text-soft">{earlier} earlier series not listed</p>}
      </div>

      <table className="w-full self-start">
        <thead>
          <tr className="h-7 border-b border-graphite">
            <th>Most picked</th>
            <th className="w-14 text-right">Us</th>
            <th className="w-14 text-right">Them</th>
            <th className="w-20 text-right">Won</th>
          </tr>
        </thead>
        <tbody>
          {data.champions.slice(0, ROWS).map((c) => {
            const picks = c.picks_a + c.picks_b
            return (
              <tr key={c.champion} className="h-7 border-b border-rule">
                <td>
                  <span className="flex items-center gap-2">
                    <ChampionIcon name={c.champion} />
                    {c.champion}
                  </span>
                </td>
                <td className="text-right text-ballpoint">{c.picks_a}</td>
                <td className="text-right">{c.picks_b}</td>
                <td className="text-right">
                  <Tip content={`Picked in ${picks} of ${plural(data.games, 'game')}. The team that had it won ${c.wins}.`}>
                    <span tabIndex={0}>
                      {c.wins} of {picks}
                    </span>
                  </Tip>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
