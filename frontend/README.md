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

This is an owner-only **local preview**. The start/dev commands bind to loopback.
There is no authenticated application API, durable job endpoint or external-write
route. Doc links refer to recorded body-verified weekly checkpoints; connector
liveness and recipient access are not verified here. Do not expose real snapshots
through an unprotected deployment. F02/F04/F06–F08 still require backend identity,
durable jobs, reviewed delivery and Vercel/Railway integration/verification.
