import { Button } from '@/components/ui/button'
import { AlertCircle } from 'lucide-react'

export function ErrorState({ title, error, onRetry }: { title: string; error: Error | null; onRetry: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center gap-4 rounded-lg border border-ember-border bg-ember-surface px-6 py-12 text-center"
    >
      <AlertCircle className="size-9 text-ember-opponent" aria-hidden />
      <div className="max-w-md space-y-1">
        <h2 className="text-base font-semibold">{title}</h2>
        <p className="text-sm text-ember-muted">
          {error?.message ?? 'Unknown error'}. Check that the Ember API is running, then try again.
        </p>
      </div>
      <Button onClick={onRetry}>Try again</Button>
    </div>
  )
}
