import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Tip } from '@/components/ui/tooltip'
import type { PlanItem } from '@/lib/types'
import { cn } from '@/lib/utils'

const TAGS: Record<PlanItem['type'], { label: string; className: string }> = {
  burn: { label: 'Burn', className: 'border-graphite bg-graphite text-sheet' },
  save: { label: 'Save', className: 'border-ballpoint text-ballpoint' },
  ban: { label: 'Ban', className: 'border-graphite' },
}

export function PlanTag({ type }: { type: PlanItem['type'] }) {
  const { label, className } = TAGS[type]
  return (
    <span className={cn('inline-block w-10 shrink-0 border text-center text-[12px] leading-4 font-semibold', className)}>
      {label}
    </span>
  )
}

/** Who the plan says nothing about, so that a short list does not read as a missing one. */
export function AsUsual({ text }: { text: string | null }) {
  return text && <p className="border-t border-rule py-2 text-[13px] leading-[18px] text-soft">{text}</p>
}

/** What to do with each champion in one game, with the reason in the margin. */
export function PlanItems({ items, className }: { items: PlanItem[]; className?: string }) {
  return (
    <ul className={className}>
      {items.map((item) => (
        <li key={`${item.type}-${item.champion}`} className="border-b border-rule py-2 last:border-b-0">
          <Tip content={item.detail}>
            <div tabIndex={0} className="flex items-center gap-2">
              <ChampionIcon name={item.champion} size={32} />
              <span className="min-w-0 flex-1">
                <span className="name block truncate text-base leading-[18px]">{item.champion}</span>
                <span className="mt-0.5 flex items-center justify-between gap-1 print:flex-wrap">
                  <span className="truncate text-[13px] leading-[18px] text-soft">{item.player_name}</span>
                  <PlanTag type={item.type} />
                </span>
              </span>
            </div>
          </Tip>
          <p className="note mt-1.5">
            {item.scrim === 'hidden' && 'Never shown on stage. '}
            {item.scrim === 'comfort' && 'Ready thanks to scrims. '}
            {item.reason}
          </p>
        </li>
      ))}
    </ul>
  )
}
