import { ChampionIcon } from '@/components/common/ChampionIcon'
import { ChampionPicker } from '@/components/common/ChampionPicker'
import { Segmented } from '@/components/common/Segmented'
import { Button } from '@/components/ui/button'
import { Tip } from '@/components/ui/tooltip'
import { plural } from '@/lib/format'
import { useChampions, useDataInfo } from '@/lib/queries'
import { useSeries, useSeriesPlan } from '@/lib/series-context'
import type { PatchChange } from '@/lib/types'
import { X } from 'lucide-react'

/** Buffs and nerfs the coach read in the patch notes. Kept for the patch they were written on. */
export function PatchChanges() {
  const { config, setPatchChanges } = useSeries()
  const { data: info } = useDataInfo()
  const { neverPicked } = useChampions()
  if (!info) return null

  const patch = info.latest_patch
  const changes = config.patchChanges.filter((c) => c.patch === patch)
  const update = (champion: string, change: Partial<PatchChange>) =>
    setPatchChanges(patch, changes.map((c) => (c.champion === champion ? { ...c, ...change } : c)))

  return (
    <div>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-lg leading-6">Patch changes in {patch}</h2>
          <p className="text-[13px] text-soft">Coach input, not validated</p>
        </div>
        <ChampionPicker
          exclude={[...changes.map((c) => c.champion), ...neverPicked]}
          onSelect={(champion) => setPatchChanges(patch, [...changes, { champion, direction: 'buff', strength: 'light' }])}
        >
          <Button size="sm">Add change</Button>
        </ChampionPicker>
      </div>
      {changes.length === 0 ? (
        <p className="mt-2 text-soft">
          Mark a buff or a nerf and every player's chances on that champion move a little. It fades as games on this patch
          show what teams really do.
        </p>
      ) : (
        <ul className="mt-2 max-h-56 overflow-y-auto">
          {changes.map((c) => (
            <li key={c.champion} className="border-t border-rule py-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <ChampionIcon name={c.champion} />
                <span className="min-w-20 flex-1 truncate font-medium">{c.champion}</span>
                <Segmented
                  size="sm"
                  label={`Direction for ${c.champion}`}
                  value={c.direction}
                  options={[
                    { value: 'buff', label: 'Buff' },
                    { value: 'nerf', label: 'Nerf' },
                  ]}
                  onChange={(direction) => update(c.champion, { direction })}
                />
                <Segmented
                  size="sm"
                  label={`Strength for ${c.champion}`}
                  value={c.strength}
                  options={[
                    { value: 'light', label: 'Light' },
                    { value: 'strong', label: 'Strong' },
                  ]}
                  onChange={(strength) => update(c.champion, { strength })}
                />
                <button
                  type="button"
                  aria-label={`Remove patch change for ${c.champion}`}
                  className="p-1 text-soft hover:text-graphite"
                  onClick={() => setPatchChanges(patch, changes.filter((o) => o.champion !== c.champion))}
                >
                  <X className="size-3.5" aria-hidden />
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** What the coach's patch changes are doing to the numbers on the page. */
export function PatchNotes() {
  const { data } = useSeriesPlan()
  if (!data?.adjustments.length) return null
  return (
    <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1">
      {data.adjustments.map((a) => (
        <Tip
          key={a.champion}
          content={
            <>
              <p>
                Chances multiplied by {a.multiplier.toFixed(2)}, then rescaled to add up to 100%. Coach input, not
                validated.
              </p>
              <p>
                Fades with every game: picked or banned in {plural(a.games_seen, 'game')} on patch {data.patch} so far.
              </p>
            </>
          }
        >
          <p tabIndex={0} className="note">
            {a.champion} {a.direction === 'buff' ? 'buffed' : 'nerfed'} in {data.patch}, adjusted{' '}
            {a.direction === 'buff' ? 'up' : 'down'}
          </p>
        </Tip>
      ))}
      <span className="text-[13px] text-soft">Coach input, not validated</span>
    </div>
  )
}
