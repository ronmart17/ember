import { ChampionIcon } from '@/components/common/ChampionIcon'
import { CrossOut } from '@/components/common/CrossOut'
import { type PlayedGame, SIDE_LABEL } from '@/lib/series'
import type { TeamKey } from '@/lib/types'
import { motion } from 'framer-motion'

interface BurnedBoardProps {
  games: PlayedGame[]
  /** Crossed off by hand on the Scouting sheet */
  extra: string[]
  names: Record<TeamKey, string>
  /** A game is being crossed off above and lands here next */
  crossing: boolean
}

/** Everything already gone, game by game. New rows drop in from the draft above. */
export function BurnedBoard({ games, extra, names, crossing }: BurnedBoardProps) {
  const count = new Set([...games.flatMap((g) => g.picks.map((p) => p.champion)), ...extra]).size
  return (
    <section aria-label="Burned this series">
      <h2 className="text-2xl leading-8">
        Burned this series{count > 0 && <span className="ml-2 text-marker">{count}</span>}
      </h2>
      {count === 0 && !crossing && <p className="text-soft">Nothing crossed off yet. Enter what was played when the game ends.</p>}
      <table className="w-full">
        <tbody>
          {games.map((g) => (
            <motion.tr
              key={g.game}
              initial={{ y: -28 }}
              animate={{ y: 0 }}
              transition={{ duration: 0.3, ease: 'easeIn' }}
              className="border-t border-rule-strong align-top"
            >
              <th scope="row" className="w-40 py-2 pr-4">
                <span className="name block text-base text-graphite">Game {g.game}</span>
                <span className="block text-[13px]">Won by {names[g.winner]}</span>
                <span className="block text-[13px]">We were on {SIDE_LABEL[g.ourSide].toLowerCase()}</span>
              </th>
              <td className="py-2">
                {(['our', 'opponent'] as const).map((team) => (
                  <Names key={team} label={names[team]} champions={g.picks.filter((p) => p.team === team).map((p) => p.champion)} />
                ))}
              </td>
            </motion.tr>
          ))}
          {extra.length > 0 && (
            <tr className="border-t border-rule-strong align-top">
              <th scope="row" className="name w-40 py-2 pr-4 text-base text-graphite">
                Added by hand
              </th>
              <td className="py-2">
                <Names champions={extra} />
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </section>
  )
}

function Names({ label, champions }: { label?: string; champions: string[] }) {
  return (
    <ul aria-label={label} className="grid grid-cols-5 gap-x-4">
      {champions.map((c) => (
        <li key={c} className="flex h-8 items-center gap-2">
          <ChampionIcon name={c} className="opacity-60 grayscale" />
          <CrossOut burned>{c}</CrossOut>
        </li>
      ))}
    </ul>
  )
}
