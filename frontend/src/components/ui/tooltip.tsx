import { Tooltip as Primitive } from 'radix-ui'
import type { ReactNode } from 'react'

export function TooltipProvider({ children }: { children: ReactNode }) {
  return <Primitive.Provider delayDuration={150}>{children}</Primitive.Provider>
}

/** Wraps one focusable element. Pass `content` with the sample size behind the number. */
export function Tip({ content, children, side = 'top' }: {
  content: ReactNode
  children: ReactNode
  side?: 'top' | 'right' | 'bottom' | 'left'
}) {
  return (
    <Primitive.Root>
      <Primitive.Trigger asChild>{children}</Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Content
          side={side}
          sideOffset={6}
          collisionPadding={12}
          className="z-50 max-w-72 rounded-sm border border-ember-border bg-ember-surface-2 px-3 py-2 text-xs leading-relaxed text-ember-text shadow-xl shadow-black/40"
        >
          {content}
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  )
}
