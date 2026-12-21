import { Button } from '@/components/ui/button'
import { REFUSED } from '@/lib/api'
import { CircleAlert } from 'lucide-react'

export function ErrorState({ title, error, onRetry }: { title: string; error: Error | null; onRetry: () => void }) {
  return (
    <div role="alert" className="flex max-w-2xl items-start gap-3 border border-graphite bg-sheet p-4">
      <CircleAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
      <div>
        <h2 className="text-lg leading-6">{title}</h2>
        <p className="mt-0.5 text-soft">
          {error?.message ?? 'Unknown error'}.
          {error?.name !== REFUSED && ' Check that the Ember API is running, then try again.'}
        </p>
        <Button size="sm" className="mt-3" onClick={onRetry}>
          Try again
        </Button>
      </div>
    </div>
  )
}
