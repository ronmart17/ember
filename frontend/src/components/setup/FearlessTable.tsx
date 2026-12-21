import { Bar } from '@/components/common/Bar'
import { ErrorState } from '@/components/common/ErrorState'
import { SketchLines } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import { percent, plural } from '@/lib/format'
import { useFearlessEffect } from '@/lib/queries'
import { LOW_SAMPLE } from '@/lib/scouting'

/** Why this tool exists: how fast the meta runs out across a Fearless series. */
export function FearlessTable() {
  const { data, isError, error, refetch } = useFearlessEffect()
  if (isError) return <ErrorState title="The Fearless effect could not be loaded" error={error} onRetry={() => refetch()} />

  return (
    <section aria-labelledby="fearless-heading">
      <h2 id="fearless-heading" className="text-xl leading-7">
        Why plan the whole series
      </h2>
      <p className="mt-1 text-soft">
        Every champion played is gone for both teams, so by game 5 most of the meta is off the table.
      </p>
      {data ? (
        <table className="mt-4 w-full">
          <thead>
            <tr className="h-8 border-b border-graphite">
              <th className="w-20">Game</th>
              <th colSpan={2}>Top-{data.top_n} meta picks</th>
              <th className="w-16 text-right">Drafts</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(data.by_game_number).map(([game, { mean_share, sample_size }]) => (
              <tr key={game} className="h-10 border-b border-rule">
                <td>Game {game}</td>
                <td>
                  <Bar value={mean_share} kind="count" low={sample_size < LOW_SAMPLE} />
                </td>
                <td className="w-14 text-right font-semibold">
                  <Tip content={`Average over ${plural(sample_size, 'complete draft')} in game ${game}`}>
                    <span tabIndex={0}>{percent(mean_share)}</span>
                  </Tip>
                </td>
                <td className="text-right text-soft">{sample_size}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <SketchLines rows={8} className="mt-4" />
      )}
    </section>
  )
}
