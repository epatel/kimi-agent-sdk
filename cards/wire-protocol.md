# wire-protocol

The JSON-RPC 2.0 stdio protocol between SDKs and `kimi --wire`, and its version gating.

The wire protocol is line-based JSON-RPC 2.0 over the CLI subprocess's stdin/stdout, extended with a custom streaming convention (`stream`/`data` frames) so a single request can stream incremental agent output. See `go/wire/jsonrpc2/README.md` for the extension spec.

Go implementation (`go/wire/`):

- `wire/message.go` — message/param/result types: `EventParams`, `RequestParams`, `RequestResult`, `PromptResult`, content/tool-call/status-update types.
- `wire/transport/` — `transport.go` (interface), `transport_impl.go` (real subprocess transport), `transport_mock.go` (generated mock via `mockgen`; client generated via `defc` — see the `tool` block in `go/go.mod`).
- `wire/jsonrpc2/` — codec + errors; method renamers map Go method names to the `Transport.<Title>` RPC namespace.

Node implementation: `node/agent_sdk/protocol.ts` (`ProtocolClient`, `child_process.spawn` + `readline`) and `node/agent_sdk/schema.ts` (Zod schemas). Inbound payloads dispatch by `type` (`ToolCallRequest`, `HookRequest`, …) and emit typed `StreamEvent`s.

Versioning and feature gates — always check before relying on a feature:

- SDKs detect `wireProtocolVersion` from the CLI at startup.
- Go: external tools require wire >= 2 and are **silently ignored** below that (documented in `go/README.md`).
- Node feature history: wire 1.3 added session replay, 1.5 added Plan Mode/Steer, 1.7 added hooks.
- The protocol lets CLI and SDKs evolve independently; new capabilities light up when both sides support the version and degrade gracefully otherwise.

Inbound server→client requests (approvals, external tool calls) must always be answered — an unanswered request stalls the turn.
