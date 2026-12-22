/**
 * Edge on Windows, because it is already there. Playwright's own Chromium elsewhere, or anywhere with
 * PLAYWRIGHT_CHANNEL=chromium, after `npx playwright install chromium`.
 */
export const channel = process.env.PLAYWRIGHT_CHANNEL ?? (process.platform === 'win32' ? 'msedge' : 'chromium')
