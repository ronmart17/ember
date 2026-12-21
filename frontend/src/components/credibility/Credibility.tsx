import { Bar } from '@/components/common/Bar'
import { ErrorState } from '@/components/common/ErrorState'
import { SketchLines } from '@/components/ui/skeleton'
import { formatDate, percent } from '@/lib/format'
import { useModelQuality } from '@/lib/queries'
import { PatchWeight } from './PatchWeight'

export function Credibility() {
  const { data: q, isPending, isError, error, refetch } = useModelQuality()

  return (
    <div className="max-w-3xl">
      <h1 className="text-[40px] leading-[48px] font-extrabold">Model credibility</h1>
      <p className="mt-1 text-base text-soft">
        The headline result is below. Calibration and results by game number are coming soon.
      </p>
      <div className="mt-8">
        {isError ? (
          <ErrorState title="Accuracy could not be loaded" error={error} onRetry={() => refetch()} />
        ) : isPending ? (
          <SketchLines rows={6} />
        ) : !q.available ? (
          <p className="border-t border-graphite pt-4">
            Accuracy is only measured on real matches, so there is no figure for this dataset.
          </p>
        ) : (
          <section>
            <h2 className="text-2xl leading-8">How often the real pick was in the top 5</h2>
            <table className="mt-3 w-full">
              <thead>
                <tr className="h-8 border-b border-graphite">
                  <th className="w-[36%]">Method</th>
                  <th colSpan={2}>Top-5 hit rate</th>
                  <th className="w-[24%] text-right">95% interval</th>
                </tr>
              </thead>
              <tbody>
                <Result label="Ember" value={q.ember_top5!} ci={q.ember_top5_ci!} strong />
                <Result label="Player's most-played champions" value={q.baseline_top5!} ci={q.baseline_top5_ci!} />
              </tbody>
            </table>
            <p className="mt-4 text-soft">
              Tested on {q.n.toLocaleString('en-US')} picks from {q.series} series since {formatDate(q.start_date ?? '')},
              always predicting from earlier games only. Both methods skip champions already burned in the series.
            </p>
          </section>
        )}
        <PatchWeight />
      </div>
    </div>
  )
}

function Result({ label, value, ci, strong }: { label: string; value: number; ci: number[]; strong?: boolean }) {
  return (
    <tr className="h-12 border-b border-rule">
      <td className={strong ? 'font-semibold' : undefined}>{label}</td>
      <td>
        <Bar value={value} kind="count" side={strong ? 'our' : 'opponent'} />
      </td>
      <td className="name w-24 text-right text-xl">{percent(value, 1)}</td>
      <td className="text-right text-soft">
        {percent(ci[0], 1)} to {percent(ci[1], 1)}
      </td>
    </tr>
  )
}
