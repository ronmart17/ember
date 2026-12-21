import { useSeries } from '@/lib/series-context'
import { cn } from '@/lib/utils'
import { Crosshair, Flame, Info, LayoutDashboard, type LucideIcon, Search, Shield, ShieldCheck, Timer } from 'lucide-react'
import { NavLink } from 'react-router-dom'

interface NavItem {
  label: string
  icon: LucideIcon
  /** Omitted for screens that do not exist yet */
  to?: string
}

const itemClass =
  'flex flex-col items-center gap-1 rounded-md px-1 py-2 text-center text-[11px] font-medium wide:flex-row wide:gap-2.5 wide:px-3 wide:py-2.5 wide:text-left wide:text-sm'

export function Sidebar() {
  const { teams } = useSeries()
  const items: NavItem[] = [
    { label: 'Setup', icon: LayoutDashboard, to: '/' },
    { label: 'Scouting', icon: Search, to: `/scout/${teams.opponent?.team_id ?? ''}` },
    { label: 'Our Pool', icon: Shield, to: `/pool/${teams.our?.team_id ?? ''}` },
    { label: 'Simulator', icon: Crosshair },
    { label: 'Live', icon: Timer },
    { label: 'Credibility', icon: ShieldCheck },
    { label: 'About', icon: Info, to: '/about' },
  ]

  return (
    <aside className="flex w-[88px] shrink-0 flex-col border-r border-ember-border bg-ember-surface wide:w-56">
      <div className="flex h-14 items-center justify-center gap-2.5 border-b border-ember-border wide:justify-start wide:px-5">
        <Flame className="size-6 text-ember-fire" aria-hidden />
        <span className="hidden text-lg font-bold tracking-tight wide:inline">Ember</span>
      </div>

      <nav aria-label="Main" className="flex-1 space-y-1 overflow-y-auto p-2 wide:p-3">
        {items.map(({ label, icon: Icon, to }) =>
          to ? (
            <NavLink
              key={label}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                cn(
                  itemClass,
                  'transition-colors',
                  isActive
                    ? 'bg-ember-sky/10 text-ember-sky'
                    : 'text-ember-muted hover:bg-ember-surface-2 hover:text-ember-text',
                )
              }
            >
              <Icon className="size-[18px] shrink-0" aria-hidden />
              {label}
            </NavLink>
          ) : (
            <div key={label} aria-disabled="true" className={cn(itemClass, 'cursor-not-allowed text-ember-muted')}>
              <Icon className="size-[18px] shrink-0 opacity-50" aria-hidden />
              {label}
              <span className="rounded-sm border border-ember-border px-1 text-[9px] leading-4 whitespace-nowrap wide:ml-auto">
                Coming soon
              </span>
            </div>
          ),
        )}
      </nav>

      <p className="hidden border-t border-ember-border px-5 py-4 text-[11px] leading-relaxed text-ember-muted wide:block">
        Ember isn't endorsed by Riot Games. Match data by GRID.
      </p>
    </aside>
  )
}
