# Phase 6A — Authenticated Railway MCP preflight

December 12, 2026 · M3 v0.6.0 · Authenticated MCP discovery/previews passed; Google authorization unresolved.

The standalone Python CLI now initializes an authenticated Streamable HTTP MCP session at the selected Railway `/mcp` endpoint, discovers the five expected tools, validates preview arguments against deployed schemas, checks Google account/scopes, and forces Docs append/Gmail draft/Gmail send previews. This is independent of model inference and the IDE's tool inventory.

Typed connection limits bound request/response bytes, HTTP requests, discovered tools/pages and elapsed time. The HTTP boundary blocks live/unknown tool calls and redirects; credential loading is literal and private. MCP errors, HTTP failures and conflicting response representations stop preflight with sanitized evidence. Google account identity and raw provider/preview bodies are excluded. Evidence is immutable per attempt and uses private file permissions; no publication/send checkpoint is advanced.

Offline verification covers the actual SDK over mocked JSON and SSE HTTP, authentication denial, server errors/no POST retry, oversized bodies, missing/changed/duplicate tools, cursor loops, remote-schema rejection, server tool errors, unexpected live results, transport refusal of live calls, token handling and CLI evidence preservation. These checks never contact Google.

Engineering checks: 32 MCP-specific tests, plus the existing suite; Ruff lint/format, strict mypy, dependency consistency and sdist/wheel build pass. The dependency lock excludes the editable application itself. Secret heuristic and Git whitespace checks pass. No independent model/human quality review is newly claimed.

Initial attempt: `data/archive/runs/mcp/e2ed1296be494fb9b1bd0fc0ad209762/preflight.json` returned `MCP_TOKEN_MISSING`, with zero HTTP requests. It is preserved as evidence of the earlier unsaved-file issue.

After the user saved the token, `data/archive/runs/mcp/f4b07d9e66d04636878a73a559fea78a/preflight.json` recorded an authenticated Railway run: server `google-workspace-mcp` v0.1.0, protocol `2025-11-25`, five tools discovered, and all three forced previews passed. The run used seven HTTP requests and took 5.192 seconds. M3's bearer credential works; no token was logged.

The resulting status is `MCP_PREVIEW_ONLY`, not full readiness. `google_auth_status` returned `connected: false`, `validation: not_connected`, `AUTH_REQUIRED`, and missing Docs scope. Global dry run is true and all write gates are false. A read-only check of the local server's keyring also found no saved Google credential/refresh record. Google OAuth setup and encrypted provisioning are external prerequisites; the separate admin token/encryption key are not available in M3's environment.

Phase 6B local preparation/adapter/checkpoint work is now documented separately in [phase6b-report.md](phase6b-report.md); live publication is not claimed passed. Phase 6C extensions and Phase 7 sending remain pending. No Google document, draft or email was created by Phase 6A.


## December 13 update

Google authorization and encrypted provisioning subsequently passed, including a redeploy persistence check after attaching the `/data` volume. The current result is `MCP_PREFLIGHT_READY`; provisioning is disabled and all Google write gates remain off. See [Phase 6B's latest verification](phase6b-report.md) for evidence and the earlier failed persistence attempt. A ready preflight is not live Docs/Gmail delivery acceptance.
