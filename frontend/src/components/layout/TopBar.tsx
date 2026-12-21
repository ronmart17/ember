import { Tip } from '@/components/ui/tooltip'
import { formatDate, plural } from '@/lib/format'
import { useDataInfo } from '@/lib/queries'
import { useSeries } from '@/lib/series-context'
import { cn } from '@/lib/utils'
import { Database } from 'lucide-react'

export function TopBar() {
  const { config, teams } = useSeries()
  const { data: info, isError } = useDataInfo()
  const isDemo = info?.source === 'synthetic'

  return (
    <header className="flex h-14 shrink-0 items-center gap-4 border-b border-ember-border bg-ember-surface px-6">
      <div className="flex min-w-0 flex-1 items-center gap-2 text-sm">
        {teams.our && teams.opponent ? (
          <>
            <span className="truncate font-semibold text-ember-sky">{teams.our.name}</span>
            <span className="text-ember-muted">vs</span>
            <span className="truncate font-semibold text-ember-opponent">{teams.opponent.name}</span>
            <span className="num ml-2 rounded-sm border border-ember-border px-1.5 py-0.5 text-xs text-ember-muted">
              Bo{config.bestOf}
            </span>
            {(config.dateFrom || config.dateTo) && (
              <span className="ml-1 truncate text-xs text-ember-muted">
                {config.dateFrom ? formatDate(config.dateFrom) : 'Start'} to{' '}
                {config.dateTo ? formatDate(config.dateTo) : 'latest'}
              </span>
            )}
          </>
        ) : (
          <span className="text-ember-muted">No series selected</span>
        )}
      </div>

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
              'flex items-center gap-2 rounded-sm border px-2.5 py-1 text-xs font-semibold',
              isDemo
                ? 'border-ember-warning/30 bg-ember-warning/10 text-ember-warning'
                : 'border-ember-sky/30 bg-ember-sky/10 text-ember-sky',
            )}
          >
            <Database className="size-3.5" aria-hidden />
            {isDemo ? 'Demo data' : 'GRID data'}
            <span className="num font-normal">{plural(info.total_games, 'game')}</span>
          </button>
        </Tip>
      ) : (
        <span className="text-xs text-ember-muted">{isError ? 'API offline' : 'Loading data'}</span>
      )}
    </header>
  )
}
