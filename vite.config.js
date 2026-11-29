import process from 'node:process'
import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const headers = JSON.parse(readFileSync(new URL('./deploy/security.json', import.meta.url), 'utf8'))

const localRecognition = process.env.SIGNCONNECT_DEV_PROXY === '1'
  ? { '/api/recognition': 'http://127.0.0.1:8740' } : undefined

export default defineConfig({
  plugins: [react()],
  server: { proxy: localRecognition },
  preview: { headers, proxy: localRecognition },
})
