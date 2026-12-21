import { Button } from '@/components/ui/button'
import { formatDate, plural } from '@/lib/format'
import type { ScrimCsvRow } from '@/lib/types'
import { useState } from 'react'

interface ScrimImportProps {
  file: string
  rows: ScrimCsvRow[]
  saving: boolean
  onImport: (includeDuplicates: boolean) => void
  onCancel: () => void
}

/** What a CSV would add. Nothing is saved until the coach says so. */
export function ScrimImport({ file, rows, saving, onImport, onCancel }: ScrimImportProps) {
  const [repeats, setRepeats] = useState(false)
  const wrong = rows.filter((r) => r.error)
  const repeated = rows.filter((r) => r.duplicate)
  const fresh = rows.length - wrong.length - repeated.length
  const total = fresh + (repeats ? repeated.length : 0)

  return (
    <section aria-label="Import preview" className="border border-graphite bg-sheet p-4">
      <h3 className="text-lg leading-6">{file}</h3>
      <p>
        {rows.length === 0
          ? 'There are no scrims in this file.'
          : [
              `${plural(fresh, 'new scrim')}`,
              repeated.length > 0 && `${repeated.length} already in the ledger`,
              wrong.length > 0 && `${plural(wrong.length, 'row')} with a problem, left out`,
            ]
              .filter(Boolean)
              .join('. ') + '.'}{' '}
        Nothing is saved yet.
      </p>
      {rows.length > 0 && (
        <div className="mt-2 max-h-64 overflow-y-auto border-y border-rule-strong" tabIndex={0} role="region" aria-label="Rows in the file">
          <table className="w-full">
            <thead className="sr-only">
              <tr>
                <th>Line</th>
                <th>Scrim</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {/* Problems first: they are what needs a look */}
              {[...wrong, ...rows.filter((r) => !r.error)].map((r) => (
                <tr key={r.line} className="border-b border-rule">
                  <td className="w-20 py-1 text-soft">Line {r.line}</td>
                  <td className="py-1">
                    {r.entry
                      ? `${formatDate(r.entry.played_on)}, ${r.player_name}, ${r.entry.champion}, ${r.entry.won ? 'won' : 'lost'}, comfort ${r.entry.comfort}`
                      : r.text}
                  </td>
                  <td className="w-[45%] py-1">
                    {r.error ? <strong className="font-semibold">{r.error}</strong> : r.duplicate ? 'Already in the ledger' : 'New'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="mt-3 flex items-center gap-4">
        {total > 0 && (
          <Button variant="primary" disabled={saving} onClick={() => onImport(repeats)}>
            Import {plural(total, 'scrim')}
          </Button>
        )}
        <Button onClick={onCancel}>{total > 0 ? 'Cancel' : 'Close'}</Button>
        {repeated.length > 0 && (
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={repeats} onChange={(e) => setRepeats(e.target.checked)} />
            Also import the {repeated.length} already there
          </label>
        )}
      </div>
    </section>
  )
}
