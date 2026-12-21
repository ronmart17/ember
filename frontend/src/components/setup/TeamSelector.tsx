import { TeamLogo } from '@/components/common/TeamLogo'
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
    <div className="min-w-0">
      <span
        id={labelId}
        className={cn('mb-2 block text-sm font-semibold', side === 'our' ? 'text-ember-sky' : 'text-ember-opponent')}
      >
        {label}
      </span>
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger
          id={`${side}-team`}
          aria-labelledby={`${labelId} ${side}-team`}
          className={cn(
            'flex h-20 w-full items-center gap-4 rounded-md border bg-ember-surface-2 px-4 text-left transition-colors',
            side === 'our'
              ? 'border-ember-border hover:border-ember-sky/50 data-[state=open]:border-ember-sky'
              : 'border-ember-border hover:border-ember-opponent/50 data-[state=open]:border-ember-opponent',
          )}
        >
          {value ? (
            <>
              <TeamLogo name={value.name} side={side} large />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-base font-semibold">{value.name}</span>
                <span className="block truncate text-xs text-ember-muted">{describe(value)}</span>
              </span>
            </>
          ) : (
            <span className="flex-1 text-sm text-ember-muted">Choose a team</span>
          )}
          <ChevronsUpDown className="size-4 shrink-0 text-ember-muted" aria-hidden />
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
                  <TeamLogo name={t.name} side={side} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium">{t.name}</span>
                    <span className="block truncate text-xs text-ember-muted">{describe(t)}</span>
                  </span>
                  {value?.team_id === t.team_id && <Check className="size-4 text-ember-sky" aria-label="Selected" />}
                </CommandItem>
              ))}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
    </div>
  )
}
