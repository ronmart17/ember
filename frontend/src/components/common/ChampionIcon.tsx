import { initials } from '@/lib/format'
import { useChampions } from '@/lib/queries'
import { cn } from '@/lib/utils'
import { useState } from 'react'

/** Decorative: always rendered next to the champion's name or inside a labelled element. */
export function ChampionIcon({ name, size = 28, className }: { name: string; size?: number; className?: string }) {
  const { iconUrl, isPending } = useChampions()
  const [failedUrl, setFailedUrl] = useState<string | null>(null)
  const url = iconUrl(name)
  const frame = cn('shrink-0 rounded-sm border border-ember-border bg-ember-surface-2', className)
  const style = { width: size, height: size }

  if (!url || url === failedUrl) {
    return (
      <span
        aria-hidden
        className={cn(frame, 'inline-flex items-center justify-center text-[10px] font-semibold text-ember-muted')}
        style={style}
      >
        {isPending ? '' : initials(name)}
      </span>
    )
  }
  return <img src={url} alt="" width={size} height={size} className={frame} onError={() => setFailedUrl(url)} />
}
