# go-sdk

The Go SDK: public API, key files, tests, and lint.

Module `github.com/MoonshotAI/kimi-agent-sdk/go`, `package kimi`, Go 1.25. Spawns `kimi --wire` (defaults: executable `kimi`, args `["--wire"]`) and speaks JSON-RPC over stdio.

Public API:

- `NewSession(...Option)` → `Session.Prompt()` → `*Turn` → yields `*Step`s. `Turn` methods: `ID`, `Err`, `Result`, `Usage`, `Cancel`. Internals: `turn.go` (`traverse`, `watch`) drains `wire.Message` channels.
- Options (`option.go`): `WithExecutable`, `WithBaseURL`, `WithAPIKey`, `WithConfig`, `WithConfigFile`, `WithModel`, `WithWorkDir`, `WithSession`, `WithMCPConfigFile`, `WithMCPConfig`, `WithAutoApprove`, `WithThinking`, `WithSkillsDir`, `WithArgs`, `WithTools`.
- External tools (`tool.go`): `CreateTool[T, U](func(T) (U, error), ...ToolOption)` with `WithName`/`WithSchema`/`WithDescription`/`WithFieldDescription`; JSON schema is auto-derived from struct tags. Requires wire protocol >= 2 — silently ignored on older CLIs.
- Approvals/tool calls: implement `Responder` (`Event(*wire.EventParams)`, `Request(*wire.RequestParams) wire.RequestResult`) or use `ResponderFunc`/`Respond`.

Key files: `session.go`, `turn.go`, `tool.go`, `option.go`, `config.go`, `prompt.go`, `wire/`.

Tests and tooling:

- Unit: `go test ./...` in `go/` (CI runs with `-race -count=5`).
- Integration: `go test ./test/integration/...` — needs the built mock CLI from `test/integration/testdata/mock_kimi.go`.
- E2E: `go test ./test/e2e/...` — needs a real `kimi` CLI plus `KIMI_API_KEY`/`KIMI_BASE_URL`.
- Lint: `golangci-lint` with `.golangci.yml`. No Makefile.
- CI: `.github/workflows/go.yml` (installs kimi-cli via `uv tool install`, writes `~/.kimi/config.toml`).

Releases: git tags `go-v*` (semver), consumed by pkg.go.dev.
