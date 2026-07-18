# Changelog


## Unreleased

- API: Add `kimi_agent_sdk.acp` — an Agent Client Protocol (ACP) client that spawns
  `kimi acp` (kimi CLI >= 0.27.0) as a subprocess and speaks ACP over stdio.
  Public surface: `AcpClient` / `AcpSession`, typed content blocks and session
  updates, permission handling (handler callback or yolo/reject defaults), and
  client-side `fs/read_text_file` / `fs/write_text_file` support.

## 0.0.6 (2026-05-01)

- Dependencies: Update kimi-cli to version 1.45, kosong to version 0.53
- API: Accept both `skills_dir` and `skills_dirs` when creating, resuming, or prompting sessions

## 0.0.5 (2026-02-11)
- Dependencies: Update kimi-cli to version 1.12

## 0.0.4 (2026-02-10)
- Dependencies: Update kimi-cli to version 1.10, kosong to version 0.42
- API: Re-export `TurnEnd`, `ShellDisplayBlock`, `TodoDisplayItem`, and `SystemPromptTemplateError`

## 0.0.3 (2026-01-21)
- Docs: expand Python SDK guides (QuickStart, Prompt/Session, tools)
- Examples: add Python examples to demonstrate SDK features
- Code: add module-level docstrings to public modules; re-export SDK tools
- Dependencies: Update kimi-cli to version 0.83

## 0.0.2 (2025-01-20)
- Align Python SDK path types with Kimi CLI signatures
- Normalize SDK exceptions and propagate exceptions from CLI/Kosong 

## 0.0.1 (2025-01-16)

- Initial release of the Python SDK.
