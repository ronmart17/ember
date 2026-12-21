import { useSeries } from '@/lib/series-context'
import { cn } from '@/lib/utils'
import { NavLink } from 'react-router-dom'

const tabClass = 'relative block rounded-l-sm border border-r-0 py-2 pr-3 pl-3.5'

/** Sheet dividers: the open one joins the paper, the rest sit behind it. */
export function BinderTabs() {
  const { teams } = useSeries()
  const tabs = [
    { label: 'Setup', to: '/' },
    { label: 'Scouting', to: `/scout/${teams.opponent?.team_id ?? ''}` },
    { label: 'Our pool', to: `/pool/${teams.our?.team_id ?? ''}` },
    { label: 'Simulator', to: '/simulator' },
    { label: 'Live', to: '/live' },
    { label: 'Credibility', to: '/credibility' },
    { label: 'About', to: '/about' },
  ]

  return (
    <div className="sticky top-0 h-screen w-36 shrink-0 self-start pl-4 print:hidden">
      <p className="name flex h-14 items-center text-2xl font-extrabold">
        <span className="relative">
          Ember
          {/* The only marker red that is not a Fearless burn */}
          <svg
            aria-hidden
            viewBox="0 0 72 8"
            className="absolute -bottom-1 -left-1 w-[calc(100%+10px)] overflow-visible fill-none stroke-marker"
          >
            <path d="M1 5C13 2.500 25 6 38 3.500S60 4.500 71 2" strokeWidth={2.5} strokeLinecap="round" />
          </svg>
        </span>
      </p>
      <nav aria-label="Main" className="mt-6 space-y-1.5">
        {tabs.map(({ label, to }) => (
          <NavLink
            key={label}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              cn(
                tabClass,
                isActive
                  ? 'z-10 -mr-px border-rule-strong bg-sheet font-semibold'
                  : 'ml-2 border-rule-strong bg-tab hover:ml-1',
              )
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
