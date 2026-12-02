/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // Listen on the local network so an iPad on the same Wi-Fi can connect.
    host: true,
    proxy: { '/api': 'http://localhost:8000' },
  },
  test: { environment: 'node' },
})
