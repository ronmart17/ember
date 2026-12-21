import { cn } from '@/lib/utils'

const WOBBLES = ['M1 5C40 2 70 7 110 4S180 3 199 5', 'M1 4C30 6 80 2 120 5S170 6 199 3', 'M1 5C50 6 90 3 130 4S175 2 199 5']

/** Loading placeholder: loose pencil lines where the rows will be. */
export function SketchLines({ rows, className }: { rows: number; className?: string }) {
  return (
    <div role="status" aria-label="Loading" className={cn('motion-safe:animate-pulse', className)}>
      {Array.from({ length: rows }, (_, i) => (
        <svg key={i} viewBox="0 0 200 8" preserveAspectRatio="none" aria-hidden className="block h-6 w-full">
          <path
            d={WOBBLES[i % WOBBLES.length]}
            fill="none"
            vectorEffect="non-scaling-stroke"
            className="stroke-rule-strong"
            strokeWidth={1.5}
            pathLength={100}
            strokeDasharray={`${92 - ((i * 17) % 40)} 100`}
          />
        </svg>
      ))}
    </div>
  )
}
