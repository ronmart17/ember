import { Skeleton } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import { formatDate, percent } from '@/lib/format'
import { useModelQuality } from '@/lib/queries'
import { ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'

export function ModelQualityBadge() {
  const { data: q, isPending } = useModelQuality()
  if (isPending) return <Skeleton className="h-10 w-72" />

  const measured = q?.available && q.ember_top5 !== null && q.baseline_top5 !== null
  return (
    <Tip
      side="bottom"
      content={
        measured ? (
          <>
            How often the real pick was in the model's top 5. The baseline is each player's most-played champions. Both
            skip champions already burned in the series, so the comparison is like for like. {q.series} series since{' '}
            {q.start_date && formatDate(q.start_date)}.
          </>
        ) : (
          'Accuracy is only measured on real matches, so there is no figure for this dataset.'
        )
      }
    >
      <Link
        to="/credibility"
        className="flex items-center gap-2.5 rounded-sm border border-ember-border bg-ember-surface px-3 py-2 text-xs text-ember-muted transition-colors hover:border-ember-sky/50"
      >
        <ShieldCheck className="size-4 shrink-0 text-ember-sky" aria-hidden />
        {measured ? (
          <span>
            Top-5 hit rate <strong className="num text-ember-text">{percent(q.ember_top5!, 1)}</strong> vs{' '}
            <span className="num text-ember-text">{percent(q.baseline_top5!, 1)}</span> baseline,{' '}
            <span className="num">n={q.n.toLocaleString('en-US')}</span>
          </span>
        ) : (
          <span>Model accuracy not measured here</span>
        )}
      </Link>
    </Tip>
  )
}
