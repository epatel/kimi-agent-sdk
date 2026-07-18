# python-sdk

The Python SDK `kimi-agent-sdk`: in-process design, API, pinning, tests.

`python/`, PyPI package `kimi-agent-sdk`, requires Python >= 3.12 (CI matrix 3.12/3.13/3.14). Unlike Go/Node, it runs **in-process**: it imports the `kimi-cli` library directly (`KimiCLI.create`, `CliSession.create`) instead of spawning a subprocess, and re-exports wire types from `kimi_cli.wire.types`.

Because of that, dependencies are hard-pinned to a CLI minor: `kimi-cli>=1.45.0,<1.46.0` and `kosong>=0.53.0,<0.54.0` in `pyproject.toml`. Bumping the CLI means bumping these bounds and releasing.

Public API (`src/kimi_agent_sdk/__init__.py`):

- High level: `prompt(user_input, *, work_dir, config, model, thinking, yolo, approval_handler_fn, agent_file, mcp_configs, skills_dir(s), max_steps_per_turn, max_retries_per_step, max_ralph_iterations, final_message_only) -> AsyncGenerator[Message]`.
- Low level: `Session.create(...)` async context manager; `.prompt()` yields raw wire messages.
- Approvals: `ApprovalRequest` / `ApprovalResponse` (`.resolve("approve")`). Helpers: `MessageAggregator`. Exceptions: `PromptValidationError`, `SessionStateError`. Re-exports from `kimi_cli`/`kosong`: `Config`, `MCPConfig`, `ContentPart`, `Message`, `RunCancelled`, `MaxStepsReached`, etc.

Key files: `_prompt.py`, `_session.py`, `_aggregator.py`, `_approval.py`, `_exception.py`, `py.typed`.

ACP client (`src/kimi_agent_sdk/acp/`): the one deliberate exception to the in-process design — `AcpClient.connect()` spawns `kimi acp` (kimi CLI >= 0.27.0) as a subprocess and speaks the Agent Client Protocol over stdio, because ACP mandates the client-spawns-agent model. It depends only on the stdlib (no kimi-cli imports), so the version pin does not apply to it; it targets whatever `kimi` binary is on PATH (override via `command=`). Key files: `acp/_client.py`, `acp/_connection.py` (newline-delimited JSON-RPC 2.0 peer), `acp/_types.py`, `acp/_exception.py`. Note `kimi acp` requires `clientInfo.version` in `initialize`; the client always sends one. See [acp.md](acp.md).

Tooling (`python/Makefile`):

- `make check` — ruff check + format check + pyright **strict** + `ty` (non-blocking).
- `make test` — `uv run pytest tests -vv`. `make format` — ruff format.
- Ruff: line-length 100, rules E/F/UP/B/SIM/I. Build backend: `uv_build`. CI: `.github/workflows/python.yml` (`uv sync --frozen`).

Releases: push tag `py-v<version>` → `.github/workflows/python-release.yml` runs `scripts/check_version_tag.py --expected-version <version>`, then `uv build` and PyPI publish (`PYPI_API_TOKEN`).
