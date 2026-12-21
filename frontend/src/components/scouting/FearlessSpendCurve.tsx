import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Tip } from '@/components/ui/tooltip'
import { percent, plural } from '@/lib/format'
import { FAVOURITES, LOW_SAMPLE, type Side, spendCurve } from '@/lib/scouting'
import type { DraftTendencies } from '@/lib/types'
import { Bar, BarChart, LabelList, Rectangle, type RectangleProps, ResponsiveContainer, XAxis, YAxis } from 'recharts'

export default function FearlessSpendCurve({ tendencies, side }: { tendencies: DraftTendencies; side: Side }) {
  const data = spendCurve(tendencies.pick_order_by_game_number).map((p) => ({
    ...p,
    label: `Game ${p.game}`,
    shareLabel: percent(p.share),
    low: p.games < LOW_SAMPLE,
  }))
  const ink = side === 'our' ? 'var(--color-ballpoint)' : 'var(--color-graphite)'

  const drawBar = (props: unknown) => {
    const { payload, ...shape } = props as RectangleProps & { payload: (typeof data)[number] }
    return (
      <Rectangle
        {...shape}
        fill={payload.low ? 'url(#low-sample)' : ink}
        stroke={payload.low ? 'var(--color-soft)' : ink}
        strokeDasharray={payload.low ? '3 2' : undefined}
      />
    )
  }

  return (
    <div className="keep-together">
      <h3 className="text-base leading-6">Fearless spend curve</h3>
      <p className="text-soft">
        Picks from {side === 'our' ? 'our' : 'their'} {FAVOURITES} most-picked champions, by game
      </p>
      <div className="mt-2 h-[144px]" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 20, right: 0, bottom: 0, left: 0 }} accessibilityLayer={false}>
            <defs>
              <pattern id="low-sample" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <line x1="0" y1="0" x2="0" y2="7" stroke="var(--color-soft)" />
              </pattern>
            </defs>
            <XAxis dataKey="label" tick={{ fill: '#2A2E35', fontSize: 13 }} axisLine={{ stroke: '#2A2E35' }} tickLine={false} />
            <YAxis hide domain={[0, 'dataMax']} />
            <Bar dataKey="share" shape={drawBar} maxBarSize={36} minPointSize={2} isAnimationActive={false}>
              <LabelList dataKey="shareLabel" position="top" fill="#2A2E35" fontSize={13} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <table className="mt-3 w-full">
        <thead>
          <tr className="h-7 border-b border-graphite">
            <th className="w-14">Game</th>
            <th>Sample</th>
            <th>Most picked</th>
          </tr>
        </thead>
        <tbody>
          {data.map((p) => (
            <tr key={p.game} className="h-7 border-b border-rule">
              <td>
                <Tip content={`${percent(p.share, 1)} of picks in game ${p.game}, over ${plural(p.games, 'game')}`}>
                  <span tabIndex={0}>
                    {p.game}
                    <span className="sr-only">, {p.shareLabel} from most-picked champions</span>
                  </span>
                </Tip>
              </td>
              <td className="whitespace-nowrap">
                n={p.games}
                {p.low && <span className="ml-1.5 font-semibold">low sample</span>}
              </td>
              <td>
                <span className="flex gap-1">
                  {p.topPicks.map((c) => (
                    <Tip key={c.champion} content={`${c.champion}: picked in ${c.count} of ${plural(p.games, 'game')}`}>
                      <button type="button" aria-label={c.champion}>
                        <ChampionIcon name={c.champion} />
                      </button>
                    </Tip>
                  ))}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
