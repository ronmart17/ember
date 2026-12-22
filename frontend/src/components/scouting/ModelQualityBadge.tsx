import { Tip } from '@/components/ui/tooltip'
import { formatDate, percent } from '@/lib/format'
import { useModelQuality } from '@/lib/queries'
import { Link } from 'react-router-dom'

export function ModelQualityBadge() {
  const { data: q } = useModelQuality()
  if (!q) return null

  const measured = q.available && q.ember_top5 !== null && q.baseline_top5 !== null
  return (
    <Tip
      side="bottom"
      content={
        measured ? (
          <>
            How often the real pick was in the model's top 5, predicting before the draft starts, as on this sheet. The
            baseline is each player's most-played champions. Both
            skip champions already burned in the series, so the comparison is like for like. {q.series} series since{' '}
            {q.start_date && formatDate(q.start_date)}.
          </>
        ) : (
          'Accuracy is measured on real matches, and there is no result on this computer. The credibility screen says more.'
        )
      }
    >
      <Link to="/credibility" className="text-soft underline decoration-rule-strong underline-offset-4 hover:text-graphite">
        {measured ? (
          <>
            Pre-draft top-5 hit rate <strong className="text-graphite">{percent(q.ember_top5!, 1)}</strong> vs{' '}
            <strong className="text-graphite">{percent(q.baseline_top5!, 1)}</strong> (most-played baseline), n=
            {q.n.toLocaleString('en-US')}
          </>
        ) : (
          'Model accuracy not measured here'
        )}
      </Link>
    </Tip>
  )
}
