# Public access and visitor email implementation

December 13, 2026. Local implementation and engineering verification only.

## Result

Reports and analytics open anonymously at `/`; saved weekly reports have public
permalinks. Google owner authentication protects `/admin`, internal workflow
records, Settings, private Docs links and visitor delivery history. The existing
Google owner allowlist and frontend OpenID-only scopes are retained.

Visitors enter one email address without CAPTCHA or login. The backend constructs
the exact displayed report email, reserves one of three shared daily slots, and
returns an opaque receipt. Duplicate recipient/report-version requests reuse the
same daily record. Confirmed delivery can repeat on the next India day. Unknown
writes remain fenced and are reconciled without automatic redelivery.

The separate SQLite ledger lives on the M3 persistent volume. Explicit one-time
initialization, transactional reservations, process locking and fail-closed file
opening preserve capacity across restarts. A separate Workspace MCP lane applies
its own quota and duplicate protection immediately before Gmail dispatch. The
companion change is exported in `deploy/workspace-report-email.patch` against
Workspace commit `0ce5bbcbf288239949f498a0ecb398c41e3c2943`.

## Verification

- Full M3 Python suite: **280 passed**. Public/delivery tests cover concurrent
  capacity, case-insensitive duplicates, midnight expiry/reset, next-day repeat,
  missing state, uncertain restart/reconciliation, exact content and scoped access.
- Python Ruff lint/format and strict mypy: passed.
- Frontend production build and TypeScript/Prettier checks: passed.
- Frontend policy tests: **5 passed**.
- Real local Next/Python integration: **1 passed**, using synthetic signed owner
  sessions. Anonymous report access, denied administration, credential isolation,
  cross-origin rejection and bounded email requests were verified.
- Browser tests: **12 passed** across desktop/mobile, including keyboard/evidence,
  canonical download, public permalinks, hidden administration, mocked email
  confirmation and five public views with accessibility checks. The email journey
  also verifies remaining capacity refresh after submission.
- Companion Workspace suite: **153 passed**, including a real local MCP HTTP
  client against the isolated visitor endpoint with mocked Google operations.
  Owner tokens cannot use the visitor lane; its token cannot use owner MCP tools.
  Concurrent dispatch, independent cap, duplicate/restart/uncertain behavior,
  midnight rejection and sender/content validation were exercised.
- Companion TypeScript/build and targeted lint on changed files: passed. Full
  companion lint has three pre-existing unused-parameter errors in
  `tests/unit/send-draft.test.ts`; that unrelated file was preserved.

No Google emails, Docs writes, production deployments or remote repository
changes were performed. Mocked Gmail confirmation is engineering evidence, not
live provider acceptance or inbox receipt. Independent semantic acceptance was
not performed.

## Deployment and held work

The [deployment plan](../docs/deployment-plan.md) records the broader completion
backlog as on hold. [Public access and email](../docs/public-access-and-email.md)
provides current interfaces, secrets, companion installation, ledger provisioning,
two-stage manual rollout, verification and rollback.

Public browsing requires the new scoped read credential and API/frontend rollout.
Email remains disabled until both private ledgers, the connector capability and
matching Gmail sender authorization are configured. A controlled live owner test
must count toward the daily allowance. Preview must not use Production delivery
credentials or ledgers. Restored state must be reconciled with sending disabled.

## Subsequent production rollout

Public production acceptance and the separately authorized email rollout are
recorded in the deployment plan. This report's original local/no-live-write
statements describe implementation verification before that rollout.

The subsequently authorized production acceptance test confirmed one Gmail send
through the public visitor form. A replay returned the same receipt and preserved
the shared remaining quota at two. Both ledgers were backed up privately; no
owner Gmail write gate or frontend Google scope was changed. This live evidence
is separate from the original mocked engineering verification above.

An explicit production M3 redeployment subsequently passed readiness and retained
the original SENT receipt and two remaining shared slots. Public browsing and
visitor email are now enabled, with the wider completion backlog still on hold.
