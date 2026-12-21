import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from '@/components/ui/command'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { useChampions } from '@/lib/queries'
import { type ReactNode, useState } from 'react'

interface ChampionPickerProps {
  /** The button that opens the list */
  children: ReactNode
  exclude: string[]
  onSelect: (champion: string) => void
  /** Stay open to add several in a row */
  multiple?: boolean
}

export function ChampionPicker({ children, exclude, onSelect, multiple }: ChampionPickerProps) {
  const [open, setOpen] = useState(false)
  const { names } = useChampions()
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>{children}</PopoverTrigger>
      <PopoverContent align="end" className="w-72">
        <Command label="Search champions">
          <CommandInput placeholder="Search champions" />
          <CommandList>
            <CommandEmpty>No champion matches that search.</CommandEmpty>
            {names
              .filter((n) => !exclude.includes(n))
              .map((name) => (
                <CommandItem
                  key={name}
                  value={name}
                  onSelect={() => {
                    onSelect(name)
                    if (!multiple) setOpen(false)
                  }}
                >
                  <ChampionIcon name={name} />
                  {name}
                </CommandItem>
              ))}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  )
}
