import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const target = process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8086'
const proxy = { '/api': { target }, '/health': { target } }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy },
  preview: { proxy },
})
