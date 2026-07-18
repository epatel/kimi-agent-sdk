# Project Plan — Kimi Agent SDK

Shared plan for agents and contributors. Read before starting multi-step work; append to sections rather than rewriting them. Settled decisions should not be reopened without flagging here.

## Goal

Provide thin, language-native SDKs (Go, Node, Python) and a VS Code extension over the Kimi CLI agent runtime, with behavioral parity across languages and the CLI as the single execution engine.

## Non-goals

- Reimplementing agent logic (tool execution, approvals, session state, MCP) inside any SDK.
- Lockstep releases across packages — each package versions and ships independently.

## Milestones

- [x] Go, Node, and Python SDKs published (go-v* tags, npm, PyPI).
- [x] VS Code extension with per-platform VSIX bundling a native CLI (v0.5.10).
- [x] Python SDK on kimi-cli 1.45 (v0.0.6).
- [ ] (add upcoming milestones here)

## Decisions

- SDKs stay thin clients over the CLI (see cards/thin-clients-over-reimplementation.md).
- Python wraps the CLI library in-process with pinned versions; Go/Node spawn the binary and negotiate the wire protocol (see cards/python-in-process-choice.md).
- Wire protocol features are version-gated; SDKs degrade gracefully on older CLIs.
- Releases: Go via `go-v*` tags, Python via `py-v*` tags, npm and VS Code via manual workflow_dispatch.

## Current state / handoff

- 2026-07-18: Agentic documentation set up — root + per-package CLAUDE.md, cards/, this plan, and project skills under `.claude/skills/`.
- 2026-07-18: Documented ACP support (kimi CLI 0.27.0 ships `kimi acp`) in cards/acp.md; the SDKs do not wrap ACP.

## Open questions

- (none recorded yet)
