import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Tip } from '@/components/ui/tooltip'
import { percent, plural } from '@/lib/format'
import { FAVOURITES, spendCurve, type Side } from '@/lib/scouting'
import type { DraftTendencies } from '@/lib/types'
import { useReducedMotion } from 'framer-motion'
import { Bar, BarChart, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export default function FearlessSpendCurve({ tendencies, side }: { tendencies: DraftTendencies; side: Side }) {
  const reducedMotion = useReducedMotion()
  const data = spendCurve(tendencies.pick_order_by_game_number).map((p) => ({
    ...p,
    label: `Game ${p.game}`,
    shareLabel: percent(p.share),
  }))

  return (
    <div>
      <h3 className="text-sm font-semibold">Fearless spend curve</h3>
      <p className="mt-0.5 text-xs text-ember-muted">
        Share of picks from {side === 'our' ? 'our' : 'their'} {FAVOURITES} most-picked champions, by game of the series
      </p>
      <div className="mt-3 h-36" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 20, right: 0, bottom: 0, left: 0 }} accessibilityLayer={false}>
            <XAxis dataKey="label" tick={{ fill: '#8A97B1', fontSize: 12 }} axisLine={{ stroke: '#24304A' }} tickLine={false} />
            <YAxis hide domain={[0, 'dataMax']} />
            <Tooltip
              cursor={{ fill: '#182033' }}
              content={({ active, payload }) => {
                const point: (typeof data)[number] | undefined = payload?.[0]?.payload
                if (!active || !point) return null
                return (
                  <div className="rounded-sm border border-ember-border bg-ember-surface-2 px-3 py-2 text-xs shadow-xl">
                    {percent(point.share, 1)} of picks in game {point.game}, over {plural(point.games, 'game')}
                  </div>
                )
              }}
            />
            <Bar
              dataKey="share"
              fill={side === 'our' ? '#29B6F6' : '#E85D75'}
              maxBarSize={40}
              minPointSize={2}
              radius={[4, 4, 0, 0]}
              isAnimationActive={!reducedMotion}
            >
              <LabelList dataKey="shareLabel" position="top" fill="#E6EDF7" fontSize={12} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <h4 className="mt-4 mb-2 text-xs font-semibold text-ember-muted">Most picked in each game</h4>
      <ul className="space-y-1.5">
        {data.map((p) => (
          <li key={p.game} className="flex items-center gap-1.5">
            <span className="w-32 text-xs">
              Game {p.game}
              <span className="sr-only">, {p.shareLabel} from favourites</span>{' '}
              <span className="num text-ember-muted">n={p.games}</span>
            </span>
            {p.topPicks.map((c) => (
              <Tip key={c.champion} content={`${c.champion}: picked in ${c.count} of ${plural(p.games, 'game')}`}>
                <button type="button" aria-label={c.champion} className="rounded-sm">
                  <ChampionIcon name={c.champion} size={28} />
                </button>
              </Tip>
            ))}
          </li>
        ))}
      </ul>
    </div>
  )
}
