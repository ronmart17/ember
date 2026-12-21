import { cn } from '@/lib/utils'
import { Command as Primitive } from 'cmdk'
import { Search } from 'lucide-react'
import type { ComponentProps } from 'react'

export const Command = Primitive

export function CommandInput(props: ComponentProps<typeof Primitive.Input>) {
  return (
    <div className="flex items-center gap-2 border-b border-ember-border px-3">
      <Search className="size-4 shrink-0 text-ember-muted" aria-hidden />
      <Primitive.Input
        className="h-11 w-full bg-transparent text-sm text-ember-text outline-none placeholder:text-ember-muted"
        {...props}
      />
    </div>
  )
}

export function CommandList({ className, ...props }: ComponentProps<typeof Primitive.List>) {
  return <Primitive.List className={cn('max-h-72 overflow-y-auto p-1.5', className)} {...props} />
}

export function CommandEmpty(props: ComponentProps<typeof Primitive.Empty>) {
  return <Primitive.Empty className="px-3 py-6 text-center text-sm text-ember-muted" {...props} />
}

export function CommandItem({ className, ...props }: ComponentProps<typeof Primitive.Item>) {
  return (
    <Primitive.Item
      className={cn(
        'flex cursor-pointer items-center gap-3 rounded-sm px-2.5 py-2 text-sm data-[selected=true]:bg-ember-surface-2',
        className,
      )}
      {...props}
    />
  )
}
