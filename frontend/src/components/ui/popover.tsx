import { cn } from '@/lib/utils'
import { Popover as Primitive } from 'radix-ui'
import type { ComponentProps } from 'react'

export const Popover = Primitive.Root
export const PopoverTrigger = Primitive.Trigger

export function PopoverContent({ className, ...props }: ComponentProps<typeof Primitive.Content>) {
  return (
    <Primitive.Portal>
      <Primitive.Content
        align="start"
        sideOffset={6}
        collisionPadding={12}
        className={cn(
          'z-50 overflow-hidden rounded-md border border-ember-border bg-ember-surface shadow-2xl shadow-black/50',
          className,
        )}
        {...props}
      />
    </Primitive.Portal>
  )
}
