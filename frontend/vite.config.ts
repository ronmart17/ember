import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

// The scripts/dev launchers set EMBER_API_PORT when port 8000 is taken.
const apiPort = process.env.EMBER_API_PORT ?? '8000'
const proxy = { '/api': { target: `http://127.0.0.1:${apiPort}`, changeOrigin: true } }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
})
