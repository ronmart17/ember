import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { useDataInfo, useTeams } from '@/lib/queries'
import { useSeries } from '@/lib/series-context'
import { cn } from '@/lib/utils'
import { ArrowRight, Users } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { FearlessStrip } from './FearlessStrip'
import { TeamSelector } from './TeamSelector'

const dateInput =
  'num h-10 rounded-sm border border-ember-border bg-ember-surface-2 px-3 text-sm text-ember-text hover:border-ember-muted/50'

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
        icon={Users}
        title="No teams in this dataset"
        description="Build the data cache with “python -m ember_data”, or start Ember in demo mode."
        action={{ label: 'Check again', onClick: () => query.refetch() }}
      />
    )
  }

  return (
    <div className="mx-auto max-w-3xl space-y-8 py-4">
      <header>
        <h1 className="text-3xl font-bold tracking-tight">Plan your next Fearless series</h1>
        <p className="mt-2 text-balance text-ember-muted">
          Pick both teams to see who plays what, and what each player will reach for once champions start to burn.
        </p>
      </header>

      <div className="space-y-6 rounded-lg border border-ember-border bg-ember-surface p-6">
        <div className="grid grid-cols-2 gap-6">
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
            <>
              <Skeleton className="mt-7 h-20" />
              <Skeleton className="mt-7 h-20" />
            </>
          )}
        </div>

        <div className="flex flex-wrap gap-x-10 gap-y-5">
          <fieldset>
            <legend className="mb-2 text-sm font-semibold">Format</legend>
            <div className="flex rounded-sm border border-ember-border bg-ember-surface-2 p-0.5">
              {([3, 5] as const).map((bo) => (
                <button
                  key={bo}
                  type="button"
                  aria-pressed={config.bestOf === bo}
                  onClick={() => setBestOf(bo)}
                  className={cn(
                    'num h-9 rounded-[4px] px-5 text-sm font-semibold transition-colors',
                    config.bestOf === bo ? 'bg-ember-sky/15 text-ember-sky' : 'text-ember-muted hover:text-ember-text',
                  )}
                >
                  Bo{bo}
                </button>
              ))}
            </div>
          </fieldset>

          <fieldset>
            <legend className="mb-2 text-sm font-semibold">Games to include</legend>
            <div className="flex items-center gap-2">
              <input
                type="date"
                aria-label="From date"
                className={dateInput}
                min={minDate}
                max={dateTo ?? maxDate}
                value={dateFrom ?? ''}
                onChange={(e) => setWindow({ dateFrom: e.target.value || undefined, dateTo })}
              />
              <span className="text-sm text-ember-muted">to</span>
              <input
                type="date"
                aria-label="To date"
                className={dateInput}
                min={dateFrom ?? minDate}
                max={maxDate}
                value={dateTo ?? ''}
                onChange={(e) => setWindow({ dateFrom, dateTo: e.target.value || undefined })}
              />
              {dateFrom || dateTo ? (
                <Button variant="ghost" size="sm" onClick={() => setWindow({})}>
                  Use all games
                </Button>
              ) : (
                <span className="ml-1 text-xs text-ember-muted">All games</span>
              )}
            </div>
            {invalidWindow && (
              <p role="alert" className="mt-2 text-xs text-ember-opponent">
                The start date is after the end date.
              </p>
            )}
          </fieldset>
        </div>

        <Button
          variant="primary"
          size="lg"
          className="w-full"
          disabled={!ready}
          onClick={() => navigate(`/scout/${teams.opponent?.team_id}`)}
        >
          {teams.our && teams.opponent ? 'Build war plan' : 'Choose both teams to build the war plan'}
          {ready && <ArrowRight className="size-5" aria-hidden />}
        </Button>
      </div>

      <FearlessStrip />
    </div>
  )
}
