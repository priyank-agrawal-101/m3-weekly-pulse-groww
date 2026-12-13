# M3 frontend

The public dashboard exposes Overview, Weekly pulse, Trends, Product insights,
and Methodology without login. Weekly report permalinks use `/reports/{week}`.
Google owner authentication protects `/admin`, Run history, Settings and private
workflow information. Visitor email delivery has a shared three-per-India-day
limit and an independent enable flag.

## Local use and verification

```sh
npm ci
npm run data:refresh
npm run dev
```

Open `http://127.0.0.1:3003`. Snapshot mode uses the ignored `.data/dashboard.json`;
a fresh clone needs real collected data and local configuration before exporting.

```sh
npm run check:types
npm run test:unit
npm run build
npm run test:api-integration
M3_API_URL= M3_PUBLIC_READ_TOKEN= npm run test:e2e
```

The integration test starts real local Next/Python processes using synthetic
signed owner sessions and the saved read model. It does not call Google or
establish actual OAuth acceptance. Browser tests cover public desktop/mobile
navigation, evidence, Markdown download, accessibility and a mocked email receipt.

## Hosted configuration

Copy `.env.example` to ignored `.env.local` for local API integration, or set
server-only hosting variables. Public API reads require `M3_API_URL` and
`M3_PUBLIC_READ_TOKEN`. Owner administration uses `M3_API_TOKEN`,
`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `NEXTAUTH_SECRET`, `NEXTAUTH_URL`
and the exact `M3_OWNER_EMAILS` allowlist. Visitor email uses a separate
`M3_PUBLIC_EMAIL_TOKEN` and exact `M3_PUBLIC_ORIGIN`.

Google login requests OpenID/email/profile only. It requires a verified matching
owner email and rechecks the current allowlist for existing sessions. The callback
remains `/api/auth/callback/google`; sign-in returns to `/admin`. Gmail authorization
belongs to the private Workspace connector, not to frontend Google login.

Remote errors never fall back to a local snapshot. For a deliberate local API
integration, use `M3_API_ALLOW_LOCAL=true`; never enable it on Vercel. Missing
Google configuration affects administration only, not public report access.

See [public access and email](../docs/public-access-and-email.md) for interfaces,
persistent storage, the tested companion Gmail patch and manual rollout steps.
