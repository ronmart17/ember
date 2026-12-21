import { ChampionIcon } from '@/components/common/ChampionIcon'
import { CrossOut } from '@/components/common/CrossOut'
import { Button } from '@/components/ui/button'
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from '@/components/ui/command'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { useChampions } from '@/lib/queries'
import { useSeries } from '@/lib/series-context'
import { X } from 'lucide-react'

/** Champions already played this series. Predictions on the page exclude them. */
export function BurnedBar() {
  const { config, setBurned } = useSeries()
  const { names } = useChampions()
  const { burned } = config

  return (
    <section
      aria-label="Champions burned this series"
      className="flex min-h-12 flex-wrap items-center gap-x-5 gap-y-1 border-y border-graphite py-1.5"
    >
      <h2 className="text-base">
        Burned this series{burned.length > 0 && <span className="ml-2 text-marker">{burned.length}</span>}
      </h2>
      {burned.length === 0 && (
        <p className="text-soft">Nothing crossed off yet. Add what was played and the predictions update.</p>
      )}
      {burned.map((name) => (
        <span key={name} className="flex items-center gap-2">
          <ChampionIcon name={name} className="opacity-60 grayscale" />
          <CrossOut burned>{name}</CrossOut>
          <button
            type="button"
            aria-label={`Remove ${name}`}
            className="p-1 text-soft hover:text-graphite print:hidden"
            onClick={() => setBurned(burned.filter((c) => c !== name))}
          >
            <X className="size-3.5" aria-hidden />
          </button>
        </span>
      ))}
      <div className="ml-auto flex items-center gap-1">
        {burned.length > 0 && (
          <Button variant="link" size="sm" onClick={() => setBurned([])}>
            Clear
          </Button>
        )}
        <Popover>
          <PopoverTrigger asChild>
            <Button size="sm">Add champion</Button>
          </PopoverTrigger>
          <PopoverContent align="end" className="w-72">
            <Command label="Search champions">
              <CommandInput placeholder="Search champions" />
              <CommandList>
                <CommandEmpty>No champion matches that search.</CommandEmpty>
                {names
                  .filter((n) => !burned.includes(n))
                  .map((name) => (
                    <CommandItem key={name} value={name} onSelect={() => setBurned([...burned, name])}>
                      <ChampionIcon name={name} />
                      {name}
                    </CommandItem>
                  ))}
              </CommandList>
            </Command>
          </PopoverContent>
        </Popover>
      </div>
    </section>
  )
}
