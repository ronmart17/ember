import { cn } from '@/lib/utils'

interface SegmentedProps<T extends string | number> {
  label: string
  value: T
  options: { value: T; label: string }[]
  onChange: (value: T) => void
  size?: 'sm' | 'md'
}

/** A choice between a few options, all visible. */
export function Segmented<T extends string | number>({ label, value, options, onChange, size = 'md' }: SegmentedProps<T>) {
  return (
    <div role="group" aria-label={label} className="flex">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            '-ml-px border border-graphite whitespace-nowrap first:ml-0',
            size === 'sm' ? 'h-7 px-2.5 text-[13px]' : 'h-9 px-4',
            value === o.value ? 'bg-graphite font-semibold text-sheet' : 'bg-sheet hover:bg-desk',
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}
