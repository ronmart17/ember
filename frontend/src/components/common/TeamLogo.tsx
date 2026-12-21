import { initials } from '@/lib/format'
import type { Side } from '@/lib/scouting'
import { cn } from '@/lib/utils'

export function TeamLogo({ name, side, large }: { name: string; side: Side; large?: boolean }) {
  return (
    <span
      aria-hidden
      className={cn(
        'inline-flex shrink-0 items-center justify-center rounded-md border font-bold',
        large ? 'size-14 text-lg' : 'size-9 text-xs',
        side === 'our'
          ? 'border-ember-sky/40 bg-ember-sky/15 text-ember-sky'
          : 'border-ember-opponent/40 bg-ember-opponent/15 text-ember-opponent',
      )}
    >
      {initials(name)}
    </span>
  )
}
