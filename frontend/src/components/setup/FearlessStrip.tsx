import { Tip } from '@/components/ui/tooltip'
import { percent, plural } from '@/lib/format'
import { useFearlessEffect } from '@/lib/queries'
import { motion } from 'framer-motion'

/** Why this tool exists: how fast the meta runs out across a Fearless series. */
export function FearlessStrip() {
  const { data } = useFearlessEffect()
  if (!data) return <div className="h-40" />
  const games = Object.entries(data.by_game_number)

  return (
    <section aria-labelledby="fearless-heading">
      <h2 id="fearless-heading" className="text-sm font-semibold">
        The meta burns down as the series goes on
      </h2>
      <p className="mt-1 text-sm text-ember-muted">
        Share of picks that are top-{data.top_n} meta champions, by game of the series
      </p>
      <ol className="mt-4 grid auto-cols-fr grid-flow-col gap-3">
        {games.map(([game, { mean_share, sample_size }]) => (
          <li key={game}>
            <Tip content={`Average over ${plural(sample_size, 'complete draft')} in game ${game}`}>
              <button type="button" className="block w-full rounded-sm text-left">
                <span className="flex items-baseline justify-between">
                  <span className="text-xs text-ember-muted">Game {game}</span>
                  <span className="num text-sm font-semibold">{percent(mean_share)}</span>
                </span>
                <span className="mt-2 block h-1.5 overflow-hidden rounded-full bg-ember-surface-2">
                  <motion.span
                    className="block h-full rounded-full bg-linear-to-r from-ember-fire to-ember-fire-end"
                    initial={{ width: 0 }}
                    animate={{ width: percent(mean_share, 1) }}
                    transition={{ duration: 0.6 }}
                  />
                </span>
              </button>
            </Tip>
          </li>
        ))}
      </ol>
    </section>
  )
}
