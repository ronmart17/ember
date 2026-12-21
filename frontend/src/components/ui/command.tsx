import { cn } from '@/lib/utils'
import { Command as Primitive } from 'cmdk'
import { Search } from 'lucide-react'
import type { ComponentProps } from 'react'

export const Command = Primitive

export function CommandInput(props: ComponentProps<typeof Primitive.Input>) {
  return (
    <div className="flex items-center gap-2 border-b border-rule-strong px-3">
      <Search className="size-4 shrink-0 text-soft" aria-hidden />
      <Primitive.Input
        className="h-10 w-full bg-transparent outline-none placeholder:text-soft"
        {...props}
      />
    </div>
  )
}

export function CommandList({ className, ...props }: ComponentProps<typeof Primitive.List>) {
  return <Primitive.List className={cn('max-h-72 overflow-y-auto ', className)} {...props} />
}

export function CommandEmpty(props: ComponentProps<typeof Primitive.Empty>) {
  return <Primitive.Empty className="px-3 py-6 text-center text-soft" {...props} />
}

export function CommandItem({ className, ...props }: ComponentProps<typeof Primitive.Item>) {
  return (
    <Primitive.Item
      className={cn(
        'flex cursor-pointer items-center gap-3 border-b border-rule px-3 py-1.5 data-[selected=true]:bg-desk',
        className,
      )}
      {...props}
    />
  )
}
