# Google Docs and Gmail — MCP Discovery

## Current decision

**Connector setup is deferred to phases 6–7 at the user's request.** Phase 0 inspected existing tool availability and public candidate source code; it did not install/authenticate a Google server, advertise its runtime schemas, publish a document, or access a mailbox.

Current connected MCP namespaces: GitHub, Alpha Vantage, and Node REPL. No Google Docs/Gmail tools are exposed. Local configuration inspection likewise found no named Google server; table names alone would not prove connectivity even if one existed.

MCP tools inside a development assistant do not automatically become available to a standalone Python application. The project must later have its own reachable authenticated MCP server or a supported managed connector runtime.

## Candidate matrix

| Capability | Workspace MCP candidate | Separate Gmail candidate | Live verification |
| --- | --- | --- | --- |
| Create/read/edit a Doc | `create_doc`, `get_doc_content`, `modify_doc_text`. | Not applicable. | Deferred. |
| Style/inspect/export a Doc | `update_paragraph_style`, `batch_update_doc`, `inspect_doc_structure`, `export_doc_to_pdf`. | Not applicable. | Deferred; PDF export may create a Drive file rather than immediately return local bytes. |
| Create a draft | `draft_gmail_message`. | `create_draft`. | Deferred. |
| Send the existing draft ID | Not found in the inspected Workspace revision. | `send_draft(draft_id, account)`. | Deferred. |
| Search/read for reconciliation | `search_gmail_messages`, message-content tools. | `search_emails`, `list_drafts`, `read_email`. | Deferred; lookup alone does not guarantee unique reconciliation. |

Candidate references:

- [taylorwilsdon/google_workspace_mcp](https://github.com/taylorwilsdon/google_workspace_mcp), inspected revision `bccfe86943caef431ebd10f1c4e2d1467beeb0f7`, package metadata `workspace-mcp==2.7.1`, MIT, Python 3.11+.
- [gsarailidis/multi-account-gmail-mcp](https://github.com/gsarailidis/multi-account-gmail-mcp), inspected revision `cb8e78263f464b534970b98be536afe3e406cf80`, source version `0.1.0`, MIT, Python 3.10+.

These are independently maintained candidates, not Google-endorsed integrations. No server is selected as production-ready yet. Prefer a suitable course/managed connector if it supplies the exact capabilities without bespoke application auth wiring.

## Concrete source signatures inspected

The signatures below come from pinned candidate source; they are **not runtime-advertised JSON schemas**. Injected `service` parameters are managed by the server and should not be sent by our application.

```python
# Workspace candidate
create_doc(service, user_google_email: str, title: str,
           content: str = "", folder_id: str = "root") -> str

# Separate Gmail candidate
create_draft(subject: str, body: str, account: str | None = None,
             to: list[str] | None = None, ..., html: bool = False) -> dict
send_draft(draft_id: str, account: str | None = None) -> dict
```

Observed source return shapes:

```json
{"account": "configured-alias", "status": "draft_saved", "draft_id": "provider-draft-id"}
```

```json
{"account": "configured-alias", "status": "sent", "id": "provider-message-id", "thread_id": "provider-thread-id"}
```

Values above are schema illustrations, not actual mailbox results. Workspace create/read/edit tools return text, so the application adapter must validate and normalize document references/results rather than assume every MCP tool returns typed domain JSON.

**Important finding:** Workspace's `send_gmail_message` creates/sends a new message. It does not accept the previously created draft ID in the inspected signature. Draft creation followed by an unrelated send does not satisfy this project's recorded-draft workflow. A compatible separate server or server-side extension is needed unless a later release adds the capability.

The separate Gmail candidate delegates `send_draft` to `POST /drafts/send` inside the server. Its shared HTTP helper retries 429/5xx for all methods; that behavior needs review/reconciliation safeguards before automatic writes are adopted. An MCP server can retry internally even when our client does not.

## Transport, auth, and tool selection

- Workspace documents stdio and Streamable HTTP, server-managed OAuth, and configurable service/tool tiers. Draft creation is in its extended tier; some advanced Doc tools require complete tier.
- Request only required services/tools; do not expose all Google write capabilities to the analysis agent. Dynamic tool discovery should normalize names, schemas, error results, and result references.
- These self-hosted candidates require one-time OAuth client/account setup. MCP removes bespoke OAuth/REST code from our app, not the need to authorize an account. The user has deferred that setup.
- Do not run a server's general setup command if it edits global assistant instructions/config automatically without first understanding its scope. A project connection can be configured explicitly at integration time.
- For local learning, use a single intended account with minimum practical permissions. Shared/remote hosting requires its own identity/access design.

## Phase 6–7 acceptance work

1. Connect the actual server/runtime and inspect `tools/list` schemas, authentication, account selection, and tool tiers.
2. Publish/read back the canonical pulse; inspect page layout and recipient access without making it public by default.
3. Create a draft and send **that draft**, capture IDs, and verify result/error semantics.
4. Test partial failures, internal retries, ambiguous outcomes, and duplicate-send protection before configured automatic delivery.
5. Keep app integration MCP-first. Any Google HTTP/auth operations live behind a selected MCP server, not a bespoke REST fallback in the application.

## Learning checkpoint

Phase 0 executed a real GitHub MCP `get_file_contents` read to inspect these candidates. Its advertised inputs included required `owner`/`repo` and optional `path`/`ref`; the result contained text plus an embedded resource. That is a real tool invocation, distinct from reading a source function signature and assuming it is connected.

The app's **MCP client** discovers/calls tools; the **MCP server** manages the external capability; the **model** can select approved evidence tools; the deterministic **delivery coordinator** controls Google writes and recipient configuration.
