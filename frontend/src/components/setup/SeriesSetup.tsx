import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Button } from '@/components/ui/button'
import { SketchLines } from '@/components/ui/skeleton'
import { useDataInfo, useTeams } from '@/lib/queries'
import { useSeries } from '@/lib/series-context'
import { cn } from '@/lib/utils'
import { useNavigate } from 'react-router-dom'
import { DateField } from './DateField'
import { FearlessTable } from './FearlessTable'
import { HeadToHead } from './HeadToHead'
import { MetaPulse } from './MetaPulse'
import { TeamSelector } from './TeamSelector'

export function SeriesSetup() {
  const { config, teams, setTeam, setBestOf, setWindow } = useSeries()
  const navigate = useNavigate()
  const query = useTeams()
  const { data: info } = useDataInfo()
  const { dateFrom, dateTo } = config
  const minDate = info?.first_game.slice(0, 10)
  const maxDate = info?.last_game.slice(0, 10)
  const invalidWindow = Boolean(dateFrom && dateTo && dateFrom > dateTo)
  const ready = teams.our && teams.opponent && !invalidWindow

  if (query.isError) {
    return <ErrorState title="Teams could not be loaded" error={query.error} onRetry={() => query.refetch()} />
  }
  if (query.data?.teams.length === 0) {
    return (
      <EmptyState
        title="No teams in this dataset"
        description="Build the data cache with “python -m ember_data”, or start Ember in demo mode."
        action={{ label: 'Check again', onClick: () => query.refetch() }}
      />
    )
  }

  return (
    <>
      <h1 className="text-[40px] leading-[48px] font-extrabold">Plan your next Fearless series</h1>
      <p className="mt-1 text-base text-soft">
        Choose both teams to see who plays what, and what is left once champions are crossed off.
      </p>

      <div className="mt-6 grid grid-cols-[3fr_2fr]">
        <div className="space-y-6 border-r border-rule-strong pr-10">
          {query.data ? (
            <>
              <TeamSelector
                side="our"
                label="Our team"
                teams={query.data.teams.filter((t) => t.team_id !== config.teamIds.opponent)}
                value={teams.our}
                onChange={(id) => setTeam('our', id)}
              />
              <TeamSelector
                side="opponent"
                label="Opponent"
                teams={query.data.teams.filter((t) => t.team_id !== config.teamIds.our)}
                value={teams.opponent}
                onChange={(id) => setTeam('opponent', id)}
              />
            </>
          ) : (
            <SketchLines rows={10} />
          )}

          <div className="flex gap-14">
            <fieldset>
              <legend className="name text-base leading-6">Format</legend>
              <div className="mt-2 flex">
                {([3, 5] as const).map((bo) => (
                  <button
                    key={bo}
                    type="button"
                    aria-pressed={config.bestOf === bo}
                    onClick={() => setBestOf(bo)}
                    className={cn(
                      'h-9 border border-graphite px-4 first:border-r-0',
                      config.bestOf === bo ? 'bg-graphite font-semibold text-sheet' : 'bg-sheet hover:bg-desk',
                    )}
                  >
                    Best of {bo}
                  </button>
                ))}
              </div>
            </fieldset>

            <fieldset>
              <legend className="name text-base leading-6">Games to include</legend>
              <div className="mt-2 flex items-center gap-3">
                <DateField
                  label="From date"
                  value={dateFrom}
                  min={minDate}
                  max={dateTo ?? maxDate}
                  onChange={(iso) => setWindow({ dateFrom: iso, dateTo })}
                />
                <span className="text-soft">to</span>
                <DateField
                  label="To date"
                  value={dateTo}
                  min={dateFrom ?? minDate}
                  max={maxDate}
                  onChange={(iso) => setWindow({ dateFrom, dateTo: iso })}
                />
              </div>
              <p className="mt-2 text-soft" role={invalidWindow ? 'alert' : undefined}>
                {invalidWindow ? (
                  <strong className="text-graphite">The start date is after the end date.</strong>
                ) : dateFrom || dateTo ? (
                  <button type="button" className="text-ballpoint underline underline-offset-2" onClick={() => setWindow({})}>
                    Use all games
                  </button>
                ) : (
                  'Leave empty to use all games'
                )}
              </p>
            </fieldset>
          </div>

          <Button
            variant="primary"
            size="lg"
            disabled={!ready}
            onClick={() => navigate(`/scout/${teams.opponent?.team_id}`)}
          >
            {teams.our && teams.opponent ? 'Build war plan' : 'Choose both teams to build the war plan'}
          </Button>
        </div>

        <div className="space-y-6 pl-10">
          <FearlessTable />
          <MetaPulse />
        </div>
      </div>

      {teams.our && teams.opponent && !invalidWindow && (
        <HeadToHead our={teams.our} opponent={teams.opponent} window={{ dateFrom, dateTo }} />
      )}
    </>
  )
}
