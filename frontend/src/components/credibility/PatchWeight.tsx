import { ErrorState } from '@/components/common/ErrorState'
import { formatDate } from '@/lib/format'
import { usePatchWeight } from '@/lib/queries'
import type { PatchComparison } from '@/lib/types'

const points = (value: number) => {
  const text = (value * 100).toFixed(2)
  return Number(text) > 0 ? `+${text}` : text.replace('-', '−')
}

/** An idea that was tested, with its result whether or not it worked. */
export function PatchWeight() {
  const { data, isError, error, refetch } = usePatchWeight()
  if (isError) {
    return <ErrorState title="The patch experiment could not be loaded" error={error} onRetry={() => refetch()} />
  }
  if (!data) return null

  const split = formatDate(data.split_date)
  const { n: tuningPicks } = data.trials[0].tuning.series_aware
  const { n: checkPicks } = data.trials[0].check.series_aware
  const change = (c: PatchComparison) => (
    <>
      <td className="text-right font-semibold">{points(c.change)}</td>
      <td className="text-right text-soft">
        {points(c.ci[0])} to {points(c.ci[1])}
      </td>
    </>
  )
  return (
    <section aria-labelledby="patch-heading" className="mt-10">
      <h2 id="patch-heading" className="text-2xl leading-8">
        Should the current patch count more?
      </h2>
      <p className="mt-1">
        {data.kept
          ? `Yes. Counting those games ${data.best_multiplier} times improved predictions.`
          : `No. We tested it, it did not improve the top-5 hit rate, and it is not in the model.`}
      </p>
      <table className="mt-3 w-full">
        <thead>
          <tr className="h-8">
            <th rowSpan={2} className="border-b border-graphite pb-1 align-bottom">
              Weight of current-patch games
            </th>
            <th colSpan={2} className="text-right">
              Series before {split}, n={tuningPicks.toLocaleString('en-US')}
            </th>
            <th colSpan={2} className="text-right">
              Series after, n={checkPicks.toLocaleString('en-US')}
            </th>
          </tr>
          <tr className="h-7 border-b border-graphite">
            <th className="text-right">Points</th>
            <th className="text-right">95% interval</th>
            <th className="text-right">Points</th>
            <th className="text-right">95% interval</th>
          </tr>
        </thead>
        <tbody>
          {data.trials.map((t) => (
            <tr key={t.multiplier} className="h-7 border-b border-rule">
              <td>{t.multiplier} times</td>
              {change(t.tuning.series_aware)}
              {change(t.check.series_aware)}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-soft">
        Change in top-5 hit rate against the model without it. The weight had to help on the earlier series, where it was
        chosen, and again on the later ones. Every game already loses half its weight in {data.half_life} days, which
        seems to capture most of what a patch changes.
      </p>
    </section>
  )
}
