import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Button } from '@/components/ui/button'
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from '@/components/ui/command'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { useChampions } from '@/lib/queries'
import { useSeries } from '@/lib/series-context'
import { AnimatePresence, motion } from 'framer-motion'
import { Flame, Plus, X } from 'lucide-react'

/** Champions already played this series. Predictions on the page exclude them. */
export function BurnedBar() {
  const { config, setBurned } = useSeries()
  const { names } = useChampions()
  const { burned } = config

  return (
    <section
      aria-label="Champions burned this series"
      className="flex min-h-14 flex-wrap items-center gap-2 rounded-md border border-ember-border bg-ember-surface px-4 py-2.5"
    >
      <Flame className="size-4 text-ember-fire" aria-hidden />
      <h2 className="text-sm font-semibold">Burned this series</h2>
      {burned.length === 0 && (
        <p className="text-sm text-ember-muted">Nothing yet. Add what was played and the predictions update.</p>
      )}
      <AnimatePresence initial={false}>
        {burned.map((name) => (
          <motion.span
            key={name}
            layout
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.8 }}
            className="flex items-center gap-2 rounded-sm border border-ember-fire/40 bg-ember-fire/10 py-0.5 pr-1 pl-0.5 text-xs font-medium"
          >
            <ChampionIcon name={name} size={24} className="grayscale" />
            {name}
            <button
              type="button"
              aria-label={`Remove ${name}`}
              className="rounded-sm p-1 text-ember-muted hover:text-ember-text"
              onClick={() => setBurned(burned.filter((c) => c !== name))}
            >
              <X className="size-3" aria-hidden />
            </button>
          </motion.span>
        ))}
      </AnimatePresence>
      <div className="ml-auto flex items-center gap-1">
        {burned.length > 0 && (
          <Button variant="ghost" size="sm" onClick={() => setBurned([])}>
            Clear
          </Button>
        )}
        <Popover>
          <PopoverTrigger asChild>
            <Button size="sm">
              <Plus className="size-3.5" aria-hidden />
              Add champion
            </Button>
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
                      <ChampionIcon name={name} size={24} />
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
