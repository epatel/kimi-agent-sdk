# Kimi Code VS Code extension (`kimi-code`)

Chat UI extension that bundles a native `kimi` CLI per platform and drives it via the agent_sdk.

Components: `src/` (extension host: handlers/, managers/, bridge), `shared/` (host↔webview bridge types), `webview-ui/` (Vite + React + Zustand), `bin/uv-wrapper/`, `scripts/` (download/package/verify/publish).

Key constraints:

- `shared/bridge.ts` is extension↔webview messaging — unrelated to the CLI wire protocol.
- `pnpm build` = webview (Vite) + extension (`tsc --noEmit` + esbuild). Part of the `node/` pnpm workspace.
- Packaging builds 6 platform-specific VSIX, each embedding a native CLI (`bin/kimi/archive.zip`); release fails if the CLI asset is missing, and `vsix-verify.js` checks the bundled CLI's reported version.
- Publishing is manual `workflow_dispatch` (`.github/workflows/vscode.yml`) to VS Code Marketplace and/or Open VSX.
- `kimi.executablePath` setting empty = use bundled CLI.

Details: [../../cards/vscode-extension.md](../../cards/vscode-extension.md)
