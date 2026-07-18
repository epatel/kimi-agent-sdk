# acp

Kimi Code as an Agent Client Protocol (ACP) server — editor/client integration surface alongside the wire protocol.

As of kimi CLI 0.27.0, `kimi acp` runs Kimi Code as an **Agent Client Protocol** server over stdio. ACP (agentclientprotocol.com, originated by Zed) is an open JSON-RPC protocol that lets editors and other ACP clients (Zed, Neovim plugins, JetBrains, etc.) drive any conforming coding agent — the client spawns the agent process and speaks ACP over its stdin/stdout.

Usage:

- `kimi acp` — start the ACP server on stdio (an ACP client spawns this; not meant for interactive use).
- `kimi acp --login` — run the device-code login flow then exit; this is the entry point for ACP terminal-auth.

How it relates to this repo:

- ACP is a **third integration surface** of the CLI, next to the SDK wire protocol (`kimi --wire`, used by the Go/Node SDKs) and the local REST/WebSocket server (`kimi server` / `kimi web`). All three expose the same single agent runtime.
- ACP and the wire protocol are different protocols with similar transports (JSON-RPC over stdio): ACP is the standardized cross-agent protocol for editor clients; the wire protocol is Kimi-specific and richer for programmatic SDK use (external tools, hooks, plan mode, steer).
- The SDKs in this repo do not implement or wrap ACP — an editor wanting Kimi support integrates via ACP directly against the CLI, with no SDK involved.

When documenting or building integrations, pick the surface: SDK/wire for applications and automation, ACP for editor clients, REST/WebSocket server for web UIs.
