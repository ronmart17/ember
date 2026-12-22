import { Button } from '@/components/ui/button'

interface EmptyStateProps {
  title: string
  description: string
  action?: { label: string; onClick: () => void }
}

/** A whole screen with nothing to show yet. */
export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="max-w-xl py-6">
      <h1 className="text-2xl leading-8">{title}</h1>
      <p className="mt-1 text-soft">{description}</p>
      {action && (
        <Button variant="primary" className="mt-5" onClick={action.onClick}>
          {action.label}
        </Button>
      )}
    </div>
  )
}
