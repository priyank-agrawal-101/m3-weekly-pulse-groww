# Phase 1 operator flows

1. Create Python 3.13 environment and install the lockfile and package as in README.
2. Copy `config/app.example.yaml` to `config/app.local.yaml`. Paths are relative to the YAML file, not the shell directory. Select a completed Monday or omit it for the last completed week in the configured timezone.
3. Run `groww-pulse --config config/app.local.yaml check-config`. Invalid settings return exit 2 with field names, without echoing sensitive values.
4. Run `preview`. stderr reports foundation progress; stdout returns JSON with execution ID, weekly identity, status and duration. `FOUNDATION_READY` means local configuration and checkpointing work, not that reviews or a pulse were produced.
5. Run `runs` for the latest 50 executions, then `inspect EXECUTION_ID` for details.
6. Run `backup NEW_FILE`; restore using `restore BACKUP NEW_DATABASE`, inspect it through a local configuration copy, and only then switch the normal database path. Destination files must not exist.

Missing files, unknown executions, invalid YAML and database/recovery errors return exit 2 with a safe operational hint. Phase 1 has no fetching or authenticated calls. Model/MCP settings and resource limits are configuration contracts for later phases; enforcement belongs to the stages that consume them. Automatic delivery is rejected until integration checks are implemented.

## Phase 2 import and inspection

Set `input_paths`, an optional `source_mapping` path, snapshot identity and reporting week in local YAML. Run `groww-pulse --config config/app.local.yaml import-reviews`. Inspect the returned execution and coverage summary, then use `inspect EXECUTION_ID` and `import-decisions EXECUTION_ID --limit 100`. `INPUT_READY` provides current-week sanitized reviews for analysis. `NO_DATA` gives an explicit empty-week outcome. An import failure records a failed ingestion stage and preserves earlier runs. Correct the input/configuration and start a new attempt.

The example selects the existing combined JSONL snapshot. Use the matching snapshot ID when a manifest exists. The latest completed week is the default; an explicit completed Monday selects another week. Source date bounds and retrieval timestamps should accompany interpretation of weekly counts. See `ingestion.md` for eligibility, privacy, mappings and optional Apple download behavior.
# Phase 3 operator extension

Use a completed import ID and its immutable weekly input; importing a different
snapshot is a separate operation. Configure Groq/model and private `.env`, then
run `discover-themes ID NEW_FILE`. Review/approve and freeze the taxonomy file.
Run `analyze ID --themes FILE` to classify every eligible weekly review. `inspect
ID` exposes analysis IDs and persisted summaries; open the corresponding
`data/analyzed/ID` artifacts for metrics and exact anonymous evidence.

If a run is interrupted, completed batches remain in SQLite. An unfinished
attempt may retain `IN_PROGRESS`; it is not a success. Rerun with the same import,
model and frozen themes to reuse revalidated successful assignments and retry
failures. A new attempt records its own summary. Incomplete output retains the
full denominator and returns exit 3. Invalid config/credentials/operations return
exit 2. No-data runs do not fabricate themes or quotes.

Export `eval-candidates`, fill actual human labels in a fixed held-out set, and
run `evaluate` with matching frozen themes and predictions. An unreviewed set
returns `NEEDS_HUMAN_LABELS`. Use `--baseline` for non-regression comparison.
No analysis or evaluation command creates a pulse, document or email.



## Phase 5 local pulse

Run `agent-pulse ANALYSIS_ID --allow-provisional`, optionally with a saved `--replay` file for offline IDE mechanics. Read the top themes, valued experience and proposed actions in `pulse.txt`; inspect anonymous evidence and tools in `trace.json`. An explicit FAILED/stop reason leaves earlier drafts available. No document or email appears until later connector phases. [Detailed commands](agent.md).


## Essential frontend flows — F01

These are design tasks, not implemented screens. Start with the project owner; define team roles before shared access. Detailed tasks are in [frontend-roadmap.md](frontend-roadmap.md).

1. Select a completed week/store scope → see coverage and current pulse → expand anonymous quote/action evidence.
2. Open comparisons/sentiment → see counts/denominators → inspect available changes or the reason a comparison is unavailable.
3. Open Product/Growth insights → inspect request/positive-experience groups → follow evidence without treating proposals as accepted work.
4. Open run history → inspect progress/results → resume only supported steps; uncertain effects route to reconciliation.
5. Add 1–5 recipients → validate duplicates/invalid input → prepare a supported report/Doc/email operation → review its exact target/content → confirm → inspect its recorded outcome. Recipient entry must not change server gates/allowlists. Unattended delivery remains unavailable until separately implemented/authorized.
Optional later, under Product Phase 2 P01/P02: select/accept a proposal and record team owner/status/history. This is not a dependency of the essential frontend.

F01 must specify desktop/mobile navigation, loading/empty/error/provisional states, keyboard/focus and accessible form errors. Implementation then connects the real API; preview/production hosting follows validation. Show Doc recipient-access limitations until verified, keep private recipient details out of shared caches, and keep settings/technical details out of the ordinary report-reading flow.
