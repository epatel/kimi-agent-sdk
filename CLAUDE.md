# Kimi Agent SDK

## About this project

Multi-language SDK monorepo (Go, TypeScript/Node, Python) exposing the Kimi Code (Kimi CLI) agent runtime to applications, plus the "Kimi Code" VS Code extension. All packages are thin clients over the `kimi` CLI: Go/Node spawn it as a subprocess speaking a JSON-RPC wire protocol over stdio; Python wraps the `kimi-cli` library in-process. Each package versions and releases independently.

Shared conventions:

- Per-package CLAUDE.md files in `go/`, `node/agent_sdk/`, `node/vscode_extension/`, `python/` carry package-local commands and constraints — read the one for the package you're touching.
- Ongoing goals and settled decisions live in [project-plan.md](project-plan.md); read it before starting multi-step work, append rather than rewrite.
- Never add agent-side logic (tool execution, approval policy, state) to an SDK — it belongs in the CLI; SDKs only surface it.

## Cards

Load a card when its trigger matches your task; cards are self-contained.

### Architecture
- [architecture](cards/architecture.md) — how SDKs connect to the CLI, repo layout, common streaming/approval flow
- [wire-protocol](cards/wire-protocol.md) — anything touching JSON-RPC framing, `go/wire/`, `protocol.ts`/`schema.ts`, or wire version gating
- [acp](cards/acp.md) — Agent Client Protocol support (`kimi acp`), editor integrations, choosing between wire/ACP/server surfaces

### Domains
- [go-sdk](cards/go-sdk.md) — working in `go/`: API surface, options, tests, lint
- [node-sdk](cards/node-sdk.md) — working in `node/agent_sdk/`: API surface, pnpm workspace, vitest, tsup
- [vscode-extension](cards/vscode-extension.md) — working in `node/vscode_extension/`: host/webview structure, platform VSIX packaging
- [python-sdk](cards/python-sdk.md) — working in `python/`: in-process design, kimi-cli pinning, make targets
- [examples-and-guides](cards/examples-and-guides.md) — touching `examples/` or `guides/`, or checking doc impact of API changes
- [releases-and-ci](cards/releases-and-ci.md) — version bumps, tags (`go-v*`, `py-v*`), publish workflows, path-scoped CI

### Decisions
- [thin-clients-over-reimplementation](cards/thin-clients-over-reimplementation.md) — why SDKs stay thin; where new capabilities land
- [python-in-process-choice](cards/python-in-process-choice.md) — why Python imports the CLI while Go/Node spawn it
