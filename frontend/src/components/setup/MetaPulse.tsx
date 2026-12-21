import { ChampionIcon } from '@/components/common/ChampionIcon'
import { ErrorState } from '@/components/common/ErrorState'
import { SketchLines } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import { percent, plural } from '@/lib/format'
import { useMetaPulse } from '@/lib/queries'

const ROWS = 4

/** Whose pick rate moved with the current patch, from drafts alone. */
export function MetaPulse() {
  const { data, isError, error, refetch } = useMetaPulse()
  if (isError) return <ErrorState title="The meta pulse could not be loaded" error={error} onRetry={() => refetch()} />

  const span = data && [data.previous_patches[0], data.previous_patches.at(-1)]
  const before = span && (span[0] === span[1] ? span[0] : `${span[0]} to ${span[1]}`)
  return (
    <section aria-labelledby="pulse-heading">
      <h2 id="pulse-heading" className="text-xl leading-7">
        {data ? `What moved on patch ${data.patch}` : 'What moved on this patch'}
      </h2>
      {!data ? (
        <SketchLines rows={5} className="mt-2" />
      ) : !data.enough_data ? (
        <p className="mt-1 text-soft">
          Too few games to compare: {data.games} on this patch, {data.previous_games} before it.
        </p>
      ) : data.changes.length === 0 ? (
        <p className="mt-1 text-soft">
          No clear change in pick rates. {plural(data.games, 'game')} on this patch, {data.previous_games} before it.
        </p>
      ) : (
        <table className="mt-1 w-full">
          <thead>
            <tr className="h-7 border-b border-graphite">
              <th>Pick rate</th>
              <th className="text-right">
                {before}, n={data.previous_games}
              </th>
              <th className="w-28 text-right">
                {data.patch}, n={data.games}
              </th>
            </tr>
          </thead>
          <tbody>
            {data.changes.slice(0, ROWS).map((c) => (
              <tr key={c.champion} className="h-7 border-b border-rule">
                <td>
                  <span className="flex items-center gap-2">
                    <ChampionIcon name={c.champion} />
                    {c.champion}
                  </span>
                </td>
                <td className="text-right text-soft">{percent(c.previous_rate)}</td>
                <td className="text-right font-semibold">
                  <Tip
                    content={`Picked in ${c.picks} of ${data.games} games on patch ${data.patch} by ${plural(c.teams, 'team')}, and in ${c.previous_picks} of ${data.previous_games} before. ${plural(data.teams, 'team')} played on this patch.`}
                  >
                    <span tabIndex={0}>{percent(c.rate)}</span>
                  </Tip>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
