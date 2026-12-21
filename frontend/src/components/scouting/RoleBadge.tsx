import type { Side } from '@/lib/scouting'
import { cn } from '@/lib/utils'
import { Axe, Crosshair, HeartHandshake, type LucideIcon, Swords, TreePine, User } from 'lucide-react'

const ROLES: Record<string, { label: string; icon: LucideIcon }> = {
  top: { label: 'Top', icon: Axe },
  jungle: { label: 'Jungle', icon: TreePine },
  mid: { label: 'Mid', icon: Swords },
  bot: { label: 'Bot', icon: Crosshair },
  support: { label: 'Support', icon: HeartHandshake },
}
const UNKNOWN = { label: 'Role unknown', icon: User }

export function RoleBadge({ role, side }: { role: string; side: Side }) {
  const { label, icon: Icon } = ROLES[role] ?? UNKNOWN
  return (
    <span
      title={label}
      className={cn(
        'flex size-9 shrink-0 items-center justify-center rounded-sm',
        side === 'our' ? 'bg-ember-sky/15 text-ember-sky' : 'bg-ember-opponent/15 text-ember-opponent',
      )}
    >
      <Icon className="size-[18px]" role="img" aria-label={label} />
    </span>
  )
}

export const RoleName = ({ role }: { role: string }) => (ROLES[role] ?? UNKNOWN).label
