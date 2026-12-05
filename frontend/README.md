# Veritas frontend

The investor's screen: React + TypeScript on Vite. Owner: Khyati, except `src/attack/` (Arnab).

## Run

```
npm install
npm run dev        # http://localhost:5173
```

By default the app reads sample data from `../fixtures/stub/`. To use the backend on
`http://localhost:8000`, create `frontend/.env.local` with:

```
VITE_USE_API=1
```

The app calls the backend on its own origin and the dev server proxies it to `http://127.0.0.1:8000` (`VITE_PROXY_TARGET` changes that). `VITE_API_BASE` bypasses the proxy and calls another address directly. See `docs/REPRODUCE.md`. `npm run build` type-checks and builds.

## Screens

- `#/`: the deal list, one dot per milestone, colored by its verdict.
- `#/deals/<id>`: one deal.
  - Money bar: released and locked amounts. Released comes only from payouts in the audit log.
  - Check claims: starts the investigation and shows the agents' events as one line.
  - Claims and evidence: each milestone's verdict, with the exact quote and a link to the source.
    The official record is listed first.
  - Payout: the amount the payout engine proposed, the four gate checks, and Approve.
  - Audit trail: the nine stages of the flow, from `GET /audit`. Replay appears here when the
    backend has `POST /deals/{id}/replay`.
- `#/attack`: Arnab's attack screen. The link shows once `src/attack/index.ts` exists.

## Rules the screen follows

- Amounts shown as released or ready always come from the backend, never from a calculation here.
- Actions (check, approve, replay) never fall back to sample data. If one fails, the page says so
  in plain words and shows no release.
- Shapes are in `src/types.ts` and mirror `docs/CONTRACT.md`. All calls are in `src/api.ts`.
- Colors, fonts and badges come from `src/tokens.css`. Color is used only for status.
