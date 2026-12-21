import { Button } from '@/components/ui/button'

interface EmptyStateProps {
  title: string
  description: string
  action?: { label: string; onClick: () => void }
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="max-w-xl py-6">
      <h2 className="text-2xl leading-8">{title}</h2>
      <p className="mt-1 text-soft">{description}</p>
      {action && (
        <Button variant="primary" className="mt-5" onClick={action.onClick}>
          {action.label}
        </Button>
      )}
    </div>
  )
}
