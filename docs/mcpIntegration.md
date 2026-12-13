# Google Docs and Gmail — MCP Discovery

## Selected Railway connection — December 12, 2026

The user selected [priyank-agrawal-101/google-workspace-mcp](https://github.com/priyank-agrawal-101/google-workspace-mcp). The inspected source revision is `9399b333a4260f8b3e01816c21dd23b05aa36ac6`; deployed source identity must still be verified. The service's `/readyz` returned HTTP 200 and unauthenticated `/mcp` returned HTTP 401. Health does not prove Google authorization.

Phase 6A is implemented in M3 v0.6.0 using official Python `mcp==2.3.0` and its `httpx2` Streamable HTTP transport. The standalone application connects to `https://google-workspace-mcp-production-2af8bdc2.up.railway.app/mcp`, using public HTTPS rather than Railway's internal port 3000. It does not need a local Node server or model-provider calls.

### Current verification — December 13, 2026

Local Google consent and encrypted Railway provisioning are complete. The selected service now has a persistent volume mounted at `/data`; encrypted Google credentials and SQLite operation history point to that mount. After disabling provisioning and redeploying, M3 returned `MCP_PREFLIGHT_READY` with validated Google access, Docs/Gmail compose scopes and all three forced previews passed. The provisioning endpoint returned HTTP 404 and readiness returned HTTP 200. Global dry run remains true and all Google write gates remain false. The approved existing-Doc append pilot subsequently passed: confirmed publication, saved-result replay with zero further HTTP requests, and AI-assisted visual content/page-layout inspection. The Doc remains private to the owner; additional recipient access is unverified. No draft or email was created. Temporary Docs write settings were restored after the pilot. Earlier December 12 authorization findings below are historical; see the [latest Phase 6B report](../phase-reports/phase6b-report.md).

### Phase 6C deployed server — December 13, 2026

The selected server v0.2.0 is deployed from commit `3af43a7cfe5c544ccdfa5e243cb18ce2f69c92d5`. It adds `google_docs_create_document` (empty Doc), `google_docs_read_document` (bounded paragraph body/revision), and `google_docs_replace_text` (destructive plain-body replacement with a required reviewed revision). Authenticated Railway discovery captured all eight runtime schemas; all five forced previews and validated Google authorization passed before and after an explicit restart. Dry run is true and all five write gates are false. M3 v0.6.1 now integrates the discovered extensions through separate reviewed create/update commands and durable checkpoints. All 155 M3 tests and a real-report forced preview pass; see [weekly Doc usage](weekly-docs.md). See the [Phase 6C report](../phase-reports/phase6c-report.md) for commit/deployment identity, private evidence paths and timings.

Creation requires exact `DOCS_ALLOWED_DOCUMENT_TITLES`, `DOCS_CREATE_ENABLED`, `confirm_create` and a stable key. Replacement requires `DOCS_REPLACE_ENABLED`, `confirm_replace`, exact text/target, `required_revision_id` and a separate key. Reads/replacement allow exact configured IDs or confirmed server-created IDs within the current Google authorization namespace. No Google/Drive scope expansion is introduced; live writes use `mcp:write:docs`. The server retains the existing SQLite schema/history and performs no automatic write retries. Provisioning refuses either new write gate enabled.

Deployment and restart retained the one-replica `/data` volume; readiness is 200, unauthenticated MCP is 401 and provisioning is closed (404). No runtime settings were changed. M3 now implements separate week-to-Doc creation and replacement checkpoints using the captured schemas; the next live pilot needs a newly validated week or an explicitly agreed test workflow. The already-confirmed 2026-W48 append remains protected; do not republish it as an unreviewed new operation. After any approved new live pilot, verify exact body readback separately from write success and inspect layout/access manually. This release adds no formatting, page-count or permission-inspection tool, and does not resolve saved-draft sending or unattended-action authorization. Primary acceptance is unchanged.

### Gmail application integration — December 13, 2026

Server v0.3.0 is deployed with ten tools, adding `gmail_send_draft` and read-only `gmail_get_operation_status`. The former uses the confirmed draft ID plus exact approved MIME content through `users.drafts.send`, with account/draft reservations across keys and zero automatic write retries. The latter exposes only account-scoped durable states, hashes and confirmed references; it does not search Gmail or prove recipient receipt. Compose scope suffices; no new mailbox-read scope was added.

M3 v0.7.1 integrates exact saved-draft send packages, explicit CLI approval, schema-7 logical-week send checkpoints and hash/reference-checked status reconciliation. All 145 server tests and 185 M3 tests pass. Authenticated final preview/status verification passed in one bounded session (6 HTTP requests, 3.314 seconds), with all server write gates off and no Google writes. `not_found` is never treated as failure that permits another send. The approved live draft-create → saved-draft-send pilot is confirmed, with saved references, zero-request replay and matching status after restoration. All temporary write settings are restored; production retains `EMAIL_MAX_RECIPIENTS=5` and M3 enforces 1–5 recipients. This remains manual delivery, not automatic-delivery acceptance. See [Gmail usage](gmail-drafts.md) and [Phase 7 report](../phase-reports/phase7-report.md).

### Run the preview-only preflight

Add the existing Railway **backend** `MCP_BEARER_TOKEN` to M3's ignored `.env`, and save the file. Do not use the admin token, Google OAuth tokens, or a credential-bearing URL. Exported values take precedence; the loader reads only the configured token name, performs no shell expansion, and never logs its value.

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml check-config
.venv/bin/groww-pulse --config config/phase6.example.yaml mcp-preflight
# Optional alternate private environment file and new evidence destination:
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  --env-file .env mcp-preflight --output data/archive/runs/mcp-check.json
```

Use `config/phase6.example.yaml` directly or copy it to an ignored `config/phase6.local.yaml`. `workspace_mcp` has a credential-free HTTPS `/mcp` endpoint, token environment-variable name, request/run deadlines and byte/call/discovery limits. It is separate from historical `mcp_connections` placeholders. Automatic delivery remains disabled by settings validation.

The command initializes one MCP session, discovers all tools, verifies that the five expected source tools exist, validates planned arguments against deployed input schemas, calls `google_auth_status`, and previews Docs append/Gmail draft/Gmail send using synthetic targets/content. Every write-tool argument set has `dry_run: true` and a false confirmation; the transport blocks other tool calls and payload changes before HTTP dispatch. This protection applies even when the remote server's global dry run is off. No target Doc or real recipient is needed for these previews; they do not check accessibility.

Evidence is a new, private JSON file under `data/archive/runs/mcp/<attempt>/preflight.json`, or the requested new destination. It contains selected structural schemas (excluding descriptions/examples/defaults), safe account/scopes/capability status, preview outcomes, elapsed time and HTTP request count. Account email, tokens, session IDs and raw preview/error bodies are excluded. Existing evidence is never overwritten. No database delivery checkpoint, Doc or Gmail draft is created by this command.

| Status | Meaning | CLI exit |
| --- | --- | --- |
| `MCP_PREFLIGHT_READY` | Discovery, validated Google account status and all three previews passed. Does not prove live write capability, target access or full Phase 6/7 acceptance. | 0 |
| `MCP_PREVIEW_ONLY` | All previews passed, but Google authorization is absent/unvalidated. Provision or renew account authorization on the server. | 3 |
| `MCP_PREFLIGHT_BLOCKED` | Missing token, denied connection, incompatible schemas, resource limit or tool/transport failure. Inspect the constant error code and retained partial evidence. | 3 |

HTTP 401/403/429/server errors are normalized without body/credential logging. POSTs have no automatic retry; SDK SSE GET resumption remains bounded by request/run limits. Redirects and compressed responses are rejected, TLS verification stays enabled, and proxy/environment credential inheritance is disabled. JSON and SSE body sizes are bounded before SDK parsing. The evidence tool schemas do not expose these connectors to the analysis agent.

### Current server capabilities and remaining delivery work

| Tool | Current boundary |
| --- | --- |
| `google_auth_status` | Account/scopes and gates, not credentials or proof of writes. |
| `google_docs_get_document_info` | Existing-Doc metadata/tabs; no body/layout/sharing inspection. |
| `google_docs_append_text` | Plain-text append to an existing allowed Doc; no create/replace/formatting. |
| `gmail_create_draft` | Separate draft creation; no delivery. |
| `gmail_send_email` | New-message send; no saved-draft ID input or mailbox/status lookup. |

Begin with `mcp:read`, server `DRY_RUN=true`, and write gates disabled. If Google credentials are missing, follow the server's encrypted local-keyring provisioning process with the separate admin token; M3 does not implement Google OAuth/REST. Live work later needs Google consent, MCP write scopes, feature gates, exact target allowlists, stable operation keys and authorized exact actions.

The initial December 12 authenticated Railway check passed discovery and all three previews. Its historical `MCP_PREVIEW_ONLY` result reports `AUTH_REQUIRED`, missing Google Docs scope, global dry run on and write gates off. The local server keyring also has no saved Google authorization. See [Phase 6A evidence](../phase-reports/phase6a-report.md).

### Unblock Google authorization

1. In the local `google-workspace-mcp` project (`/Users/priyank/Downloads/Priyank Explore/mcp-server-learning`), complete the README's Desktop OAuth setup: enable the Docs/Gmail APIs, configure the consent/test user and keep client credentials private. Run `npm run auth` and complete Google consent. Keep global dry run on and write gates off for this Docs setup.
2. On Railway, verify matching Google Desktop client settings and temporarily set `CREDENTIAL_PROVISIONING_ENABLED=true`, keeping write gates off. Obtain the separate admin token and existing credential encryption key from Railway Variables; the backend bearer token cannot provision credentials.
3. Copy M3's `config/provision.example.env` to `data/private/mcp-provision.env`. Fill the two secret variables privately, select the same keyring account if customized, and set `MCP_PROVISION_CONFIRMED=true` only after reviewing the local account and encrypted upload. From the local server project run `ENV_FILE='/absolute/path/to/M3/data/private/mcp-provision.env' npm run credentials:provision`. The server's command reads the OS keyring and uploads an encrypted envelope; M3 does not handle OAuth tokens.
4. Disable Railway provisioning immediately afterward and rerun M3's `mcp-preflight`. Check Google connected/validated status and the granted Docs capability. No live write gates need enabling for this check.

### Prepare, preview and append to an existing Doc

`prepare-doc` revalidates the source report and creates a new private package. Without a target it returns `DOC_TARGET_REQUIRED`; it still gives you the exact text to review. With a target, it records a stable logical-week intent/hash/key. A different target or changed content for that week conflicts, preserving duplicate protection.

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  prepare-doc data/analyzed/current-pulse
# Supply a dedicated existing Doc once available:
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  prepare-doc data/analyzed/current-pulse --document 'https://docs.google.com/document/d/YOUR_DOC_ID/edit'
.venv/bin/groww-pulse --config config/phase6.example.yaml preview-doc PACKAGE_DIR
```

Review `PACKAGE_DIR/document.txt` and its exact Doc/tab/separator request. `preview-doc` checks metadata and then forces a dry-run append; it cannot mark publication confirmed. Only after the exact action is authorized, enable the server's Docs write scope, append gate and exact Doc allowlist, turn global dry run off, and run:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  publish-doc PACKAGE_DIR --confirm-append
```

The explicit flag represents the operator's authorization of the reviewed package; the CLI does not set it for automatic runs. Server policies still apply. A schema-4 atomic claim is saved before dispatch. Confirmed reruns report the saved outcome; changed payloads, in-flight state and unknown outcomes stop rather than append again. Definitive server refusals are recorded separately and do not retry automatically. Back up the database before migration; restore retains publication records. The schema-3 backup and current package are recorded in the [Phase 6B report](../phase-reports/phase6b-report.md).

After a confirmed append, inspect the Doc manually for content, one-page layout and intended recipient access. Full weekly publication requires the documented create/update gaps to be resolved. Phase 7 additionally needs send-existing-draft support or an agreed workflow change and approval-policy alignment. See [implementation plan](implementation-plan.md).

## Historical Phase 0 discovery

**Connector setup is deferred to phases 6–7 at the user's request.** Phase 0 inspected existing tool availability and public candidate source code; it did not install/authenticate a Google server, advertise its runtime schemas, publish a document, or access a mailbox.

At Phase 0, connected MCP namespaces were GitHub, Alpha Vantage, and Node REPL. No Google Docs/Gmail tools were exposed. Local configuration inspection likewise found no named Google server; table names alone would not prove connectivity even if one existed. This record predates the selected Railway connection above.

MCP tools inside a development assistant do not automatically become available to a standalone Python application. The project must later have its own reachable authenticated MCP server or a supported managed connector runtime.

## Candidate matrix

| Capability | Workspace MCP candidate | Separate Gmail candidate | Live verification |
| --- | --- | --- | --- |
| Create/read/edit a Doc | `create_doc`, `get_doc_content`, `modify_doc_text`. | Not applicable. | Deferred. |
| Style/inspect/export a Doc | `update_paragraph_style`, `batch_update_doc`, `inspect_doc_structure`, `export_doc_to_pdf`. | Not applicable. | Deferred; PDF export may create a Drive file rather than immediately return local bytes. |
| Create a draft | `draft_gmail_message`. | `create_draft`. | Deferred. |
| Send the existing draft ID | Not found in the inspected Workspace revision. | `send_draft(draft_id, account)`. | Deferred. |
| Search/read for reconciliation | `search_gmail_messages`, message-content tools. | `search_emails`, `list_drafts`, `read_email`. | Deferred; lookup alone does not guarantee unique reconciliation. |

Candidate references:

- [taylorwilsdon/google_workspace_mcp](https://github.com/taylorwilsdon/google_workspace_mcp), inspected revision `bccfe86943caef431ebd10f1c4e2d1467beeb0f7`, package metadata `workspace-mcp==2.7.1`, MIT, Python 3.11+.
- [gsarailidis/multi-account-gmail-mcp](https://github.com/gsarailidis/multi-account-gmail-mcp), inspected revision `cb8e78263f464b534970b98be536afe3e406cf80`, source version `0.1.0`, MIT, Python 3.10+.

These are independently maintained candidates, not Google-endorsed integrations. No server is selected as production-ready yet. Prefer a suitable course/managed connector if it supplies the exact capabilities without bespoke application auth wiring.

## Concrete source signatures inspected

The signatures below come from pinned candidate source; they are **not runtime-advertised JSON schemas**. Injected `service` parameters are managed by the server and should not be sent by our application.

```python
# Workspace candidate
create_doc(service, user_google_email: str, title: str,
           content: str = "", folder_id: str = "root") -> str

# Separate Gmail candidate
create_draft(subject: str, body: str, account: str | None = None,
             to: list[str] | None = None, ..., html: bool = False) -> dict
send_draft(draft_id: str, account: str | None = None) -> dict
```

Observed source return shapes:

```json
{"account": "configured-alias", "status": "draft_saved", "draft_id": "provider-draft-id"}
```

```json
{"account": "configured-alias", "status": "sent", "id": "provider-message-id", "thread_id": "provider-thread-id"}
```

Values above are schema illustrations, not actual mailbox results. Workspace create/read/edit tools return text, so the application adapter must validate and normalize document references/results rather than assume every MCP tool returns typed domain JSON.

**Important finding:** Workspace's `send_gmail_message` creates/sends a new message. It does not accept the previously created draft ID in the inspected signature. Draft creation followed by an unrelated send does not satisfy this project's recorded-draft workflow. A compatible separate server or server-side extension is needed unless a later release adds the capability.

The separate Gmail candidate delegates `send_draft` to `POST /drafts/send` inside the server. Its shared HTTP helper retries 429/5xx for all methods; that behavior needs review/reconciliation safeguards before automatic writes are adopted. An MCP server can retry internally even when our client does not.

## Transport, auth, and tool selection

- Workspace documents stdio and Streamable HTTP, server-managed OAuth, and configurable service/tool tiers. Draft creation is in its extended tier; some advanced Doc tools require complete tier.
- Request only required services/tools; do not expose all Google write capabilities to the analysis agent. Dynamic tool discovery should normalize names, schemas, error results, and result references.
- These self-hosted candidates require one-time OAuth client/account setup. MCP removes bespoke OAuth/REST code from our app, not the need to authorize an account. The user has deferred that setup.
- Do not run a server's general setup command if it edits global assistant instructions/config automatically without first understanding its scope. A project connection can be configured explicitly at integration time.
- For local learning, use a single intended account with minimum practical permissions. Shared/remote hosting requires its own identity/access design.

## Phase 6–7 acceptance work

1. Connect the actual server/runtime and inspect `tools/list` schemas, authentication, account selection, and tool tiers.
2. Publish/read back the canonical pulse; inspect page layout and recipient access without making it public by default.
3. Create a draft and send **that draft**, capture IDs, and verify result/error semantics.
4. Test partial failures, internal retries, ambiguous outcomes, and duplicate-send protection before configured automatic delivery.
5. Keep app integration MCP-first. Any Google HTTP/auth operations live behind a selected MCP server, not a bespoke REST fallback in the application.

## Learning checkpoint

Phase 0 executed a real GitHub MCP `get_file_contents` read to inspect these candidates. Its advertised inputs included required `owner`/`repo` and optional `path`/`ref`; the result contained text plus an embedded resource. That is a real tool invocation, distinct from reading a source function signature and assuming it is connected.

The app's **MCP client** discovers/calls tools; the **MCP server** manages the external capability; the **model** can select approved evidence tools; the deterministic **delivery coordinator** controls Google writes and recipient configuration.
