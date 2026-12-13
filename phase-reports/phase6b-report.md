# Phase 6B — Existing-Doc append preparation

December 12, 2026 · Local package, adapter and publication checkpoints implemented; live pilot blocked.

The selected pulse was revalidated against immutable source quotes, metrics, privacy, actions and the word limit. Its plain-text append package is at `data/archive/runs/documents/29edc635bd2646fa843c1ea36084e2ae`: 125 words, 894 Unicode code points, no model calls or external writes. Status is `DOC_TARGET_REQUIRED` because no dedicated existing Doc URL/ID has been supplied. The package contains canonical pulse/validation JSON, `document.txt`, an append preview request and a manifest. It does not substitute an invented document target.

New commands are `prepare-doc`, `preview-doc` and explicit `publish-doc --confirm-append`. The adapter uses the actual deployed schemas captured in Phase 6A, verifies Google auth/capabilities and exact metadata target, and restricts the transport to the selected Doc arguments. Preview forces dry run and false confirmation even if global server dry run is off. Live append additionally requires the reviewed package, explicit operator confirmation, connected Google Docs capability, enabled server append gate, global dry run off, and the server's write scope/allowlist policies. No Gmail tool is called.

Schema 4 adds logical-week publication records with payload hash, stable operation key and PREPARED/IN_FLIGHT/CONFIRMED/UNKNOWN/FAILED states. A committed atomic claim precedes append dispatch. Confirmed reruns report the saved result without another write; altered content/target conflicts; crashes or ambiguous outcomes stop and require reconciliation. Definitive server refusals are kept separate from unknown outcomes. Backup/restore includes these records. The actual database was backed up before migration at `data/private/phase6-before-schema4-f96858e42cc84f41b7eee00bb719977e.sqlite3`; the original schema was version 3.

Fifteen additional offline tests use captured deployed schemas and the real SDK. They cover preparation/source preservation, preview metadata/privacy, confirmed replay, lost append replies, precondition stops, definitive refusal, changed payload/target, atomic claims, restoration of in-flight state, malformed packages and invalid targets. Engineering verification passes: 135 total tests, Ruff lint/format, strict mypy, dependency consistency, sdist/wheel build, secret heuristic and Git whitespace checks. Live Docs content/layout/recipient access remain unverified and require manual inspection with the current metadata-only server.

External dependencies: complete Google OAuth in the local server project, provision the encrypted credential to Railway with the separate admin token and matching encryption key, disable provisioning afterward, then supply a dedicated Doc URL. M3's authenticated discovery and three previews have already passed. Full weekly create/update support and recorded-draft email sending remain Phase 6C/7 work; this package is not primary delivery acceptance.


## December 13, 2026 — Single-account OAuth completed

The user completed local Google consent for the configured Desktop OAuth client. The auth command exited successfully and saved authorization in the macOS keychain. A subsequent unsandboxed, read-only Google auth check confirmed a saved refresh token, `connected: true`, `validation: validated`, Docs and Gmail compose scopes, no missing requested scopes, and Docs/draft/send capabilities. Global dry run remains enabled; no Docs/Gmail write occurred. Account identity and credentials were not recorded in this report.

The first sandboxed keychain check could not see the saved authorization; verification in the same host access context as the OAuth command succeeded. This was a sandbox visibility limitation, not a failed consent flow.

M3's ignored, mode-0600 `data/private/mcp-provision.env` template was created without secrets. The Railway dashboard is accessible and the selected MCP service is online; its admin-token, encryption-key and provisioning variables exist, with values kept masked. Encrypted provisioning and remote Google validation remain pending until the separate admin token and matching encryption key are entered privately and provisioning is temporarily enabled. Railway also displayed a past-due subscription notice; billing was not changed.


### First Railway provisioning attempt

After the user populated the private provisioning file, the standard encrypted provisioning command failed. A bounded diagnostic validated the encryption-key format and the saved local refresh credential, then received HTTP 404 from `/admin/credentials`; no successful provisioning is claimed. A read-only Railway Variables inspection confirmed `CREDENTIAL_PROVISIONING_ENABLED=false` on the selected production MCP service. Enabling and deploying the temporary provisioning flag is the next external step. The explicit confirmation was provided as a process-only environment override; the private file's default `MCP_PROVISION_CONFIRMED=false` was preserved. No secret values or provider response bodies were recorded, and no Docs/Gmail writes occurred.


### Successful provisioning and failed restart persistence check

After the user deployed the temporary enablement, `credentials:provision` exited successfully. M3 preflight evidence `data/archive/runs/mcp/38a4c161996348b88487564ed7d39311/preflight.json` returned `MCP_PREFLIGHT_READY`: Google connected/validated, Docs and Gmail compose scopes, no missing requested scopes, all three forced previews passed, seven HTTP requests, 3.969 seconds, and no Docs/Gmail writes.

The only staged Railway change was reviewed as `CREDENTIAL_PROVISIONING_ENABLED: true → false`, then submitted for deployment. A later credential-free GET check returned `/readyz` HTTP 200 and `/admin/credentials` HTTP 404, confirming the temporary endpoint closed. Automatic approval review rejected redundant browser verification clicks because it could not identify their controls; read-only HTTP verification completed the affected check without bypassing approval review.

After restart, evidence `data/archive/runs/mcp/fccec3512dd74d5c97e1d21fabb612b4/preflight.json` returned `MCP_PREVIEW_ONLY`, Google `AUTH_REQUIRED`, no granted scopes. Thus authorization was validated before redeploy but did not survive it; hosted readiness is not complete. The production architecture showed the MCP service without an attached volume. A volume setup was opened for that exact service with mount path `/data`, but creation was not submitted. Persistent storage/path verification, repeated encrypted provisioning and a successful restart check are the next dependencies. Local Google authorization remains saved; there is no need to repeat browser consent based on these findings.


### Volume-backed provisioning and restart verification passed

With explicit user approval, created `google-workspace-mcp-volume` (volume ID `38ce6c9a-f78f-407f-9cb9-9c497ebdbefb`) for the selected production MCP service in `us-west2`, mounted at `/data`, and deployed the attachment. Read-only Railway checks verified `CREDENTIAL_STORE=encrypted-file`, `APP_DATA_DIR=/data`, `SQLITE_PATH=/data/operations.sqlite`, and `GOOGLE_CREDENTIAL_PATH=/data/google-credentials.enc.json`. The service remains at one replica.

The user explicitly confirmed temporary provisioning enablement, encrypted upload, shutdown and restart verification. Provisioning succeeded with the existing local authorization; pre-restart evidence `data/archive/runs/mcp/75330092835447fe89cc9e49e3a919ef/preflight.json` returned `MCP_PREFLIGHT_READY` (7 HTTP requests, 4.048 seconds). After deploying the sole shutdown change `CREDENTIAL_PROVISIONING_ENABLED=true → false`, credential-free GET checks returned `/admin/credentials` HTTP 404 and `/readyz` HTTP 200. Post-restart evidence `data/archive/runs/mcp/955fc3ca151d4960af5302915cf193a6/preflight.json` returned `MCP_PREFLIGHT_READY` (7 HTTP requests, 3.49 seconds): Google connected/validated, Docs and Gmail compose scopes, no missing requested scopes, all three previews passed. This verifies authorization survives the tested volume-backed redeploy and supersedes the preceding persistence failure.

Global dry run is true and Docs/draft/send write gates remain false. No Google document, draft or email was created. Browser automatic review initially rejected setting submissions because it could not identify their controls; fresh screenshots verified the exact rows/values and the approved submissions then succeeded. No action remains blocked by that review. Backups/restore and long-term refresh behavior are not newly claimed verified. The next live-pilot dependency is a dedicated existing Google Doc URL/ID and review of its exact append package. Full weekly create/update and recorded-draft delivery remain Phase 6C/7 work.


### Dedicated Doc preparation and preview passed

The user supplied a dedicated existing Google Doc URL. `prepare-doc` revalidated the selected 2026-W48 pulse and created `data/archive/runs/documents/e69ece1bbe9c4625ab92258f00264521` with `DOC_PREPARED`: 125 words, 894 Unicode code points, zero model calls. Target details remain in private package/evidence files. `preview-doc` returned `DOC_PREVIEW_READY`; Google auth validated, exact target metadata/access check and forced append preview passed (6 HTTP requests, 3.391 seconds), evidence at `data/archive/runs/doc-checks/8411b2effe834d689edf6ecfaf65d5f3/result.json`. Body readback is unavailable through the current server. No external write occurred. Review of the exact report/target and explicit append authorization remain required before enabling scoped Docs writes. The selected report covers November 23–29, 2026; it is the existing validated report, not a newly generated reporting week.


### Approved existing-Doc append pilot passed

The user reviewed the exact 125-word package and explicitly approved one append to the supplied dedicated Doc. The user separately confirmed the temporary Docs-only scope/gate/allowlist changes and their restoration. Railway deployed only `MCP_BEARER_SCOPES=mcp:read mcp:write:docs`, the exact single-Doc allowlist, `DOCS_APPEND_ENABLED=true` and `DRY_RUN=false`. Gmail gates stayed disabled and no Gmail write scope was added. M3's pre-publication SQLite backup is `data/private/before-doc-pilot-0f025b3f1b3c40509b68fb5fd24f39ba.sqlite3`.

`publish-doc` returned `DOC_APPEND_CONFIRMED`, external write true, matching target/payload hash, six HTTP requests and 5.138 seconds. Evidence: `data/archive/runs/doc-checks/811f3d13168c49bb8ed043c75732da3b/result.json`. The stable logical-week publication checkpoint is confirmed. A same-package rerun returned the saved confirmation with `idempotency_replayed=true`, zero HTTP requests and no external writes; evidence: `data/archive/runs/doc-checks/9c082bbe432c401e804effa09ab01eb3/result.json`.

After publication, all four settings were restored: scopes `mcp:read`, empty Doc allowlist, append gate false and global dry run true. Post-restoration/redeploy preflight `data/archive/runs/mcp/5504ed56289142afb932045be8638246/preflight.json` returned `MCP_PREFLIGHT_READY`, validated Google authorization, all write gates false and dry run true.

Read-only Chrome visual inspection of the actual Doc showed the complete approved report once, all three themes/quotes/actions and the reporting date intact, with the report fitting within the first page. The UI showed Saved to Drive and Share: Private to only me; the user's signed-in Google account can access it. No sharing was changed and access for additional recipients is not verified. This is AI-assisted visual inspection, not independent human review or MCP body readback. The Doc title was already `Doc for Pulse M3 AI Agent with MCP`; it was not renamed. No draft or email was created/sent. The existing-Doc append pilot is complete; automatic weekly create/update and recorded-draft Gmail delivery remain Phase 6C/7 dependencies.
