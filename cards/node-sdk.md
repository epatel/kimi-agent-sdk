# node-sdk

The TypeScript SDK `@moonshot-ai/kimi-agent-sdk`: API surface, files, build, tests.

Lives in `node/agent_sdk/` inside the pnpm workspace `node/` (workspaces: `agent_sdk`, `vscode_extension`, `vscode_extension/shared` — install and build per package). Spawns the `kimi` CLI subprocess and speaks the wire protocol; also powers the VS Code extension.

Public API (`index.ts`):

- Sessions: `createSession(options)`, `prompt(content, options)`; types `Session`, `Turn`, `SessionState`.
- Storage: `listSessions`, `listSessionsForWorkspace`, `getRegisteredWorkDirs`, `deleteSession`, `forkSession`; history: `parseSessionEvents`.
- Config: `parseConfig`, `saveDefaultModel`, `getModelById`, `isModelThinking`, `getModelThinkingMode`, `isLoggedIn`; paths: `KimiPaths`, `createKimiPaths`.
- CLI helpers: `authMCP`, `resetAuthMCP`, `testMCP`, `login`, `logout`.
- Tools: `createExternalTool`.
- Errors: `AgentSdkError`, `TransportError`, `ProtocolError`, `SessionError`, `CliError` plus `*ErrorCodes`.
- Low-level: `ProtocolClient`; logging: `enableLogs`, `disableLogs`, `setLogSink`.

Key files: `session.ts`, `protocol.ts`, `schema.ts` (Zod schemas incl. wire 1.7 hooks, Steer, Plan Mode, QuestionRequest), `external-tool.ts`, `storage.ts`, `config.ts`, `paths.ts`, `errors.ts`, `cli/commands.ts`, `history/context-extract.ts`.

Tooling:

- Build: `tsup` (`tsup.config.ts`); commands `pnpm build`, `pnpm typecheck`, `pnpm test` (vitest, `tests/*.test.ts`).
- Deps: `zod` (peer `^3 || ^4`) + `zod-to-json-schema`. Lint: ESLint 9 flat config (`node/eslint.config.mjs`) + Prettier.
- CI: `.github/workflows/node.yml` (pnpm 9, Node 20). npm publish is a manual `workflow_dispatch` (`NPM_TOKEN`), not tag-driven.
