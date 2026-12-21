import { isoToUs, usToIso } from '@/lib/format'
import { cn } from '@/lib/utils'
import { CalendarDays } from 'lucide-react'
import { useRef, useState } from 'react'

interface DateFieldProps {
  label: string
  value: string | undefined
  min: string | undefined
  max: string | undefined
  onChange: (iso: string | undefined) => void
}

/** US-format date. The native input follows the computer's locale, so it only provides the calendar. */
export function DateField({ label, value, min, max, onChange }: DateFieldProps) {
  const picker = useRef<HTMLInputElement>(null)
  const [draft, setDraft] = useState<string | null>(null)
  const text = draft ?? (value ? isoToUs(value) : '')
  const invalid = draft !== null && draft !== '' && usToIso(draft) === null

  return (
    <div className={cn('relative flex h-9 w-36 items-center border-b', invalid ? 'border-graphite border-dashed' : 'border-graphite')}>
      <input
        type="text"
        inputMode="numeric"
        aria-label={label}
        aria-invalid={invalid}
        title={invalid ? 'Use month/day/year, for example 03/01/2026' : undefined}
        placeholder="mm/dd/yyyy"
        className="h-full min-w-0 flex-1 bg-transparent placeholder:text-soft"
        value={text}
        onChange={(e) => {
          const next = e.target.value
          setDraft(next)
          if (next === '') onChange(undefined)
          const iso = usToIso(next)
          if (iso) onChange(iso)
        }}
        onBlur={() => !invalid && setDraft(null)}
      />
      <button
        type="button"
        aria-label={`${label}, open calendar`}
        className="p-1 text-soft hover:text-graphite"
        onClick={() => picker.current?.showPicker()}
      >
        <CalendarDays className="size-4" aria-hidden />
      </button>
      <input
        ref={picker}
        type="date"
        tabIndex={-1}
        aria-hidden
        className="pointer-events-none absolute bottom-0 left-0 size-px opacity-0"
        value={value ?? ''}
        min={min}
        max={max}
        onChange={(e) => {
          setDraft(null)
          onChange(e.target.value || undefined)
        }}
      />
    </div>
  )
}
