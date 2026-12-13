# Phase 6C — Server publication extensions

December 13, 2026 · Server v0.2.0 deployed and verified after restart; M3 v0.6.1 integration and real-report previews verified; a new-week live creation/update pilot remains pending.

The next unfinished implementation-plan task was Phase 6C, following the confirmed Phase 6B existing-Doc append pilot. Implemented the missing create/read/replace capabilities in the selected server's own local repository, `/Users/priyank/Downloads/Priyank Explore/mcp-server-learning`, with origin `priyank-agrawal-101/google-workspace-mcp`. Base revision is `9399b333a4260f8b3e01816c21dd23b05aa36ac6`. The initial local implementation below preceded deployment; the later deployment record supersedes its external-status statements. M3 remains v0.6.0 and its existing five-tool adapters remain intact.

## Demonstration and contract

| Tool | Locally demonstrated behavior |
| --- | --- |
| `google_docs_create_document` | Empty Doc creation; exact title allowlist, disabled-by-default feature gate, explicit approval flag, required stable key; confirmed ID/URL, no content/sharing mutation. |
| `google_docs_read_document` | Bounded exact paragraph text and revision/tab readback for configured IDs or a confirmed server creation in the same Google authorization namespace. Multi-tab Docs require a selected tab. |
| `google_docs_replace_text` | Approved plain-body replacement in one revision-guarded delete/insert batch; preserves mandatory final newline; uses Google's UTF-16 range offsets; refuses stale revisions and unsupported body structures. |

All eight tools were discovered through the real local MCP stdio server and authenticated local HTTP transport in integration tests. New Google endpoint tests mock creation, body reads and replacement; no account credentials are used. Both write previews override live settings and perform no credential, Google or operation-store access. Live HTTP routing requires `mcp:write:docs`; previews and body reads use `mcp:read`. Google scope remains the existing Docs scope.

Creation and replacement use separate keys and the existing SQLite claim/dispatch/outcome machinery. Tests demonstrate confirmed replay after reopening durable storage, account-namespace isolation, changed-payload conflict, same-key concurrency protection, stale revision rejection and unknown-outcome refusal without another write. A confirmed server creation grants read/replacement access only within its authorization namespace, without expanding the original append allowlist. The server cannot guard one logical week across arbitrary new keys/accounts; M3's future coordinator must retain that guard and separate week-to-Doc intents. No storage migration or deletion was introduced.

## Verification

- Server: **135 tests passed in 12 files**, full mocked suite duration 2.05 seconds; TypeScript strict checking, ESLint and production TypeScript build pass. This is an engineering test duration, not a network publication benchmark.
- Tests include local HTTP scopes, provisioning refusal with either new write gate on, current-policy checks, required keys, exact title restrictions, lost write replies, explicit tabs, oversized text, final-newline handling and supplementary Unicode offsets. Google writes have zero automatic retries.
- Initial sandboxed HTTP/OAuth callback tests failed because loopback socket binding was denied. The full suite passed with reviewed host loopback access; no test defect or outstanding approval rejection remains.
- Candidate files were prepared in an isolated temporary copy, then copied to the selected local server repository with original-file checks to preserve unrelated work. Credentials, private environments, mounted storage and operational history were not modified.
- No Groq/model request, live Google call, new Doc/draft/email, Git push or Railway deployment occurred. Existing canonical pulse content and its confirmed append history were not changed.

Key server changes: `src/schemas/docs.ts`, `src/server.ts`, `src/app.ts`, `src/google/workspace.ts`, configuration/auth/write-policy/HTTP scope routing, and confirmed-create lookup in `src/persistence/operations.ts`. New tests are in `tests/unit/document-publication.test.ts`; existing Google and MCP HTTP/stdio tests were extended. The server's `docs/weekly-publication.md`, safe environment examples and remote verifier describe the eight-tool candidate. Version/package lock are aligned at 0.2.0; dependency versions are unchanged. M3 updates are this report, implementation-plan/current-status navigation, MCP integration notes and learning log.

## Limits and next dependency

Body reads return paragraph text, not a complete rich-document representation. Tables, inline objects and additional section breaks mark a body unsuitable for replacement. Plain replacement is destructive and may reset formatting. No formatting, PDF/page-count or Drive-permission inspection capability is implemented; one-page layout and recipient access still require manual verification. Write confirmation is not readback verification. The new result flags explicitly retain these limits; primary acceptance has not been narrowed.

Next deploy the reviewed server candidate with `DRY_RUN=true`, all five write gates off and provisioning disabled, preserving one replica and the `/data` volume/history. Verify authenticated eight-tool runtime discovery, structural schemas/version, forced create/replace previews, Google authorization and restart persistence before adding M3 calls. Then implement separate durable creation/replacement client intents and confirmed week-to-Doc mapping using the discovered schemas, and prepare an exact-action live pilot for review. The previously confirmed 2026-W48 append must not be blindly republished.

Full Phase 6 remains in progress. Phase 7 still needs sending a recorded draft, reconciliation/status behavior and explicit unattended-action authorization policy. A locally passing server release is not external delivery acceptance.


## Authorized Railway deployment and restart — December 13, 2026

The user explicitly approved deployment. Pushed the 23 tested source/test/documentation files to the selected repository's `main` branch in [commit `3af43a7cfe5c544ccdfa5e243cb18ce2f69c92d5`](https://github.com/priyank-agrawal-101/google-workspace-mcp/commit/3af43a7cfe5c544ccdfa5e243cb18ce2f69c92d5). Railway automatically built and activated deployment `32718362-00b0-4ada-8407-70b614efc787`. The deployment details' GitHub link matched that exact commit. The UI reported successful/active deployment, Dockerfile build, one replica and the existing volume attached. Container startup was logged at 08:53:25 IST; the explicit Restart action produced another `HTTP_STARTED` at 08:57:17 IST with the same volume mount.

Before pushing, read-only Railway variable inspection confirmed `DRY_RUN=true`, provisioning false, legacy append/draft/send gates false and `MCP_BEARER_SCOPES=mcp:read`. New create/replace gates were absent and therefore defaulted false. Authenticated runtime checks subsequently confirmed all five write gates false and global dry run true. No variable, scope, credential, volume, sharing or billing setting was changed. Railway displayed a past-due subscription notice; it did not prevent this deployment, and billing was not modified.

| Check | Result | Evidence |
| --- | --- | --- |
| After deployment | `MCP_DEPLOYMENT_VERIFIED`, v0.2.0, protocol `2025-11-25`, 8 runtime schemas, validated Google access, 5 forced previews; 9 HTTP requests, 4.752 seconds | `data/archive/runs/mcp-deployment/34fedd3e8d754f8e937226e3d27cc4a8/verification.json` |
| After explicit restart | Same version, 8 schemas, validated Google Docs/Gmail compose scopes, no missing scopes, all write gates off, 5 forced previews; 9 HTTP requests, 4.607 seconds | `data/archive/runs/mcp-deployment/4ef4408188bc4d2e8471fb00a998a23e/verification.json` |
| Credential-free endpoints after restart | `/readyz` 200, unauthenticated `/mcp` 401, `/admin/credentials` 404 | Observed read-only GET checks |

The temporary deployment-verification script reused M3's bounded SDK transport/result/schema normalization with an explicit extension limited to the two new synthetic previews. It validated discovered schemas before tool calls and allowed only auth/discovery plus exact five-preview argument sets. Every preview forced `dry_run=true` and false confirmation. Body read capability was discovered but no real Doc body was requested. Reports contain structural schemas and allowlisted account/scope/gate fields, not tokens, account identity or raw provider bodies. The initial sandboxed network attempt failed with `MCP_CONNECTION_FAILED`; reviewed network access completed the checks. Browser approval review initially rejected read-only clicks because their controls were omitted from long interface evidence; fresh concise control evidence established their read-only effects and the checks succeeded. No action remains blocked by that review.

No document was created/replaced/appended, no draft/email was created/sent, and no model call occurred during deployment verification. The previous confirmed 2026-W48 append history remains intact. This verifies authorization persisted through the tested deployment and explicit restart; it does not establish long-term refresh or backup/restore recovery.

**Next task:** implement M3 create/read/replace adapters and separate durable creation/replacement intents using the captured eight-tool runtime contract, preserve one logical-week-to-Doc mapping, and prepare an exact-action live publication pilot for review. Automatic publication acceptance, manual layout/recipient-access verification, saved-draft sending and unattended-action policy remain pending. Deployment/discovery is complete; full Phase 6 acceptance is not.


## M3 integration — December 13, 2026

Implemented `integrations/weekly_docs.py`, scoped dynamic create/read/replace dispatch in the existing MCP boundary, CLI commands and schema-5 separate `doc_effects` checkpoints. M3 version/package are 0.6.1. The adapter validates discovered schemas and exact argument sets, retains the created Doc ID before replacement, preserves revision/tab in a separate review package, stops on unknown outcomes and records confirmed replacement independently from exact body readback. Failed readback permits a read-only verification retry, not another write. Creation/replacement use one immutable intent each per logical report week; neither may overlap a legacy append intent. Automatic delivery remains disabled, and both live writes require an explicit review confirmation flag plus server policies.

Twenty new tests cover actual deployed v0.2 schemas, JSON/SSE previews, complete mocked create/review/update/readback, zero-request replays, restored state, atomic claims, ambiguous create/update, definitive refusal, disabled/missing auth, stale revisions, mismatched target/schema, changed review packages, transport payload refusal, legacy overlap and required CLI confirmation. All **155 M3 tests pass**; Ruff lint/format, strict mypy, sdist/wheel build, dependency consistency and secret heuristic pass. No server code or Railway settings were changed in this integration step.

Before touching the actual database, backed up schema 4 to `data/private/before-weekly-doc-schema5-c597d88b378148c3ba16da8ce2acb3b0.sqlite3`. Migration preserves the confirmed append checkpoint. The selected 125-word 2026-W48 report was revalidated and packaged at `data/archive/runs/weekly-documents/c82008273db14d7a95313e8d51d99615`. Preparation returned `DOC_EXISTING_PUBLICATION`, correctly retaining its confirmed existing-Doc publication and making this package preview-only; no new creation intent was registered for that already-published week.

The standalone new `preview-weekly-doc` command passed against Railway: `DOC_WEEKLY_PREVIEW_READY`, v0.2.0/protocol `2025-11-25`, all eight discovered tools, validated Google authorization, both exact real-report create/replace previews forced dry run, all write gates off; **6 HTTP requests, 3.055 seconds**. Initial private evidence is `data/archive/runs/weekly-doc-checks/a8628bd8433e4430b2ce9832b8859d2a/result.json`. The final adapter preview explicitly records both successful dry-run statuses at `data/archive/runs/weekly-doc-checks/8a00dbfb013348beb2ba5fed427b766f/result.json`: **6 HTTP requests, 3.037 seconds**, with the existing publication protected. A read-only comparison against the pre-migration backup confirmed the entire legacy publication row is unchanged and the actual database has zero new create/replace intents. No new Doc, replacement, append, draft, email or model call occurred.

See [weekly Docs usage](../docs/weekly-docs.md) for preparation, separate exact-action reviews, create, update, read-only verification and restoration. The next live step requires a newly validated reporting week or a separately agreed test workflow; the already-confirmed 2026-W48 report cannot be silently republished. Full Phase 6 still retains manual page-layout/recipient-access limits, and Phase 7 saved-draft sending and unattended authorization remain pending.

## Approved W49 live pilot — December 13, 2026

The user approved the exact 132-word W49 report and temporary Docs-only permissions. A newly acquired snapshot supports 793/793 analyzed reviews for November 30–December 6; Apple returned an empty feed, explicitly disclosed in the report. The earlier W48 publication/send history was preserved.

The dedicated Doc was created once, its revision package prepared, then its exact body replaced and verified through MCP. The initial body-read request hit Google's `INVALID_ARGUMENT`; the user-approved two-line read-projection fix passed 145 server tests and deployed as commit `0ce5bbcbf288239949f498a0ecb398c41e3c2943`. The same existing Doc then read successfully; no second Doc was created. Creation/revision preparation/replacement-readback used 5/5/7 requests. Confirmed replay made zero requests. Google body readback passed again after all temporary gates/scopes/title settings were restored, with authorization still validated and all five write gates off.

AI-assisted browser inspection at 75% document-view zoom confirms the content fits on the first page and the Doc is private to its owner. This is not independent human review; additional recipient access remains unverified. The W49 report has local Markdown/JSON/HTML exports. No W49 Gmail draft/email was created or sent. See [Phase 8](phase8-report.md) for recovery, review provenance and remaining acceptance gates.
