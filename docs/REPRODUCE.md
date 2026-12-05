# Reproduce Veritas

Run the backend (FastAPI, port 8000) and the frontend (Vite, port 5173), then run the
end-to-end check. Everything runs in sandbox mode (`LIVE_MODE=0`): no live model calls, no
real money.

Verified with Python 3.14 and Node 26 in a Coder workspace. The code needs Python 3.11+ and
Node 20.19+ or 22.12+.

## How the browser reaches the backend

The frontend calls the backend on its own origin (no hard-coded `localhost:8000`).
`frontend/vite.config.ts` proxies these routes to the backend: `/health`, `/deals`, `/audit`,
`/payouts`, `/killswitch`, `/attack`, `/scoreboard`. So one URL (port 5173) is all the browser
needs, on localhost and through Coder's port forwarding. If you add a backend route, add it to
`BACKEND_ROUTES` in `vite.config.ts`.

The frontend shows sample data from `fixtures/stub/` unless `VITE_USE_API=1` is set. Set it to
use the backend (the commands below do).

Environment variables for the dev server:

| Variable | Default | Use |
|---|---|---|
| `VITE_USE_API` | unset (sample data) | `1` = call the backend |
| `VITE_PROXY_TARGET` | `http://127.0.0.1:8000` | where the proxy sends backend routes |
| `VITE_API_BASE` | empty (same origin) | call a backend directly, skipping the proxy (needs CORS) |

## In a Coder workspace

The repo is at `/home/coder/veritas`. Commands work in `sh` or `bash`.

1. Get the current code:

   ```sh
   cd ~/veritas
   git checkout main && git pull
   ```

2. Python environment and tests (the venv stays in the home directory, which survives restarts):

   ```sh
   python3 -m venv .venv
   . .venv/bin/activate
   pip install -r requirements.txt
   pytest            # expect: every test passes
   ```

3. Start the backend, detached, with logs in `~/logs`:

   ```sh
   mkdir -p ~/logs
   LIVE_MODE=0 setsid nohup .venv/bin/uvicorn backend.app:app --host 0.0.0.0 --port 8000 \
     > ~/logs/backend.log 2>&1 < /dev/null &
   sleep 3; curl -s localhost:8000/health
   # {"ok":true,"live_mode":false,"kill_switch":false,"store":"..."}
   ```

   `store` is `mongo` when `MONGODB_URI` is set and reachable, otherwise `memory`. In the team's
   workspace the keys (`GEMINI_API_KEY`, `YOU_API_KEY`, `MONGODB_URI`) live in Coder Secrets and
   reach the backend as environment variables; there is no `.env` file in the workspace. With
   `MONGODB_URI` set, the backend (and `check_e2e.py`) writes to that shared database. To run
   on memory only, start with `MONGODB_URI=` (empty). Outside Coder, the backend also reads a
   `.env` file in the repo folder or its parents.

4. Start the frontend, detached:

   ```sh
   cd ~/veritas/frontend
   npm install
   VITE_USE_API=1 setsid nohup npm run dev -- --host 0.0.0.0 > ~/logs/frontend.log 2>&1 < /dev/null &
   sleep 3; cat ~/logs/frontend.log
   ```

   `--host 0.0.0.0` makes the dev server listen on all interfaces, which Coder's port
   forwarding needs. Without it the server listens on localhost only, which is what you want
   on a laptop on a shared network. It accepts `*.coder.c1.workshop.cdr.dev` host names; other
   host names get "Blocked request". Port 5173 is fixed (`strictPort`): if it is taken, Vite
   stops instead of moving to another port.

5. Open the app. Print the preview URL:

   ```sh
   echo "$VSCODE_PROXY_URI" | sed 's/{{port}}/5173/'
   ```

   It looks like `https://5173--main--<workspace>--<owner>.coder.c1.workshop.cdr.dev`. Only the
   workspace owner can open it at first. To share it, open the workspace in the Coder
   dashboard, click **Open ports**, and set port 5173 to **Authenticated** (teammates) or
   **Public** (anyone with the link). The backend on port 8000 does not need to be shared.

6. End-to-end check (read-only), from the repo root:

   ```sh
   cd ~/veritas
   python3 policy/check_e2e.py
   ```

   Expect `N/N checks passed.` and exit code 0 (41 of 41 read-only and 56 of 56 with `--write` on 2026-12-05; the count follows the number of facts). It uses only the standard library, so the
   venv is not needed. To check through the frontend URL instead, add
   `--base http://localhost:5173`.

   Do not add `--write` on a backend you want to demo: it approves m1 in advance
   (see `docs/DEMO.md`).

7. Stop the servers:

   ```sh
   pkill -f "uvicorn backend.app:app"; pkill -f "vite"
   ```

Background processes stop when the workspace restarts. Repeat steps 3 and 4 after a restart
(`npm install` and the venv are already in place).

## Locally

Requirements: Python 3.11+, Node 20.19+ or 22.12+ (Vite 8), git.

```sh
git clone https://github.com/Namantyagi2727/veritas.git
cd veritas

# backend
python3 -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
cp .env.example .env            # optional: fill in keys; leave MONGODB_URI empty for in-memory
LIVE_MODE=0 uvicorn backend.app:app --port 8000     # add --host 0.0.0.0 to serve other machines
```

In a second terminal:

```sh
cd veritas/frontend
npm install
VITE_USE_API=1 npm run dev       # Windows PowerShell: $env:VITE_USE_API=1; npm run dev
```

Open <http://localhost:5173>. In a third terminal, with the backend running:

```sh
python3 policy/check_e2e.py      # expect: all checks passed, exit code 0
```

## Troubleshooting

- **"Blocked request. This host is not allowed."** The host name is not in `allowedHosts` in
  `frontend/vite.config.ts`. Add it there.
- **The app shows sample data, not backend data.** The dev server was started without
  `VITE_USE_API=1`. Restart it with the variable set.
- **`We couldn't reach the server` in the app.** The backend is down, or the proxy points to the
  wrong place. Check `curl localhost:8000/health` and `VITE_PROXY_TARGET`.
- **Port already in use.** Find the old process with `pgrep -af "uvicorn|vite"` and stop it.
- **`pip install` fails with "externally managed environment".** Use the venv (step 2).
- **Frontend checks:** `npm run build` type-checks and builds; `npm run lint` runs oxlint.
