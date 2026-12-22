import { percent } from '@/lib/format'
import type { Side } from '@/lib/scouting'
import { cn } from '@/lib/utils'

/** A thin solid bar. `low`: too few games to lean on, pencil-hatched instead. */
export function Bar({ value, low, side = 'opponent' }: { value: number; low?: boolean; side?: Side }) {
  return (
    <span aria-hidden className="block w-full border-b border-rule-strong">
      <span
        className={cn(
          'block transition-[width] duration-500 motion-reduce:transition-none',
          low ? 'hatch-low h-2 border-b-0' : side === 'our' ? 'h-1 bg-ballpoint' : 'h-1 bg-graphite',
        )}
        style={{ width: percent(value, 1) }}
      />
    </span>
  )
}
