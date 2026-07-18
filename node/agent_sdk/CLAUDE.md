# Node SDK (`@moonshot-ai/kimi-agent-sdk`)

TypeScript client that spawns the `kimi` CLI and speaks the wire protocol; also powers the VS Code extension.

Components: `session.ts`, `protocol.ts` (ProtocolClient), `schema.ts` (Zod), `external-tool.ts`, `storage.ts`, `config.ts`, `paths.ts`, `errors.ts`, `cli/commands.ts`, `history/`.

Key constraints:

- Part of the pnpm workspace at `node/` — run `pnpm` commands per package, not at repo root.
- Commands: `pnpm build` (tsup), `pnpm typecheck`, `pnpm test` (vitest).
- Wire features are version-gated (replay 1.3, Plan Mode/Steer 1.5, hooks 1.7) — check the CLI's protocol version before assuming a feature.
- `zod` is a peer dependency spanning `^3 || ^4` — keep schema code compatible with both.
- npm publish is manual `workflow_dispatch`, not tag-driven.

Details: [../../cards/node-sdk.md](../../cards/node-sdk.md), [../../cards/wire-protocol.md](../../cards/wire-protocol.md)
