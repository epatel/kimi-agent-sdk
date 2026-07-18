# Go SDK (`package kimi`)

Go client that spawns `kimi --wire` and speaks JSON-RPC over stdio. Module `github.com/MoonshotAI/kimi-agent-sdk/go`, Go 1.25.

Components: `session.go`, `turn.go`, `tool.go`, `option.go`, `config.go`, `prompt.go`, `wire/` (message types, transport, jsonrpc2 codec).

Key constraints:

- External tools (`CreateTool`) need wire protocol >= 2 and are **silently ignored** on older CLIs.
- Turns are sequential: consume or `Cancel()` a `Turn` before the next `Prompt()`.
- Generated code: `wire/transport/transport_mock.go` (mockgen) and the transport client (defc) — regenerate via the `tool` block in `go.mod`, don't hand-edit.
- Tests: `go test ./...` (CI adds `-race -count=5`); integration tests need the mock CLI in `test/integration/testdata/`; e2e needs a real CLI + `KIMI_API_KEY`. Lint: `golangci-lint` (`.golangci.yml`).
- Release: tag `go-v<semver>`.

Details: [../cards/go-sdk.md](../cards/go-sdk.md), [../cards/wire-protocol.md](../cards/wire-protocol.md)
