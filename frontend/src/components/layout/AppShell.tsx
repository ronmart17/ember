import type { ReactNode } from 'react'
import { BinderTabs } from './BinderTabs'
import { TopBar } from './TopBar'

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen print:block">
      <svg aria-hidden className="absolute size-0">
        <filter id="ink">
          <feTurbulence type="fractalNoise" baseFrequency="0.35" numOctaves="2" seed="4" result="noise" />
          <feDisplacementMap in="SourceGraphic" in2="noise" scale="1.6" />
        </filter>
      </svg>
      <BinderTabs />
      <div className="min-w-0 flex-1 pr-6 pb-8 print:p-0">
        <TopBar />
        <main className="sheet min-h-[calc(100vh-88px)] max-w-[1280px] print:max-w-none">{children}</main>
      </div>
    </div>
  )
}
