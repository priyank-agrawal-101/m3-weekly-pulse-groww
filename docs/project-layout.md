# Project layout and migration

The primary report is `data/pulse/2026-W48.{json,md,html}`. `data/pulse/index.json` records the latest week, source analysis, original archive location, validation hash and export hashes. The approved JSON and formatted HTML were preserved byte-for-byte. Markdown adds headings to the same canonical report text.

`data/analyzed/current` points to the selected immutable analysis; `current-pulse` points to its archived validated pulse; `current.json` provides export metadata. `themes.json` and quality-review links make the current project inputs easy to find.

Historical analysis/evaluation files moved to `data/archive/analyzed/`. Attempt output folders moved to `data/archive/runs/`; phase-0 outputs moved to `data/archive/phase0/`. Original source hashes, database identifiers, review notes and run metadata were not rewritten. Compatibility symlinks preserve former `data/analyzed/NAME` and `artifacts/runs/` paths. The project workspace hides these aliases and common generated caches through `.vscode/settings.json`; opening an old path still works. The archive remains available in the explorer.

A migration manifest at `data/archive/layout-migration.json` records all 176 original files with hashes and old/new paths. All old and archived paths were verified against those hashes. A database backup was made before migration. Normalized snapshots, private data and the live SQLite database were not relocated.

Configuration defaults and examples now direct attempts to `data/archive/analyzed/` and `data/archive/runs/`, while promoted reports use `data/pulse/`. Compatibility aliases are migration support, not the template for new projects.

## Promote a report

```sh
.venv/bin/groww-pulse --config config/phase5.local.yaml export-pulse data/analyzed/current-pulse
```

Select another validated pulse folder to promote a future report. The exporter checks its original validation hash, current source spans/metrics, action evidence and matching approved HTML manifest. It writes readable weekly files with atomic replacement and updates the index last. It does not call a model or publish externally. Original archived files remain intact. Older-week exports do not replace the latest-week pointers.

The weekly export is a presentation copy; retain the archived canonical source for evidence and recovery. Google Docs/Gmail status remains separate from a local export.
