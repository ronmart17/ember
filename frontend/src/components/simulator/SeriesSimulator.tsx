import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { PageStatus } from '@/components/common/PageStatus'
import { Button } from '@/components/ui/button'
import { Tip } from '@/components/ui/tooltip'
import { percent, plural } from '@/lib/format'
import { useTeams } from '@/lib/queries'
import { isOver, sideOf } from '@/lib/series'
import { asUsual, biggestGain, planCost } from '@/lib/plan'
import { useSeries, useSeriesPlan } from '@/lib/use-series'
import type { SimulateResponse } from '@/lib/types'
import { Printer } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BurnForecast } from './BurnForecast'
import { GameSheet } from './GameSheet'
import { PatchNotes } from './PatchChanges'
import { PlanTag } from './PlanItems'
import { PoolHealth } from './PoolHealth'
import { WhatIf } from './WhatIf'

export function SeriesSimulator() {
  const { config, locks, teams, setLocks } = useSeries()
  const navigate = useNavigate()
  const query = useTeams()
  const { data, base, isError, error, refetch, isFetching } = useSeriesPlan()
  const [open, setOpen] = useState(false)

  if (query.isPending || query.isError) return <PageStatus title="War plan" query={query} />
  if (!teams.our || !teams.opponent) {
    return (
      <EmptyState
        title="No series to simulate yet"
        description="Choose both teams and Ember plans every game of the series."
        action={{ label: 'Choose teams', onClick: () => navigate('/') }}
      />
    )
  }
  if (isOver(config)) {
    return (
      <EmptyState
        title="This series is over"
        description="There is no game left to plan. The full series is on the Live sheet."
        action={{ label: 'Open the Live sheet', onClick: () => navigate('/live') }}
      />
    )
  }

  const names = { our: teams.our.name, opponent: teams.opponent.name }
  const playerName = (id: string) => data?.pool_health.find((p) => p.player_id === id)?.player_name ?? 'They'
  const games = Array.from({ length: config.bestOf }, (_, i) => i + 1)

  return (
    <div className="war-plan space-y-5">
      <header className="flex items-start justify-between gap-6">
        <div className="min-w-0">
          <h1 className="text-[40px] leading-11 font-extrabold">War plan</h1>
          <p className="mt-1">
            <span className="font-semibold text-ballpoint">{names.our}</span> against{' '}
            <span className="font-semibold">{names.opponent}</span>, best of {config.bestOf}.{' '}
            <span className="text-soft" role="status">
              {isError
                ? 'Not simulated'
                : isFetching || !data
                  ? 'Simulating the series'
                  : `${data.n_sims.toLocaleString('en-US')} series simulated in ${data.elapsed_s.toFixed(1)} s`}
            </span>
          </p>
          {data && data.scrims_used > 0 && (
            <p className="mt-1 text-soft">
              Counts {plural(data.scrims_used, 'scrim')} from your ledger, not validated. {names.opponent} does not know them,
              so it bans on official games only.
            </p>
          )}
        </div>
        <div className="flex gap-2">
          <Button onClick={() => globalThis.print()} disabled={!data}>
            <Printer className="size-4" aria-hidden />
            Print war plan
          </Button>
          <Button aria-expanded={open} aria-controls="what-if" onClick={() => setOpen(!open)} disabled={!data}>
            {open ? 'Close what if' : 'What if'}
          </Button>
        </div>
      </header>

      {open && data && <WhatIf names={names} players={data.pool_health} />}
      <PatchNotes />

      {isError ? (
        <ErrorState title="This series could not be simulated" error={error} onRetry={() => refetch()} />
      ) : (
        <>
          <div
            className="grid gap-3"
            style={{ gridTemplateColumns: `116px repeat(${config.bestOf}, minmax(0, 1fr))` }}
          >
            <PlanLegend plan={data} />
            {games.map((g) => (
              <GameSheet
                key={g}
                game={g}
                side={config.played[g - 1]?.ourSide ?? sideOf(config, g)}
                names={names}
                played={config.played[g - 1]}
                plan={data?.games.find((p) => p.game === g)}
                cost={data ? planCost(data, g) : null}
                others={asUsual(
                  data?.games.find((p) => p.game === g)?.items ?? [],
                  data?.pool_health ?? [],
                  locks.filter((l) => l.game === g),
                )}
                nSims={data?.n_sims}
                locks={locks.filter((l) => l.game === g)}
                playerName={playerName}
                onUnlock={(lock) => setLocks(locks.filter((l) => l !== lock))}
              />
            ))}
          </div>
          {data && (
            <div className="space-y-10 pt-3">
              <PoolHealth plan={data} base={base} bestOf={config.bestOf} names={names} />
              <BurnForecast plan={data} bestOf={config.bestOf} names={names} />
            </div>
          )}
        </>
      )}
    </div>
  )
}

function PlanLegend({ plan }: { plan: SimulateResponse | undefined }) {
  const best = plan && biggestGain(plan)
  const n = plan?.n_sims.toLocaleString('en-US')
  return (
    <div className="space-y-3 pt-2 text-[13px] leading-[18px]">
      <p>
        <PlanTag type="burn" />
        <span className="mt-1 block">Play it now, it will hardly be there later</span>
      </p>
      <p>
        <PlanTag type="save" />
        <span className="mt-1 block">Keep it for this game</span>
      </p>
      <p>
        <PlanTag type="ban" />
        <span className="mt-1 block">What they are likeliest to pick</span>
      </p>
      {plan && (
        <Tip
          side="right"
          content={
            <>
              <p>
                Share of our picks that are comfort champions (3 or more games), in {n} simulated series. Not
                checked against real ones.
              </p>
              {plan.comfort_by_game.map((g) => (
                <p key={g.game}>
                  Game {g.game}: {percent(g.with_plan)} with the plan, {percent(g.without_plan)} without
                </p>
              ))}
            </>
          }
        >
          <div tabIndex={0} className="space-y-2 border-t border-rule-strong pt-3">
            <p>
              <strong>{percent(plan.comfort_with_plan)}</strong> of our picks are comfort champions with this plan,{' '}
              <strong>{percent(plan.comfort_without_plan)}</strong> without
            </p>
            {best && (
              <p>
                Helps most in game {best.game}: <strong>{percent(best.with_plan)}</strong>, not{' '}
                <strong>{percent(best.without_plan)}</strong> <span className="text-soft">(n={n})</span>
              </p>
            )}
          </div>
        </Tip>
      )}
      <p className="text-soft">Every game is assumed to be played. Ember does not predict winners.</p>
    </div>
  )
}
