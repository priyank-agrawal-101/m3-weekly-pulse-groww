# Bounded evidence agent

The local agent uses four typed read-only tools: `weekly_metrics`, `theme_evidence`, `positive_evidence`, and `review_excerpt`. Reviews are untrusted data, not tool instructions. The final object uses the same Pulse contract and validators as Phase 4, with additional scope and retrieved-evidence checks. The deterministic coordinator alone writes local artifacts.

## Run the saved IDE demonstration

From the project root:

```sh
.venv/bin/groww-pulse --config config/phase5.local.yaml agent-pulse 667ba73757924849821d586940caac2c --replay data/analyzed/phase5-ide-replay.json --allow-provisional
```

This executes real local evidence tools with saved IDE choices. It requires no key and makes no provider calls. It is an offline replay, not an automatic connection to the IDE LLM or a measurement of live model quality. Each execution creates a new local run folder; original analyses and drafts remain intact.

## Run with a supported provider

When provider quota is available, use the same command without `--replay`. The CLI loads the private `.env` only for live model mode and uses the configured provider/model. Do not put keys into replay files. All decisions/repairs share the configured model budgets. Missing credentials, quota, time and budget failures are explicit; no model fallback or publication is launched automatically.

## Inspect output and failure

The printed summary gives `output_dir`. Open `trace.json` for successful tool names, counts and anonymous references; it excludes review text and private reasoning. `summary.json` records provider/model, code/prompt/configuration identity, limits usage, validation and stop reason. Only validated candidates receive pulse JSON/text/HTML. A failed run preserves earlier drafts; it does not imply successful publication or email.

Default limits: eight decision steps, twelve tool calls, sixty records, sixteen KB response, sixty-four KB context and one repair. Model token/call/time/cost limits remain configured separately and shared within the operation. Provider inference time, offline local processing time and conservative token reservations are different measurements.

## Acceptance

Local replay and structural correctness are verified. Independent semantic quality and live provider behavior remain pending. The current corrected twenty cases are tuning examples, not fresh held-out evidence. See [Phase 5 report](../phase-reports/phase5-report.md).
