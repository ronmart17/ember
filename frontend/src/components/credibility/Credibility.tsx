import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/ui/skeleton'
import { formatDate, percent } from '@/lib/format'
import { useModelQuality } from '@/lib/queries'
import { cn } from '@/lib/utils'

export function Credibility() {
  const { data: q, isPending, isError, error, refetch } = useModelQuality()

  return (
    <div className="mx-auto max-w-3xl space-y-6 py-4">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">Model credibility</h1>
        <p className="mt-2 text-balance text-ember-muted">
          The headline result is below. The full report, with calibration and results by game number, is coming soon.
        </p>
      </header>
      {isError ? (
        <ErrorState title="Accuracy could not be loaded" error={error} onRetry={() => refetch()} />
      ) : isPending ? (
        <Skeleton className="h-56 rounded-lg" />
      ) : !q.available ? (
        <p className="rounded-lg border border-ember-border bg-ember-surface p-6 text-sm text-ember-muted">
          Accuracy is only measured on real matches, so there is no figure for this dataset.
        </p>
      ) : (
        <section className="space-y-5 rounded-lg border border-ember-border bg-ember-surface p-6">
          <h2 className="text-base font-semibold">How often the real pick was in the top 5</h2>
          <Result label="Ember" value={q.ember_top5!} ci={q.ember_top5_ci!} strong />
          <Result label="Player's most-played champions" value={q.baseline_top5!} ci={q.baseline_top5_ci!} />
          <p className="text-sm text-ember-muted">
            Tested on {q.n.toLocaleString('en-US')} picks from {q.series} series since {formatDate(q.start_date ?? '')},
            always predicting from earlier games only. Both methods skip champions already burned in the series.
          </p>
        </section>
      )}
    </div>
  )
}

function Result({ label, value, ci, strong }: { label: string; value: number; ci: number[]; strong?: boolean }) {
  return (
    <div>
      <div className="flex items-baseline justify-between text-sm">
        <span className={cn(strong && 'font-semibold')}>{label}</span>
        <span>
          <strong className="num text-lg">{percent(value, 1)}</strong>{' '}
          <span className="num text-xs text-ember-muted">
            95% CI {percent(ci[0], 1)} to {percent(ci[1], 1)}
          </span>
        </span>
      </div>
      <div className="mt-2 h-2 rounded-full bg-ember-surface-2">
        <div
          className={cn('h-full rounded-full', strong ? 'bg-ember-sky' : 'bg-ember-muted')}
          style={{ width: percent(value, 1) }}
        />
      </div>
    </div>
  )
}
