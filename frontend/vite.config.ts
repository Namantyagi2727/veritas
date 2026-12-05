import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // src/api.ts imports the shared stub data from ../fixtures/stub/.
    fs: { allow: ['..'] },
  },
})
