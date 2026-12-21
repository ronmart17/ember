import { defineConfig } from '@playwright/test'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

// Tests the production build with synthetic data on its own ports, so a running dev server is left alone.
const API_PORT = '8123'
const python = process.platform === 'win32' ? '.venv\\Scripts\\python.exe' : '.venv/bin/python'

export default defineConfig({
  testDir: './e2e',
  // Edge ships with Windows, so there is no browser to download
  use: { baseURL: 'http://127.0.0.1:5199', channel: process.env.PLAYWRIGHT_CHANNEL ?? 'msedge' },
  projects: [
    { name: '1440x900', use: { viewport: { width: 1440, height: 900 } } },
    { name: '1280x800', use: { viewport: { width: 1280, height: 800 } } },
  ],
  webServer: [
    {
      command: `${python} -m uvicorn backend.app:app --port ${API_PORT}`,
      cwd: '..',
      // A throwaway ledger, so tests never touch the coach's scrims
      env: { EMBER_DEMO: '1', EMBER_SCRIM_DB: join(tmpdir(), `ember-e2e-${process.pid}.sqlite`) },
      url: `http://127.0.0.1:${API_PORT}/api/meta/info`,
    },
    {
      command: 'npm run build && npm run preview -- --host 127.0.0.1 --port 5199 --strictPort',
      env: { EMBER_API_PORT: API_PORT },
      url: 'http://127.0.0.1:5199',
    },
  ],
})
