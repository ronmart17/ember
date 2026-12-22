import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Button } from '@/components/ui/button'
import { formatDate } from '@/lib/format'
import type { ScrimEntry } from '@/lib/types'
import { useState } from 'react'
import { ScrimForm, type ScrimResult } from './ScrimForm'

const SHOWN = 6

interface ScrimLogProps {
  entries: ScrimEntry[]
  saving: boolean
  onEdit: (entry: ScrimEntry, result: ScrimResult) => void
  onRemove: (entry: ScrimEntry) => void
}

export function ScrimLog({ entries, saving, onEdit, onRemove }: ScrimLogProps) {
  const [all, setAll] = useState(false)
  const [editing, setEditing] = useState<number | null>(null)
  return (
    <div>
      <h3 className="text-lg leading-6">Latest entries</h3>
      <table className="mt-1 w-full" aria-label="Scrim entries">
        <thead>
          <tr className="h-8 border-b-2 border-graphite">
            <th className="w-[14%]">Date</th>
            <th className="w-[16%]">Player</th>
            <th className="w-[24%]">Champion</th>
            <th className="w-[12%]">Result</th>
            <th className="w-[14%]">Comfort</th>
            <th><span className="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          {(all ? entries : entries.slice(0, SHOWN)).map((e) => (
            <tr key={e.id} className="h-8 border-b border-rule">
              {editing === e.id ? (
                <td colSpan={6} className="py-1">
                  <ScrimForm
                    champion={e.champion}
                    initial={e}
                    saving={saving}
                    onSave={(result) => {
                      onEdit(e, result)
                      setEditing(null)
                    }}
                    onCancel={() => setEditing(null)}
                  />
                </td>
              ) : (
                <>
                  <td>{formatDate(e.played_on)}</td>
                  <td>{e.player_name}</td>
                  <td>
                    <span className="flex items-center gap-2">
                      <ChampionIcon name={e.champion} />
                      {e.champion}
                    </span>
                  </td>
                  <td>{e.won ? 'Won' : 'Lost'}</td>
                  <td>{e.comfort} of 5</td>
                  <td className="text-right">
                    <Button size="sm" variant="link" aria-label={`Edit ${e.champion}, ${e.player_name}`} onClick={() => setEditing(e.id)}>
                      Edit
                    </Button>
                    <Button
                      size="sm"
                      variant="link"
                      disabled={saving}
                      aria-label={`Remove ${e.champion}, ${e.player_name}`}
                      onClick={() => onRemove(e)}
                    >
                      Remove
                    </Button>
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {entries.length > SHOWN && (
        <Button size="sm" variant="link" className="mt-1 px-0" onClick={() => setAll(!all)}>
          {all ? 'Show fewer' : `Show all ${entries.length}`}
        </Button>
      )}
    </div>
  )
}
