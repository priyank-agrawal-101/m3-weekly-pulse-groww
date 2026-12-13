# M3 project conventions

- M3 completion work is on hold. Follow docs/next-action-plan.md when the user explicitly resumes it; preparing that plan does not authorize implementation, deployment, scheduled jobs or external delivery.
- Keep application code in src/groww_pulse, organized by responsibility. Add files only for implemented behavior.
- Canonical sanitized inputs belong in data/normalized. Do not persist raw reviewer identities or print credentials/private keys.
- Write new analysis attempts to data/archive/analyzed and run outputs to data/archive/runs. Keep historical evidence immutable.
- User-facing weekly reports belong in data/pulse with ISO-week names. Use export-pulse to promote a selected validated report; do not automatically promote experimental attempts.
- Preserve the canonical Pulse content and derive output formats from it. Verify metrics, exact source quotes, action evidence, privacy, coverage and the 250-word limit.
- Maintain data/analyzed/current and current-pulse as navigation to the selected result. Historical compatibility links support earlier references; do not rewrite archived metadata during cleanup.
- Keep README concise with current output/status and links. Put design/setup in docs and phase verification in phase-reports. Follow docs/project-conventions.md.
- Run checks appropriate to changes. Existing engineering checks are pytest, Ruff and mypy. A local export needs no model calls. Keep live provider calls bounded when the task requires them.
- Report engineering checks, IDE replay, live model behavior, semantic review and external delivery separately. Never claim independent human review without an actual independent human reviewer.
- Respect the user's authorized scope and preferences. Missing credentials/connectors are explicit dependencies; complete available local work without inventing external success.
