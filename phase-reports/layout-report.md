# Layout cleanup — December 12, 2026

Stable user-facing reports were created at data/pulse/2026-W48.json, .md and .html, with an index linking the selected validated source. Approved JSON/HTML and canonical report content are unchanged. No model or external-service calls were needed.

176 historical files moved to data/archive with hashes verified at old and new paths. Compatibility symlinks preserve previous file links and IDE tabs. The database was backed up; normalized inputs, private data and live state were not relocated. Current-analysis/pulse pointers and workspace visibility now expose the useful result without historical aliases/caches overwhelming the explorer.

Configuration defaults/examples use archive paths for attempts. The explicit export-pulse command revalidates source content and action evidence, preserves approved HTML, writes weekly copies atomically and records provenance. Tampered content cannot replace the selected export. The main README is concise; reusable conventions and AGENTS.md establish the practice for future sessions/projects.

Verification: 88 tests pass; Ruff and mypy pass. Export repeatability, unchanged original artifacts, changed-content rejection, archived file hashes, compatibility paths and matching selected report files were checked. Google publication/email remain blocked by missing connectors; cleanup does not change their status.
