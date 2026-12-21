import { initials } from '@/lib/format'
import type { Side } from '@/lib/scouting'
import { cn } from '@/lib/utils'

const SIZES = {
  sm: 'size-7 text-xs border-[1.5px]',
  md: 'size-12 text-xl border-2',
  lg: 'size-16 text-[28px] border-2',
}

/** Initials as an ink stamp. The #ink filter in AppShell roughens the edges. */
export function TeamStamp({ name, side, size = 'md' }: { name: string; side: Side; size?: keyof typeof SIZES }) {
  return (
    <span
      aria-hidden
      className={cn(
        'name inline-flex shrink-0 -rotate-3 items-center justify-center font-extrabold [filter:url(#ink)]',
        SIZES[size],
        side === 'our' ? 'border-ballpoint text-ballpoint' : 'border-graphite text-graphite',
      )}
    >
      {initials(name)}
    </span>
  )
}
