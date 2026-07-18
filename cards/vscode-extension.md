# vscode-extension

The "Kimi Code" VS Code extension: structure, build, platform packaging, release.

`node/vscode_extension/`, package `kimi-code`, publisher `moonshot-ai`. A full chat UI that bundles (or downloads) a native `kimi` CLI per platform and drives it through the agent_sdk protocol.

Structure:

- `src/` — extension host: `extension.ts`, `KimiWebviewProvider.ts`, `bridge-handler.ts`, `handlers/` (auth, chat, cli, config, file, mcp, session, workspace), `managers/` (`cli.manager.ts`, `cli-downloader.ts`, `baseline.manager.ts`, `file.manager.ts`, `mcp.manager.ts`), `config/`, `repositories/`, `utils/`.
- `shared/` — bridge/types between host and webview (`bridge.ts` — this is extension↔webview messaging, not the CLI wire protocol).
- `webview-ui/` — Vite + React + Zustand (`chat.store`, `approval.store`, `settings.store`, `event-handlers`), shadcn UI in `components/ui`.
- `bin/uv-wrapper/` — `kimi` / `kimi.bat` uv shims. `scripts/` — `download-cli.js`, `vsix-package.js`, `vsix-verify.js`, `vsix-publish.js`, `ovsx-publish.js`.

Contributed settings include `kimi.yoloMode`, `kimi.executablePath` (empty = use bundled CLI), `kimi.environmentVariables`, `kimi.showThinkingContent`/`Expanded`.

Build and packaging:

- `pnpm build` = `build:webview` (Vite) + `build:extension` (`tsc --noEmit` + `esbuild.js --production`).
- Packaging: `download:cli` then `package:platform` builds **6 platform-specific VSIX files**, each embedding a native CLI as `bin/kimi/archive.zip`. The release fails if the native CLI asset is missing.

Release (`.github/workflows/vscode.yml`): push builds only; `workflow_dispatch` packages the 6 VSIX, `vsix-verify.js` checks the bundled `kimi info --json` reports the expected `kimi_cli_version` and a `wire_protocol_version` (Windows smoke job), then publishes to VS Code Marketplace (`VSCODE_MARKETPLACE_PAT`) and/or Open VSX (`OPEN_VSX_TOKEN`) under the `release` environment.
