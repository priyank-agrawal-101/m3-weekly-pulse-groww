# Gmail draft preparation and previews

M3 v0.7.0 prepares a plain-text email from the validated Pulse and its confirmed Google Doc link. It supports draft creation after exact-action review and separate draft/send previews. It does not send email, or claim that a direct new-message send delivers a saved draft.

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  prepare-email data/analyzed/current-pulse --to YOUR_PRIMARY_EMAIL
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  preview-email-draft PACKAGE_DIRECTORY
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  preview-email-send PACKAGE_DIRECTORY
```

Recipients must contain **1–5 distinct valid email addresses**. The future frontend must support adding/removing entries, disable additions at five and show validation for missing/invalid/duplicate addresses. M3 enforces the same boundary before dispatch; the selected production server is configured with `EMAIL_MAX_RECIPIENTS=5`. The approved pilot uses only the primary address. Recipients are supplied explicitly with repeated `--to` arguments; they are never inferred from the Google account. Private packages under `data/archive/runs/emails` contain the exact `email.txt`, request, Pulse, validation and manifest. No recipients are stored in public configuration. Without `--to`, preparation produces a placeholder preview package and returns `GMAIL_RECIPIENT_REQUIRED`; live creation is blocked and no draft intent is recorded.

Preparation revalidates source evidence, metrics, privacy and the word limit. The email body is the same canonical rendered report plus the confirmed Doc URL. A legacy append must be CONFIRMED and match the exact report's payload; a new weekly replacement must also have verified body readback. Unknown publication, mismatched content or references, missing data and invalid recipients stop preparation. Layout and recipient Doc access still require manual verification before delivery; creating a draft does not verify either.

A logical-week draft intent is durable in schema-6 `gmail_drafts`, with exact payload hash, stable key, request and PREPARED/IN_FLIGHT/CONFIRMED/UNKNOWN/FAILED states. A confirmed same-package rerun returns the saved draft ID without another HTTP request. Changed payloads conflict. An explicitly approved correction before any live dispatch can use `prepare-email ... --revise-prepared`; this atomically changes only a PREPARED intent and creates a new immutable review package. Older packages become stale. This flag cannot change confirmed, in-flight, failed or unknown effects, and does not erase external history.

Live draft creation requires review of the exact recipients, subject/body and target Doc link, then the server's Gmail compose/write scope, draft gate, exact recipient allowlist, global dry run off and the explicit command flag:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  create-email-draft PACKAGE_DIRECTORY --confirm-create-draft
```

The application checks discovered schemas, Google authorization and draft policy before an atomic dispatch claim. Confirmed creation records a validated draft ID and `email_sent=false`. A timeout, missing confirmed reference or crash after dispatch remains unknown; stop and inspect externally rather than retry with another key. The transport never retries writes and refuses every live `gmail_send_email` call. Restore global dry run and disabled gates after any approved draft pilot.

The two previews force `dry_run=true` and false confirmation flags even when server settings are live. They do not create a draft or deliver a message and cannot advance live checkpoints. Send preview is a separate new-message preview, not sending a recorded draft. Private sanitized evidence lives under `data/archive/runs/email-checks` with scopes/gates, server/schema status, elapsed time, HTTP count and precise draft/sent flags; recipient/body/provider error text and credentials are excluded from summaries.

Backup/restore now includes `gmail_drafts` as well as document histories. Preserve uncertain/in-flight records and the Railway volume-backed operation history. Earlier M3 versions cannot open schema 6; retain compatible code when recovering. Full sending requires a discovered send-existing-draft capability, reconciliation/status support, agreed authorization policy and the remaining release/recovery gates. No automatic sending is enabled by this implementation.

## Sending the saved draft — M3 v0.7.1 / server v0.3.0

The critical send/status extension is deployed and integrated. The transport still refuses live direct `gmail_send_email` calls; it permits only an explicitly reviewed `gmail_send_draft` request bound to a confirmed draft ID and unchanged approved content.

After an approved `create-email-draft` run confirms the draft, prepare the separate send package:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  prepare-saved-draft-send DRAFT_PACKAGE_DIRECTORY
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  preview-saved-draft-send SEND_PACKAGE_DIRECTORY
# Only after exact-recipient/content review and scoped server send enablement:
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  send-saved-draft SEND_PACKAGE_DIRECTORY --confirm-send
```

A send package contains the exact draft ID, recipients, subject/body and a separate stable send key. Schema 7 adds a durable `gmail_sends` checkpoint keyed by logical reporting week. M3 blocks changed payloads and unknown/in-flight/failed attempts; confirmed replay returns the saved message reference without HTTP requests. The server separately reserves that account/draft ID across keys, preventing a new key from bypassing success or uncertainty. Shared quotas and zero automatic Google write retries apply.

The server sends through `users.drafts.send` using the recorded draft ID and exact approved MIME content. Any edits made to the Gmail draft are replaced by the approved content in that send request; it does not send a separately created new message. The server requires its confirmed draft-creation record to match the approved normalized email. The existing Gmail compose scope suffices; no mailbox-read scope is added. A confirmed API response establishes sending acceptance, not recipient receipt or access to the linked Doc.

A forced saved-draft preview can also run against an email preparation package before a live draft exists; it uses a synthetic ID and records target access unchecked. Such a preview is never delivery proof.

For lost replies, inspect the exact operation without sending again:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  inspect-email-draft DRAFT_PACKAGE_DIRECTORY
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  inspect-email-send SEND_PACKAGE_DIRECTORY
```

`gmail_get_operation_status` reports account-scoped local server history. M3 checks its canonical payload hash and confirmed draft/message references before reconciling client state. A succeeded matching record can confirm an unknown client operation without another write. `not_found`, dispatching or uncertain states do not authorize retry or new keys; inspect externally when local history cannot settle the outcome. A missing remote record does not erase a local confirmed send. Existing histories survive migration/restore; retain both client and Railway operation history and compatible code.

All automatic-delivery, live-action approval, recipient Doc-access and release/recovery acceptance gates remain in effect. This implementation introduces no schedule, mailbox search or automatic resend.
