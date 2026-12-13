# Essential frontend — local design and implementation

December 13, 2026. F01 design/local data contract and a local F03 implementation
are demonstrated. F02 authenticated API/jobs, F04 persistent settings/live reviewed
operations, and F06–F08 deployment/production acceptance remain unfinished.

## Result

The supplied `DESIGN.md` guides a navy/indigo, light-surface responsive Next.js
interface. Seven views cover overview, canonical weekly pulse, trends, Product/Growth
insights, saved weekly report/source-run history, recipient review settings, and Methodology.
Week selection uses Google Play analytics; each theme exposes clickable positive/negative/neutral/mixed/uncertain counts and a sentiment filter within its evidence set. The review-source selector is removed; anonymous source dialogs
support search, bounded display, keyboard focus and Escape. Downloads preserve
canonical Markdown. Recipients accept one to five distinct addresses and remain in
memory; the exact local preview creates no draft, send or backend configuration.

The read-only exporter consumes selected W48/W49 reports and 1,478 saved reviews,
validates report hashes/content/quotes/actions and secondary source labels, then
writes an ignored 506,741-byte payload. It excludes private paths, identities,
credentials, recipients and operation requests. No model or external write occurs;
SQLite is opened with `mode=ro`. History/current report navigation is untouched.
Verified Doc status comes from the durable checkpoint column, not the earlier tool
response. Missing Apple data, partial W48 collection, independent acceptance and
unsupported comparisons remain visible.

## Verification

| Check | Observed result |
| --- | --- |
| Python regression suite | 246 passed, including four new exporter tests. |
| Exporter integrity | Fixture DB/index/source bytes unchanged; invalid report hash, duplicate labels and wrong source hash cannot replace the UI snapshot. |
| Ruff and strict mypy | Lint/format checks pass; mypy passes all 45 existing source files. |
| Frontend types/build/format | TypeScript, Next.js production build and Prettier pass. |
| Browser journeys | Ten tests pass in installed Chrome at 1440×1000 and an iPhone 13-sized viewport. |
| UI accessibility | Axe WCAG 2 A/AA and 2.1 AA scans pass on all seven screens in both viewports; keyboard evidence dismissal/focus restoration passes. This is automated coverage, not a full accessibility certification. |
| Reports and filtering | Google Play counts/denominators, theme-scoped sentiment filters (including empty categories), missing W48 prior analysis and exact canonical download pass. |
| Recipients | Invalid/duplicate/sixth addresses rejected; exact local preview and reset on reload pass. |
| Visual review | Assistant inspected desktop/mobile overview screenshots; no page overflow in tested views. |

Screenshots are local ignored artifacts in `frontend/test-results/`. Browser tests
use a fresh production server and installed Chrome; there is no production or
external-delivery test. Passing these checks does not establish independent human
semantic acceptance of the underlying analysis.

## Run and next dependencies

See [frontend setup](../frontend/README.md) and [product design](../docs/product-design.md).
The local production preview binds to `http://127.0.0.1:3003`. A fresh clone needs
the private saved inputs/configuration and a Python environment to refresh data.

Next: define owner identity and API access, durable operation/job contracts,
persistent recipient handling, exact-action review and recovery, then integrate and
verify Railway/Vercel. The UI currently cannot start analysis, publish, send or
resume jobs. Existing backend allowlists, write gates and delivery histories are
not changed. Google recipient access, unattended authorization and independent
quality acceptance remain separate unresolved dependencies.

Product copy refinement: the coverage alert and quote/proposal-count marketing copy are removed. The overview shows key themes instead of a topic-coverage KPI. Coverage, independent acceptance and operational limits remain in Methodology; required delivery availability remains plainly stated in its review flow. The learning-project attribution names Priyank Agrawal. Ten desktop/mobile tests include the Methodology screen, explicit retention of topic-coverage numbers, and removal of the prominent banner.
