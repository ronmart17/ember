import { Bar } from '@/components/common/Bar'
import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Tip } from '@/components/ui/tooltip'
import { percent } from '@/lib/format'
import type { SimulateResponse, TeamKey } from '@/lib/types'

/** Champions least likely to reach the last game, and who takes them. */
export function BurnForecast({ plan, bestOf, names }: { plan: SimulateResponse; bestOf: number; names: Record<TeamKey, string> }) {
  if (plan.burned_before_last.length === 0) return null
  return (
    <section aria-labelledby="forecast-heading" className="keep-together">
      <h2 id="forecast-heading" className="text-2xl leading-8">
        Likeliest gone before game {bestOf}
      </h2>
      <p className="text-soft">
        If nobody changes their habits. From {plan.n_sims.toLocaleString('en-US')} simulated series.
      </p>
      <table className="mt-2 w-full max-w-3xl table-fixed">
        <thead>
          <tr className="h-8 border-b-2 border-graphite">
            <th className="w-[24%]">Champion</th>
            <th>Burned by then</th>
            <th className="w-14"><span className="sr-only">Chance</span></th>
            <th className="w-[23%] truncate pl-4 text-right">By {names.our}</th>
            <th className="w-[23%] truncate pl-4 text-right">By {names.opponent}</th>
          </tr>
        </thead>
        <tbody>
          {plan.burned_before_last.map((b) => {
            const total = b.by_us + b.by_them
            return (
              <tr key={b.champion} className="h-7 border-b border-rule">
                <td>
                  <span className="flex items-center gap-2">
                    <ChampionIcon name={b.champion} />
                    <span className="truncate">{b.champion}</span>
                  </span>
                </td>
                <td>
                  <Bar value={total} kind="estimate" />
                </td>
                <td className="text-right font-semibold">
                  <Tip
                    content={`Picked before game ${bestOf} in ${percent(total, 1)} of ${plan.n_sims.toLocaleString('en-US')} simulated series`}
                  >
                    <span tabIndex={0}>{percent(total)}</span>
                  </Tip>
                </td>
                <td className="text-right">{percent(b.by_us)}</td>
                <td className="text-right">{percent(b.by_them)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}
