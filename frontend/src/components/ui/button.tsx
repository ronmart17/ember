import { cn } from '@/lib/utils'
import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentProps } from 'react'

const button = cva(
  'inline-flex items-center justify-center gap-2 rounded-sm border font-medium disabled:cursor-not-allowed print:hidden',
  {
    variants: {
      variant: {
        primary:
          'border-ballpoint bg-ballpoint text-sheet hover:bg-graphite hover:border-graphite disabled:border-rule-strong disabled:bg-desk disabled:text-soft',
        outline:
          'border-graphite bg-sheet hover:bg-desk disabled:border-rule-strong disabled:bg-desk disabled:text-soft',
        link: 'border-transparent text-ballpoint underline underline-offset-2 hover:text-graphite',
      },
      size: { sm: 'h-7 px-2.5 text-[13px]', md: 'h-9 px-3.5', lg: 'h-12 px-6 text-base' },
    },
    defaultVariants: { variant: 'outline', size: 'md' },
  },
)

/** A link that looks like a button, for downloads */
export function LinkButton({ className, variant, size, ...props }: ComponentProps<'a'> & VariantProps<typeof button>) {
  return <a className={cn(button({ variant, size }), className)} {...props} />
}

export function Button({ className, variant, size, ...props }: ComponentProps<'button'> & VariantProps<typeof button>) {
  return <button type="button" className={cn(button({ variant, size }), className)} {...props} />
}
