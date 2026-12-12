# Phase 5 — Bounded evidence agent

December 12, 2026 · Version 0.5.0

Status: software implemented; local replay verified. Live model quality, independent acceptance and connector delivery remain pending.

## Demonstration

The completed 685-review taxonomy-v2 analysis `667ba73757924849821d586940caac2c` feeds an actual read-only tool loop. IDE decisions select weekly metrics, positive evidence, negative evidence for the top three themes, an exact excerpt, and a final structured Pulse. The run executes six tool calls, five decision steps, five returned evidence records, zero repairs and zero provider calls. Its validated 119-word content hash matches the Phase 4 baseline.

Run folder: `/Users/priyank/Downloads/Priyank Explore/m3-weekly-pulse-groww/artifacts/runs/0244d6d580594bb7b059b4ac2a255067/agents/a919bb8252c64dcda02fe2e41246f3e8`. It contains pulse JSON/text/HTML, validation, a trace with tool names/counts/anonymous references, usage summary and baseline comparison. Replay choices are saved in `data/analyzed/phase5-ide-replay.json`.

## Boundaries and verification

Four typed tools are allowlisted. They scope retrieval to one imported week and analysis, validate assignment source hashes and exact spans, and return excerpts of at most 24 words. Unknown names, references, themes, offsets, extra fields and oversized requests are rejected. The model gets no shell, arbitrary file/network, publication, recipient or email tools.

The coordinator verifies scope/dates, metrics/order, source quotes, retrieved negative action evidence, positive inclusion, privacy and the 250-word limit before persisting a pulse. Actions must use distinct top themes. Failed candidates persist a safe status and trace, without a pulse or external write. Prior validated drafts are preserved. No additional model fallback runs after a budget stop.

Defaults cap eight steps, twelve tool calls, sixty returned records, sixteen KB per response, sixty-four KB context and one repair. Configuration also caps total model calls/tokens/time/cost. All agent calls and repairs reuse one client and its thread-safe provider budget; an enclosing combined workflow must pass that same client. CLI agent execution is sequential, with no concurrent classification launched. Conservative wire-schema estimates also bound offline/replay requests. A long provider retry is not required for local replay.

85 tests passed; Ruff and mypy passed. Tests exercise actual local retrieval, unknown/invalid tools, prompt-injection tool attempts, fabricated quotes/counts, unsupported actions, wrong scope, source-hash mismatch, response/context/record/call/token/time/step limits, bounded repairs and explicit replay provenance. Package wheel/source distribution built successfully.

## Quality and efficiency limits

The replay loop took 0.0033 seconds locally, excluding tool initialization and live inference. Its conservative token reservations were 69,923; these are not provider token usage. Provider calls/tokens/cost were zero for this demo; IDE inference usage/cost is unknown. Copying an existing validated baseline proves orchestration and structural parity, not independent agent quality or live speed. Earlier corrected cases are tuning. A fresh independent set and a live model run remain necessary before quality acceptance.

## Learning and next dependency

A model returns typed tool requests. Application code executes only scoped read-only tools, sends their results back as untrusted data, and validates the final Pulse. The model chooses evidence; the coordinator owns budgets, workflow state, persistence and any future delivery.

Next is Phase 6: inspect/configure a compatible Google Docs connector and add verified publication state/recovery. Publication acceptance still depends on quality review and Google layout validation. No Google document, Gmail draft or email has been created.


## Subsequent live Groq test

Dynamic tool selection is now verified: five read-only tools retrieved ten records. Groq blocked the final request with a 907-second Retry-After; no live final pulse passed validation. Provider schema/prompt fixes and 86 passing tests are recorded in [live report](phase5-live-report.md).
