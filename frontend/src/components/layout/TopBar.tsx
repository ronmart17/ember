import { Tip } from '@/components/ui/tooltip'
import { formatDate, plural } from '@/lib/format'
import { useDataInfo } from '@/lib/queries'
import { useSeries } from '@/lib/series-context'
import { cn } from '@/lib/utils'

export function TopBar() {
  const { config, teams } = useSeries()
  const { data: info, isError } = useDataInfo()
  const isDemo = info?.source === 'synthetic'

  return (
    <header className="flex h-14 max-w-[1280px] items-center gap-4 print:hidden">
      <p className="min-w-0 flex-1 truncate">
        {teams.our && teams.opponent ? (
          <>
            <span className="font-semibold text-ballpoint">{teams.our.name}</span> vs{' '}
            <span className="font-semibold">{teams.opponent.name}</span>, best of {config.bestOf}
            {(config.dateFrom || config.dateTo) && (
              <span className="text-soft">
                , games from {config.dateFrom ? formatDate(config.dateFrom) : 'the start'} to{' '}
                {config.dateTo ? formatDate(config.dateTo) : 'the latest'}
              </span>
            )}
          </>
        ) : (
          <span className="text-soft">No series selected</span>
        )}
      </p>
      {info ? (
        <Tip
          side="bottom"
          content={
            isDemo
              ? 'Synthetic matches between fictional teams. Nothing here describes a real team or player.'
              : `${plural(info.total_series, 'series', 'series')}, ${plural(info.total_games, 'game')}, ${formatDate(info.first_game)} to ${formatDate(info.last_game)}`
          }
        >
          <button
            type="button"
            className={cn(
              'rounded-sm border border-graphite px-2.5 py-0.5',
              isDemo ? 'bg-graphite font-semibold text-sheet' : 'bg-sheet',
            )}
          >
            {isDemo ? 'Demo data' : 'GRID data'} up to patch {info.latest_patch}, {plural(info.total_games, 'game')}
          </button>
        </Tip>
      ) : (
        <span className="text-soft">{isError ? 'API offline' : 'Loading data'}</span>
      )}
    </header>
  )
}
