import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Backend routes (docs/CONTRACT.md). The browser calls them on the page's own origin and the
// dev server forwards them, so the app works on localhost and through Coder's port forwarding
// (where "localhost:8000" in the browser would be the visitor's own machine).
//
// The server listens on localhost only. This proxy reaches approve and the kill switch, and
// fs.allow below serves the repo folder, so other machines get in only when you ask for it:
// in a Coder workspace start it with `npm run dev -- --host 0.0.0.0`.
const BACKEND_ROUTES = ['/health', '/deals', '/audit', '/payouts', '/killswitch', '/attack', '/scoreboard']
const backend = process.env.VITE_PROXY_TARGET ?? 'http://127.0.0.1:8000'
const proxy = Object.fromEntries(
  BACKEND_ROUTES.map((route) => [route, { target: backend, changeOrigin: true }]),
)

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    // Coder preview URLs (https://5173--<agent>--<workspace>--<owner>.coder.c1.workshop.cdr.dev).
    allowedHosts: ['.coder.c1.workshop.cdr.dev'],
    proxy,
    // src/api.ts imports the shared stub data from ../fixtures/stub/.
    fs: { allow: ['..'] },
  },
  preview: { port: 4173, allowedHosts: ['.coder.c1.workshop.cdr.dev'], proxy },
})
