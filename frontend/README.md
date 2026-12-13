# M3 Review Pulse frontend

Local, responsive Next.js interface for the selected real M3 reports. It uses the
supplied `../DESIGN.md` and the layout/contract in `../docs/product-design.md`.

From this folder:

```sh
npm ci
npm run data:refresh
npm run dev
```

Open **http://127.0.0.1:3003**. `data:refresh` requires the project Python virtual
environment, `config/phase8.local.yaml`, canonical pulse/index files, SQLite and
saved secondary labels. It opens SQLite read-only, validates saved labels and
report hashes, and writes only ignored `.data/dashboard.json`. No credentials,
recipient history, private paths or operation requests enter the browser payload.
No model/provider calls occur. Missing data yields a setup screen.

The seven views provide week selection, Google Play theme/sentiment comparisons, request
and praise evidence, journey counts, canonical Markdown download, actual source-run
checkpoints and a 1–5-recipient local review preview. Recipient entry remains in
memory. Each theme has clickable positive/negative/neutral/mixed/uncertain counts and a sentiment filter within its evidence dialog. There is no review-source selector. Methodology consolidates coverage, interpretation and workspace limitations without prominent alert banners. The overview leads with useful review/theme/request metrics; the footer credits the learning project to Priyank Agrawal. Historical inputs and canonical reports remain unchanged; W48 partial-snapshot caveats remain visible.

```sh
npm run check:types
npm run build
npm run test:e2e
```

Browser checks use installed Google Chrome, a fresh production server and the
generated local snapshot. They cover desktop/mobile journeys and automated Axe
accessibility checks. See [verification report](../phase-reports/frontend-local-report.md).

The local start/dev commands bind to loopback. The Python read-only API and
Google owner sign-in are implemented; actual Google credentials and hosted
services still need setup. Durable jobs and delivery writes are not implemented
by the read API. See [deployment plan](../docs/deployment-plan.md).

## API and owner-login mode

Copy `.env.example` to ignored `.env.local` and configure server-only
`M3_API_URL`, `M3_API_TOKEN`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`,
`NEXTAUTH_SECRET`, `NEXTAUTH_URL` and `M3_OWNER_EMAILS`. Use the exact approved
Google email allowlist. Google login requests OpenID/email/profile only and
requires verified matching owner email. The server rechecks the allowlist for
existing sessions; the API credential never enters browser props. A sign-out
control appears in API-connected mode.

Remote mode and Vercel-hosted mode require owner login before loading report
content. Missing authentication configuration shows the sign-in setup state.
An API failure never falls back to the local snapshot. Without a remote URL,
local loopback snapshot mode remains available. For a deliberate local API test,
set `M3_API_ALLOW_LOCAL=true`; never enable it in Vercel secrets.

```sh
npm run test:unit
npm run test:api-integration
```

The integration test starts real local Next/Python processes using synthetic
signed owner sessions and the saved read model. It does not call Google or
establish actual OAuth acceptance. Configure a separate Google OAuth web client
and callback at `/api/auth/callback/google`; use the exact `NEXTAUTH_URL` origin.
Do not reuse the Workspace MCP OAuth authorization as frontend identity.
