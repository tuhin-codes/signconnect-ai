import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const headers = JSON.parse(readFileSync(new URL('./deploy/security.json', import.meta.url), 'utf8'))

export default defineConfig({
  plugins: [react()],
  preview: { headers },
})
