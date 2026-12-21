import { Tip } from '@/components/ui/tooltip'
import { percent } from '@/lib/format'
import type { BacktestSection } from '@/lib/types'

type Bins = BacktestSection['results']['ember__in_draft']['calibration']

const SIZE = 300
const PAD = { left: 44, bottom: 40, top: 10, right: 20 }
/** Bins thinner than this are drawn hollow and never quoted */
const ENOUGH = 200
const n = (value: number) => value.toLocaleString('en-US')

/** Said against happened: on the diagonal, the percentages can be taken at face value. */
export function Calibration({ bins }: { bins: Bins }) {
  const solid = bins.filter((b) => b.count >= ENOUGH)
  const max = Math.ceil(Math.max(...bins.flatMap((b) => [b.mean_predicted, b.observed])) * 10) / 10
  const x = (v: number) => PAD.left + (v / max) * (SIZE - PAD.left - PAD.right)
  const y = (v: number) => SIZE - PAD.bottom - (v / max) * (SIZE - PAD.bottom - PAD.top)
  const ticks = Array.from({ length: Math.round(max * 10) + 1 }, (_, i) => i / 10)
  const top = solid.at(-1)

  return (
    <section aria-labelledby="calibration">
      <h2 id="calibration" className="text-2xl leading-8">
        Can you trust the percentages?
      </h2>
      {top && (
        <p className="mt-1">
          When Ember gives a champion {percent(top.low)} to {percent(top.high)}, {percent(top.mean_predicted)} on average, it
          is picked <strong>{percent(top.observed)}</strong> of the time.{' '}
          {Math.abs(top.observed - top.mean_predicted) < 0.02
            ? 'That is about right.'
            : top.observed > top.mean_predicted
              ? 'Its favourites are safer than it says.'
              : 'It is too sure of its favourites.'}
        </p>
      )}
      <div className="mt-3 flex items-start gap-10">
        <svg width={SIZE} height={SIZE} role="img" aria-label="Chance given by Ember against how often it happened. The same figures are in the table.">
          {ticks.map((t) => (
            <g key={t} className="fill-soft text-[12px]">
              <line x1={x(0)} x2={x(max)} y1={y(t)} y2={y(t)} className="stroke-rule" />
              <text x={PAD.left - 6} y={y(t) + 4} textAnchor="end">{percent(t)}</text>
              <text x={x(t)} y={SIZE - PAD.bottom + 16} textAnchor="middle">{percent(t)}</text>
            </g>
          ))}
          <line x1={x(0)} y1={y(0)} x2={x(max)} y2={y(max)} className="stroke-soft" strokeDasharray="4 4" />
          <text x={x(max / 2)} y={SIZE - 4} textAnchor="middle" className="fill-graphite text-[13px]">
            Chance Ember gave
          </text>
          <polyline
            points={solid.map((b) => `${x(b.mean_predicted)},${y(b.observed)}`).join(' ')}
            className="fill-none stroke-ballpoint"
            strokeWidth={2}
          />
          {bins.map((b) => (
            <Tip
              key={b.low}
              content={`Given ${percent(b.mean_predicted, 1)} on average, picked ${percent(b.observed, 1)}: ${n(b.picks)} of ${n(b.count)}`}
            >
              <circle
                cx={x(b.mean_predicted)}
                cy={y(b.observed)}
                r={5}
                strokeWidth={2}
                className={b.count >= ENOUGH ? 'fill-ballpoint stroke-sheet' : 'fill-sheet stroke-soft'}
              />
            </Tip>
          ))}
        </svg>
        <table className="flex-1">
          <thead>
            <tr className="h-8 border-b-2 border-graphite">
              <th>Range</th>
              <th className="text-right">Ember said</th>
              <th className="text-right">It happened</th>
              <th className="text-right">Times given</th>
            </tr>
          </thead>
          <tbody>
            {bins.map((b) => (
              <tr key={b.low} className="h-7 border-b border-rule">
                <td>
                  {percent(b.low)} to {percent(b.high)}
                </td>
                <td className="text-right">{percent(b.mean_predicted, 1)}</td>
                <td className="text-right font-semibold">{percent(b.observed, 1)}</td>
                <td className="text-right text-soft">
                  n={n(b.count)}
                  {b.count < ENOUGH && ', low sample'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-soft">
        Every champion Ember could name for every pick, not only its favourites. On the dashed line, chance and reality match.
      </p>
    </section>
  )
}
