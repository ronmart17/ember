import { EmptyState } from '@/components/common/EmptyState'
import { PageStatus } from '@/components/common/PageStatus'
import { Segmented } from '@/components/common/Segmented'
import { Button } from '@/components/ui/button'
import { SketchLines } from '@/components/ui/skeleton'
import { useDataInfo, useTeams } from '@/lib/queries'
import { useSeries } from '@/lib/use-series'
import { useNavigate } from 'react-router-dom'
import { DateField } from './DateField'
import { FearlessTable } from './FearlessTable'
import { HeadToHead } from './HeadToHead'
import { MetaPulse } from './MetaPulse'
import { TeamSelector } from './TeamSelector'

/** One per dataset: whichever has both teams is offered */
const EXAMPLES = [
  ['Cloud9 Kia', 'Team Liquid Alienware'],
  ['Phoenix Rising', 'Dire Wolves'],
]

export function SeriesSetup() {
  const { config, teams, setTeam, startExample, setBestOf, setWindow } = useSeries()
  const navigate = useNavigate()
  const query = useTeams()
  const { data: info } = useDataInfo()
  const { dateFrom, dateTo } = config
  const minDate = info?.first_game.slice(0, 10)
  const maxDate = info?.last_game.slice(0, 10)
  const invalidWindow = Boolean(dateFrom && dateTo && dateFrom > dateTo)
  const ready = teams.our && teams.opponent && !invalidWindow

  const example = EXAMPLES.map((names) => names.map((name) => query.data?.teams.find((t) => t.name === name))).find((pair) =>
    pair.every(Boolean),
  )
  // With nothing chosen, the example is the way in
  const leadWithExample = Boolean(example) && !teams.our && !teams.opponent
  const tryExample = () => {
    const [our, opponent] = example ?? []
    if (!our || !opponent) return
    startExample(our.team_id, opponent.team_id, 5)
    navigate('/simulator')
  }

  if (query.isError) return <PageStatus title="Plan your next Fearless series" query={query} />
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
              <div className="mt-2">
                <Segmented
                  label="Format"
                  value={config.bestOf}
                  options={[
                    { value: 3, label: 'Best of 3' },
                    { value: 5, label: 'Best of 5' },
                  ]}
                  onChange={setBestOf}
                />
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

          <div className="flex flex-wrap items-center gap-3">
            <Button
              variant={leadWithExample ? 'outline' : 'primary'}
              size="lg"
              disabled={!ready}
              onClick={() => navigate(`/scout/${teams.opponent?.team_id}`)}
            >
              {teams.our && teams.opponent ? 'Build war plan' : 'Choose both teams to build the war plan'}
            </Button>
            {/* Only before there is a series, so it never replaces one */}
            {example && !(teams.our && teams.opponent) && (
              <Button variant={leadWithExample ? 'primary' : 'outline'} size="lg" onClick={tryExample}>
                Try an example series
              </Button>
            )}
          </div>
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
