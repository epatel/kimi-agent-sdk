# architecture

How the three SDKs and the VS Code extension connect to the Kimi CLI runtime.

All packages are thin clients over the external `kimi` CLI (Kimi Code) runtime — the CLI is the execution engine and holds all conversation, tool, skill, and MCP state. No SDK reimplements agent logic.

The CLI exposes several integration surfaces: the SDK wire protocol (`kimi --wire`, used by this repo), an Agent Client Protocol server for editors (`kimi acp`), and a local REST/WebSocket server (`kimi server`). The SDKs use only the wire protocol.

Two integration styles within this repo:

- **Go and Node**: spawn `kimi --wire` as a child subprocess and speak JSON-RPC 2.0, line-delimited, over stdin/stdout pipes (no HTTP or sockets). The wire protocol version is auto-detected from the CLI at startup and features are gated on it.
- **Python**: no subprocess — imports the `kimi-cli` Python package directly and drives its in-process runtime (`KimiCLI.create`, `CliSession.create`). This is why only Python hard-pins the `kimi-cli` version in `pyproject.toml`.

Common flow in every SDK: prompt → CLI streams wire events (text, thinking, tool-call, status, step-begin) → client surfaces them as an async iterator/channel → when the CLI needs an approval or an external-tool result it sends an inbound request that the client must answer before the turn completes. Turns are sequential and stateful: consume or cancel a turn before starting the next.

Layout:

- `go/` — Go SDK (`package kimi`), wire layer in `go/wire/`
- `node/agent_sdk/` — TypeScript SDK (`@moonshot-ai/kimi-agent-sdk`); wire logic lives in `protocol.ts` + `schema.ts` (there is no `node/wire/` directory)
- `node/vscode_extension/` — "Kimi Code" VS Code extension, built on the agent_sdk, bundles a native CLI per platform
- `python/` — Python SDK (`kimi-agent-sdk` on PyPI), in-process wrapper
- `examples/`, `guides/` — per-language samples and docs
- `scripts/` — release helpers (e.g. `check_version_tag.py`)

Env vars used across SDKs: `KIMI_API_KEY`, `KIMI_BASE_URL`, `KIMI_MODEL_NAME` (all also settable via SDK options).
