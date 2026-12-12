# Technology Stack — Phase 0 Decisions

## Verified environment and baseline

| Component | Decision / finding | Verification level |
| --- | --- | --- |
| Runtime | Use available Python **3.13.16**. Default `python3` is 3.9.6 and is unsuitable for the selected modern SDKs. | Interpreter executed. |
| Environment | Create a project virtual environment in Phase 1. Pip is available; `uv` is not currently installed. | Local inventory. |
| MCP client | Candidate baseline: official `mcp==2.3.0` Python SDK. | Public metadata/source inspected; dependency dry run passed. No Google client connected. |
| Typed schemas | Candidate baseline: `pydantic==2.14.4`. | Compatible resolver dry run; not installed in the app environment yet. |
| Model-provider adapter | Initial candidate: `openai==3.60.0`; keep model configurable. | Package metadata and official catalog inspected; no paid model call. |
| Storage | SQLite and sanitized JSONL artifacts. | SQLite 3.54.0 available in the selected interpreter; no application schema yet. |
| Input download | Phase 0 Google parser `google-play-scraper==1.2.7`; Apple JSON feed uses standard-library HTTPS/JSON. | Actual bounded download executed. Google parser installed only in a temporary directory. |
| Agent | One bounded read-only evidence agent with deterministic coordinator. | Architectural decision; implementation begins later. |
| Google delivery | MCP-first, specific server/runtime selected in phases 6–7. | Candidates inspected, setup deferred by user. |
| Testing/quality | pytest, formatting/linting, type checks, versioned evals, CI without live sends. | Planned; versions selected in Phase 1. |
| Dashboard/chat | Local CLI first; Phase 2 UI choice follows product/UX refinement. | Not selected/installed. |

`artifacts/phase0/phase0-dependencies.json` records the **wheel-only no-install resolution** of MCP, Pydantic, and OpenAI SDK together on Python 3.13. Thirty-one packages resolved; this is not a lockfile, runtime import test, or vulnerability audit. Generate the application lockfile and validate imports in Phase 1.

The temporary review client does not establish the production ingestion architecture. Its TLS/no-timeout defaults were corrected in our bounded utility; avoid using those defaults unmodified. Its private parsing functions and undocumented Google RPC may change.

## Provider/model comparison

| Option | What Phase 0 established | Remaining selection work |
| --- | --- | --- |
| OpenAI | Official catalog is reachable and the SDK resolves with our baseline. Catalog lists current model families including `gpt-6.2-sol` and `gpt-6-luna`. | Verify account access, exact model structured output/tools, quality, latency, and pricing on the evaluation workload. |
| Anthropic | Official model catalog is reachable; its model/tool documentation offers another provider candidate. | Add/resolve a separate SDK only if the comparison justifies it; no authenticated call was made. |
| Gemini | Official model catalog is reachable and documents structured output/function calling. | Verify a suitable text model, schema behavior, quota, cost, and multilingual quality before selection. |

Official catalogs: [OpenAI](https://developers.openai.com/api/docs/models), [Anthropic](https://platform.claude.com/docs/en/about-claude/models/overview), [Gemini](https://ai.google.dev/gemini-api/docs/models).

**Decision:** begin with a provider adapter and one evaluated model. Do not select a model solely from the name, an assistant's available model list, or a public catalog. Routing smaller/faster models and stronger-model fallback require the same quality gates and bounded budgets. Exact application model selection remains open until access/evaluation; no model credentials were requested or saved.

## Phase 1 work

Create `pyproject.toml`, the environment/lockfile, typed config, package entry point, and local state using this baseline. Validate imports and a reproducible build before calling the stack implemented. A vector database, multi-agent framework, or hosted service is not needed for the initial workflow.

## Phase 1 selected dependencies

Python 3.13 environment is now `.venv`. Runtime: Pydantic 2.14.4 and PyYAML 6.0.4; storage uses standard-library SQLite. Exact runtime/development transitive versions are in `requirements.lock`. CLI uses argparse. Ruff, mypy, pytest, build and pip-audit are installed. OpenAI/MCP SDK installation is deferred to the consuming stages; their Phase 0 resolutions remain candidate evidence, not application dependencies.

## Phase 3 selected provider

The user selected Groq `openai/gpt-oss-120b`. The implementation uses bounded
standard-library HTTPS to its OpenAI-compatible chat endpoint with strict JSON
schemas and independent Pydantic/source validation. No provider SDK was added.
Low reasoning effort is configured for this model; model-specific settings remain
explicit. Redirects are refused and the client identifies itself with an application
User-Agent. Private `.env` loading is limited to known provider keys for model
commands. Public catalog prices checked December 12, 2026 are USD 0.33 input and
0.71 output per million tokens; recheck on model/provider changes. Account-specific
TPM quotas differ from advertised developer-plan limits. See Phase 3 report for
actual live behavior, measured limits and remaining human evaluation.
