import { cn } from '@/lib/utils'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import type { ReactNode } from 'react'

/** Red marker stroke over a burned champion. Draws itself only when the burn happens on screen. */
export function CrossOut({ burned, children }: { burned: boolean; children: ReactNode }) {
  const reducedMotion = useReducedMotion()
  return (
    <span className={cn('relative inline-block max-w-full', burned && 'text-soft')}>
      {burned ? <s className="no-underline">{children}</s> : children}
      <AnimatePresence initial={false}>
        {burned && (
          <motion.svg
            aria-hidden
            viewBox="0 0 100 20"
            preserveAspectRatio="none"
            className="pointer-events-none absolute -inset-x-1.5 inset-y-0 h-full w-[calc(100%+12px)] overflow-visible"
            initial={{ clipPath: 'inset(-20% 100% -20% 0%)' }}
            animate={{ clipPath: 'inset(-20% 0% -20% 0%)' }}
            exit={{ opacity: 0 }}
            transition={{ duration: reducedMotion ? 0 : 0.35, ease: 'easeInOut' }}
          >
            <path
              d="M0 13C14 7 27 14 42 9S70 13 82 8 95 9 100 6"
              fill="none"
              vectorEffect="non-scaling-stroke"
              strokeWidth={2.5}
              strokeLinecap="round"
              className="stroke-marker"
            />
          </motion.svg>
        )}
      </AnimatePresence>
    </span>
  )
}
