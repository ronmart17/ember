import { percent } from '@/lib/format'
import type { Side } from '@/lib/scouting'
import { cn } from '@/lib/utils'

/** `estimate`: a model probability, pencil-hatched. `count`: something that happened, filled in. */
export function Bar({ value, kind, low, side = 'opponent' }: {
  value: number
  kind: 'estimate' | 'count'
  low?: boolean
  side?: Side
}) {
  return (
    <span aria-hidden className="block w-full border-b border-rule-strong">
      <span
        className={cn(
          'block h-2.5 border-b-0 transition-[width] duration-500 motion-reduce:transition-none',
          low ? 'hatch-low' : kind === 'estimate' ? 'hatch' : side === 'our' ? 'bg-ballpoint' : 'bg-graphite',
        )}
        style={{ width: percent(value, 1) }}
      />
    </span>
  )
}
