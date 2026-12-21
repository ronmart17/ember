import { ChampionIcon } from '@/components/common/ChampionIcon'
import { ChampionPicker } from '@/components/common/ChampionPicker'
import { ErrorState } from '@/components/common/ErrorState'
import { Segmented } from '@/components/common/Segmented'
import { RoleName } from '@/components/scouting/marks'
import { Button, LinkButton } from '@/components/ui/button'
import { SketchLines } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import { api } from '@/lib/api'
import { plural, today } from '@/lib/format'
import { usePredictions, useScrimChange, useScrims } from '@/lib/queries'
import type { PlayerPool, ScrimCsvRow, ScrimEntry, ScrimInput, TeamSummary } from '@/lib/types'
import { useRef, useState } from 'react'
import { ScrimForm } from './ScrimForm'
import { ScrimImport } from './ScrimImport'
import { ScrimLog } from './ScrimLog'
import { ScrimPool } from './ScrimPool'

const SUGGESTIONS = 6
const DEFAULT_COMFORT = 3
const WEIGHTS = [
  { value: 0, label: 'Nothing', unit: '' },
  { value: 0.25, label: 'A quarter', unit: 'of an official game' },
  { value: 0.5, label: 'Half', unit: 'an official game' },
  { value: 1, label: 'One', unit: 'official game' },
]
const NONE: string[] = []

/** Excel still saves CSV in the Windows alphabet, which breaks accents when read as UTF-8 */
async function readText(file: File) {
  const bytes = await file.arrayBuffer()
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes)
  } catch {
    return new TextDecoder('windows-1252').decode(bytes)
  }
}

const toInput = ({ player_id, champion, played_on, won, comfort }: ScrimEntry): ScrimInput => ({
  player_id, champion, played_on, won, comfort,
})

/** Private practice results: two clicks to add one, and what they change. */
export function ScrimLedger({ team, players }: { team: TeamSummary; players: PlayerPool[] }) {
  const id = team.team_id
  const { data, isError, error, refetch } = useScrims(id)
  const predictions = usePredictions(id, NONE, true)
  // One mutation for everything, so its error and pending state cover the whole ledger
  const change = useScrimChange((run: () => Promise<unknown>) => run())
  const fileInput = useRef<HTMLInputElement>(null)
  const [entering, setEntering] = useState<{ playerId: string; champion: string } | null>(null)
  const [date, setDate] = useState(today)
  const [bench, setBench] = useState(false)
  const [done, setDone] = useState<{ text: string; undo: () => Promise<unknown> } | null>(null)
  const [file, setFile] = useState<{ name: string; csv: string; rows: ScrimCsvRow[] } | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)

  /** Runs a change and offers to undo it. */
  const save = <T,>(run: () => Promise<T>, after: (result: T) => NonNullable<typeof done>) => {
    setDone(null)
    change.mutate(async () => setDone(after(await run())))
  }

  const add = (entry: ScrimInput, playerName: string) =>
    save(
      () => api.addScrims(id, [entry]),
      ({ ids }) => ({
        text: `Saved: ${playerName} ${entry.won ? 'won' : 'lost'} on ${entry.champion}.`,
        undo: () => api.deleteScrims(id, ids),
      }),
    )

  const openFile = async (chosen: File) => {
    setFile(null)
    setFileError(null)
    try {
      const csv = await readText(chosen)
      const { rows } = await api.previewScrims(id, csv)
      setFile({ name: chosen.name, csv, rows })
    } catch (e) {
      setFileError(e instanceof Error ? e.message : 'The file could not be read')
    }
  }

  const lineup = players.filter((p) => p.in_lineup)
  const others = players.filter((p) => !p.in_lineup)
  const shown = bench || lineup.length === 0 ? players : lineup

  const suggestions = (playerId: string) => {
    const practised = data?.entries.filter((e) => e.player_id === playerId).map((e) => e.champion) ?? []
    const likely = predictions.data?.players.find((p) => p.player_id === playerId)?.predictions.map((c) => c.champion) ?? []
    return [...new Set([...practised, ...likely])].slice(0, SUGGESTIONS)
  }

  return (
    <section id="scrim-ledger" aria-labelledby="scrim-heading" className="scroll-mt-4 space-y-5 print:hidden">
      <header className="flex items-end justify-between gap-6">
        <div>
          <h2 id="scrim-heading" className="text-2xl leading-8">
            Scrim ledger
          </h2>
          <p className="text-soft">Your scrims, not validated. Kept on this computer only.</p>
        </div>
        <div className="flex items-center gap-2">
          <LinkButton size="sm" variant="link" href={api.scrimFileUrl(id, 'template')} download>
            CSV template
          </LinkButton>
          <Button size="sm" onClick={() => fileInput.current?.click()}>
            Import CSV
          </Button>
          <input
            ref={fileInput}
            type="file"
            accept=".csv,text/csv"
            aria-label="CSV file with scrims"
            className="hidden"
            onChange={(e) => {
              const chosen = e.target.files?.[0]
              e.target.value = '' // so the same file can be chosen again once fixed
              if (chosen) void openFile(chosen)
            }}
          />
          {data && data.entries.length > 0 && (
            <LinkButton size="sm" href={api.scrimFileUrl(id, 'export')} download>
              Export CSV
            </LinkButton>
          )}
        </div>
      </header>

      {fileError && (
        <p role="alert" className="border border-graphite px-3 py-2">
          <strong className="font-semibold">Nothing was imported.</strong> {fileError}.
        </p>
      )}
      {file && (
        <ScrimImport
          file={file.name}
          rows={file.rows}
          saving={change.isPending}
          onCancel={() => setFile(null)}
          onImport={(repeats) =>
            save(
              () => api.importScrims(id, file.csv, repeats),
              ({ ids }) => {
                setFile(null)
                return { text: `Imported ${plural(ids.length, 'scrim')}.`, undo: () => api.deleteScrims(id, ids) }
              },
            )
          }
        />
      )}

      {isError ? (
        <ErrorState title="The scrim ledger could not be loaded" error={error} onRetry={() => refetch()} />
      ) : !data ? (
        <SketchLines rows={8} />
      ) : (
        <>
          <div>
            <table className="w-full table-fixed" aria-label="Add a scrim">
              <thead>
                <tr className="h-8 border-b-2 border-graphite">
                  <th className="w-[20%]">Player</th>
                  <th>Add a scrim: choose the champion, then the result</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((p) => (
                  <tr key={p.player_id} className="h-11 border-b border-rule">
                    <td className="truncate">
                      <span className="font-medium">{p.player_name}</span>{' '}
                      <span className="text-[13px] text-soft">
                        <RoleName role={p.role} />
                      </span>
                    </td>
                    <td>
                      {entering?.playerId === p.player_id ? (
                        <ScrimForm
                          champion={entering.champion}
                          initial={{ played_on: date, comfort: DEFAULT_COMFORT }}
                          saving={change.isPending}
                          onCancel={() => setEntering(null)}
                          onSave={(result) => {
                            setDate(result.played_on) // a block is usually entered in one go
                            setEntering(null)
                            add({ player_id: p.player_id, champion: entering.champion, ...result }, p.player_name)
                          }}
                        />
                      ) : (
                        <span className="flex items-center gap-1.5">
                          {suggestions(p.player_id).map((champion) => (
                            <Tip key={champion} content={champion}>
                              <button
                                type="button"
                                aria-label={`Add a scrim on ${champion} for ${p.player_name}`}
                                onClick={() => setEntering({ playerId: p.player_id, champion })}
                              >
                                <ChampionIcon name={champion} size={28} />
                              </button>
                            </Tip>
                          ))}
                          <ChampionPicker exclude={NONE} onSelect={(champion) => setEntering({ playerId: p.player_id, champion })}>
                            <button
                              type="button"
                              aria-label={`Another champion for ${p.player_name}`}
                              className="h-7 px-1.5 text-ballpoint underline underline-offset-2 hover:text-graphite"
                            >
                              Other
                            </button>
                          </ChampionPicker>
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-2 flex min-h-8 items-center gap-6">
              {lineup.length > 0 && others.length > 0 && (
                <Button size="sm" variant="link" className="px-0" onClick={() => setBench(!bench)}>
                  {bench ? 'Hide the bench' : `Show ${plural(others.length, 'other player')}`}
                </Button>
              )}
              <p role="status">
                {done && (
                  <>
                    {done.text}{' '}
                    <Button
                      size="sm"
                      variant="link"
                      disabled={change.isPending}
                      onClick={() => {
                        const { undo } = done
                        setDone(null)
                        change.mutate(undo)
                      }}
                    >
                      Undo
                    </Button>
                  </>
                )}
              </p>
              {change.isError && (
                <p role="alert">
                  <strong className="font-semibold">Not saved.</strong> {change.error.message}.
                </p>
              )}
              <span className="ml-auto flex items-center gap-2">
                <Tip content="Official games that one scrim at comfort 3 is worth. Comfort 1 is worth a third of that, comfort 5 five thirds, and older scrims fade like official games. A guess, not a measurement.">
                  <span tabIndex={0}>A scrim counts as</span>
                </Tip>
                <Segmented
                  size="sm"
                  label="Official games per scrim"
                  value={data.weight}
                  options={WEIGHTS}
                  onChange={(weight) => {
                    setDone(null)
                    change.mutate(() => api.setScrimWeight(id, weight))
                  }}
                />
                {WEIGHTS.find((w) => w.value === data.weight)?.unit}
              </span>
            </div>
          </div>

          {data.entries.length === 0 ? (
            <p className="text-soft">
              No scrims yet. Once you add some, this sheet shows what your players are ready for that opponents have not seen.
            </p>
          ) : (
            <>
              <ScrimPool rows={data.pool} players={players} />
              <ScrimLog
                entries={data.entries}
                saving={change.isPending}
                onEdit={(entry, result) =>
                  save(
                    () => api.updateScrim(id, entry.id, { ...toInput(entry), ...result }),
                    () => ({
                      text: `Changed ${entry.champion} for ${entry.player_name}.`,
                      undo: () => api.updateScrim(id, entry.id, toInput(entry)),
                    }),
                  )
                }
                onRemove={(entry) =>
                  save(
                    () => api.deleteScrims(id, [entry.id]),
                    () => ({
                      text: `Removed ${entry.champion} for ${entry.player_name}.`,
                      undo: () => api.addScrims(id, [toInput(entry)]),
                    }),
                  )
                }
              />
            </>
          )}
        </>
      )}
    </section>
  )
}
