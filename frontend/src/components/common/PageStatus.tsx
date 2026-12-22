import { SketchLines } from '@/components/ui/skeleton'
import type { UseQueryResult } from '@tanstack/react-query'
import { ErrorState } from './ErrorState'

/** A whole screen waiting for the teams, or without them. */
export function PageStatus({ title, query }: { title: string; query: UseQueryResult }) {
  return (
    <div className="space-y-5">
      <h1 className="text-[40px] leading-11 font-extrabold">{title}</h1>
      {query.isError ? (
        <ErrorState title="Teams could not be loaded" error={query.error} onRetry={() => query.refetch()} />
      ) : (
        <SketchLines rows={16} />
      )}
    </div>
  )
}
