# thin-clients-over-reimplementation

Decision: SDKs delegate all agent logic to the Kimi CLI runtime instead of reimplementing it per language.

Every SDK is a "thin, language-native client" that reuses the same Kimi CLI configuration, tools, skills, and MCP servers, with the CLI as the execution engine. Tool execution, approvals, session state, and MCP handling exist exactly once — in the CLI — which guarantees behavioral parity across Go, Node, and Python and keeps the SDKs small.

Consequences for contributors:

- New agent capabilities land in the CLI first; SDKs only expose them once the wire protocol carries them (feature-gated by wire version).
- Do not add agent-side logic (tool execution, approval policy, session persistence) to an SDK — surface it from the CLI instead.
- SDK parity matters: a capability added to one language SDK should be tracked for the other two.
