import { TeamStamp } from '@/components/common/TeamStamp'
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from '@/components/ui/command'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { formatDate, plural } from '@/lib/format'
import type { Side } from '@/lib/scouting'
import type { TeamSummary } from '@/lib/types'
import { cn } from '@/lib/utils'
import { Check, ChevronsUpDown } from 'lucide-react'
import { useMemo, useState } from 'react'

interface TeamSelectorProps {
  side: Side
  label: string
  teams: TeamSummary[]
  value: TeamSummary | null
  onChange: (teamId: string) => void
}

const describe = (t: TeamSummary) => `${plural(t.series_count, 'series', 'series')}, last ${formatDate(t.last_seen)}`

export function TeamSelector({ side, label, teams, value, onChange }: TeamSelectorProps) {
  const [open, setOpen] = useState(false)
  const sorted = useMemo(() => teams.toSorted((a, b) => b.series_count - a.series_count), [teams])
  const labelId = `${side}-team-label`

  return (
    <div>
      <h2 id={labelId} className="text-base leading-6">
        {label}
      </h2>
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger
          id={`${side}-team`}
          aria-labelledby={`${labelId} ${side}-team`}
          className={cn(
            'flex h-24 w-full items-center gap-5 border-b text-left hover:bg-desk/60',
            side === 'our' ? 'border-ballpoint' : 'border-graphite',
          )}
        >
          {value ? (
            <>
              <TeamStamp name={value.name} side={side} size="lg" />
              <span className="min-w-0 flex-1">
                <span
                  className={cn('name block truncate text-[34px] leading-10', side === 'our' && 'text-ballpoint')}
                >
                  {value.name}
                </span>
                <span className="block truncate text-soft">{describe(value)}</span>
              </span>
            </>
          ) : (
            <>
              <span aria-hidden className="size-16 shrink-0 border-2 border-dashed border-rule-strong" />
              <span className="name flex-1 text-[28px] text-soft">Choose a team</span>
            </>
          )}
          <ChevronsUpDown className="mr-2 size-5 shrink-0 text-soft" aria-hidden />
        </PopoverTrigger>
        <PopoverContent className="w-(--radix-popover-trigger-width)">
          <Command label={`Search ${label.toLowerCase()}`}>
            <CommandInput placeholder="Search teams" />
            <CommandList>
              <CommandEmpty>No team matches that search.</CommandEmpty>
              {sorted.map((t) => (
                <CommandItem
                  key={t.team_id}
                  value={t.team_id}
                  keywords={[t.name, t.other_names]}
                  onSelect={() => {
                    onChange(t.team_id)
                    setOpen(false)
                  }}
                >
                  <TeamStamp name={t.name} side={side} size="sm" />
                  <span className="min-w-0 flex-1 truncate font-medium">{t.name}</span>
                  <span className="text-soft">{describe(t)}</span>
                  <Check className={cn('size-4', value?.team_id !== t.team_id && 'invisible')} aria-hidden />
                </CommandItem>
              ))}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
    </div>
  )
}
