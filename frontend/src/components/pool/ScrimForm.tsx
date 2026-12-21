import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Segmented } from '@/components/common/Segmented'
import { DateField } from '@/components/setup/DateField'
import { Button } from '@/components/ui/button'
import { today } from '@/lib/format'
import { useState } from 'react'

const COMFORT = [1, 2, 3, 4, 5].map((value) => ({ value, label: String(value) }))

export interface ScrimResult {
  played_on: string
  comfort: number
  won: boolean
}

interface ScrimFormProps {
  champion: string
  initial: Omit<ScrimResult, 'won'> & { won?: boolean }
  saving: boolean
  onSave: (result: ScrimResult) => void
  onCancel: () => void
}

/** One line. Date and comfort are filled in, so a click on the result is enough. */
export function ScrimForm({ champion, initial, saving, onSave, onCancel }: ScrimFormProps) {
  const [date, setDate] = useState<string | undefined>(initial.played_on)
  const [comfort, setComfort] = useState(initial.comfort)
  const blocked = saving || !date || date > today()
  return (
    <div role="group" aria-label={`Scrim on ${champion}`} className="flex flex-wrap items-center gap-x-4 gap-y-1">
      <span className="flex items-center gap-2">
        <ChampionIcon name={champion} size={28} />
        <span className="name text-lg">{champion}</span>
      </span>
      <span className="flex gap-1">
        {[true, false].map((won) => (
          <Button
            key={String(won)}
            size="sm"
            variant={initial.won === undefined || initial.won === won ? 'primary' : 'outline'}
            disabled={blocked}
            onClick={() => date && onSave({ played_on: date, comfort, won })}
          >
            {won ? 'Won' : 'Lost'}
          </Button>
        ))}
      </span>
      <span className="flex items-center gap-2">
        Comfort
        <Segmented size="sm" label="Comfort, 1 learning to 5 stage ready" value={comfort} options={COMFORT} onChange={setComfort} />
      </span>
      <DateField label="Scrim date" value={date} min={undefined} max={today()} onChange={setDate} />
      <Button size="sm" variant="link" onClick={onCancel}>
        Cancel
      </Button>
      {date && date > today() && <span role="alert">That date is in the future.</span>}
    </div>
  )
}
