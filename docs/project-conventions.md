# Reusable project conventions

Start projects with a small structure that separates source code, inputs, intermediate data, deliverables and history. Add modules when they have a real responsibility; avoid creating a code folder for every implementation phase.

```text
config/
src/<package>/
tests/
docs/
phase-reports/
data/{raw,normalized,analyzed,pulse,archive}/
README.md
AGENTS.md
pyproject.toml
.gitignore
.env.example
```

Private runtime state may need separate `data/state/` and `data/private/` folders. A raw folder can document an in-memory input policy when storing raw identities is inappropriate.

## Practices to adopt from day one

1. **Give deliverables readable names.** Use a business identity such as `2026-W48.md`; keep run IDs inside archive paths and metadata. Add a small index linking each report to its source and validation hash.
2. **Separate drafts from selected outputs.** Write attempts into immutable run folders. Promote only a validated, selected artifact to the user-facing folder. Never let a retry silently replace the current report.
3. **Use one canonical data contract.** Render JSON, Markdown and HTML from the same structured result. Calculate counts in code and validate quotes against source text. Avoid asking an LLM to recreate the same report for each output format.
4. **Version metadata, not filenames such as final-final2.** Record model, prompt, schema, dataset, taxonomy, quality policy and source hashes. Keep experiment details in archive manifests rather than the primary explorer view.
5. **Keep the README as an entry point.** Show the latest output, actual status, a short folder map, useful commands and links. Put setup detail in docs and historical phase outcomes in reports.
6. **Distinguish verification types.** Passing software tests, replay mechanics, live model behavior, semantic evidence review and connector delivery are different outcomes. Mark only what was demonstrated. A review by the implementing assistant is not independent human review.
7. **Make expensive work resumable and bounded.** Cache compatible results, checkpoint successful steps and respect provider stop/retry signals. Preserve retrieved evidence when a later stage fails. Do not make the user wait through long quota resets.
8. **Protect provenance during cleanup.** Archive before deleting, verify hashes, preserve source data and database identities, and retain compatibility paths for existing references. Keep credentials and generated/private datasets ignored from version control.
9. **Add repository instructions early.** Use AGENTS.md to state layout, validation, privacy, promotion and reporting rules so future assistant sessions follow the same practices.

For M3, the most useful lesson is to define the final output folder and naming scheme at the beginning. That would have kept the approved pulse visible even as evaluation attempts accumulated. A clean explorer should reflect a clean artifact lifecycle, with history preserved and current results easy to find.
