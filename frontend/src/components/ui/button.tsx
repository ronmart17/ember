import { cn } from '@/lib/utils'
import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentProps } from 'react'

const button = cva(
  'inline-flex items-center justify-center gap-2 rounded-md font-semibold transition-colors disabled:cursor-not-allowed',
  {
    variants: {
      variant: {
        primary:
          'bg-ember-sky text-ember-bg hover:bg-ember-sky/85 disabled:bg-ember-surface-2 disabled:text-ember-muted',
        outline: 'border border-ember-border bg-ember-surface-2 text-ember-text hover:bg-ember-border',
        ghost: 'text-ember-muted hover:bg-ember-surface-2 hover:text-ember-text',
      },
      size: { sm: 'h-8 px-3 text-xs', md: 'h-10 px-4 text-sm', lg: 'h-14 px-6 text-base' },
    },
    defaultVariants: { variant: 'outline', size: 'md' },
  },
)

export function Button({ className, variant, size, ...props }: ComponentProps<'button'> & VariantProps<typeof button>) {
  return <button type="button" className={cn(button({ variant, size }), className)} {...props} />
}
