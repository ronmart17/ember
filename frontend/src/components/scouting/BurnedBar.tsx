import { ChampionIcon } from '@/components/common/ChampionIcon'
import { ChampionPicker } from '@/components/common/ChampionPicker'
import { CrossOut } from '@/components/common/CrossOut'
import { Button } from '@/components/ui/button'
import { useSeries } from '@/lib/series-context'
import { X } from 'lucide-react'

/** Champions already played this series. Predictions on the page exclude them. */
export function BurnedBar() {
  const { config, burned, setExtraBurned } = useSeries()
  const { extraBurned } = config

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
          {/* Games recorded in Live are corrected there */}
          {extraBurned.includes(name) && (
            <button
              type="button"
              aria-label={`Remove ${name}`}
              className="p-1 text-soft hover:text-graphite print:hidden"
              onClick={() => setExtraBurned(extraBurned.filter((c) => c !== name))}
            >
              <X className="size-3.5" aria-hidden />
            </button>
          )}
        </span>
      ))}
      <div className="ml-auto flex items-center gap-1">
        {extraBurned.length > 0 && (
          <Button variant="link" size="sm" onClick={() => setExtraBurned([])}>
            Clear
          </Button>
        )}
        <ChampionPicker multiple exclude={burned} onSelect={(name) => setExtraBurned([...extraBurned, name])}>
          <Button size="sm">Add champion</Button>
        </ChampionPicker>
      </div>
    </section>
  )
}
