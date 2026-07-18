# Python SDK (`kimi-agent-sdk`)

Async Python SDK that wraps the `kimi-cli` **library in-process** (no subprocess). Python >= 3.12.

Components: `src/kimi_agent_sdk/` — `_prompt.py`, `_session.py`, `_aggregator.py`, `_approval.py`, `_exception.py`; public surface in `__init__.py`.

Key constraints:

- `kimi-cli` and `kosong` are hard-pinned to a minor (`>=1.45.0,<1.46.0` style); a CLI upgrade means bumping bounds in `pyproject.toml` and releasing.
- Commands (`Makefile`): `make check` (ruff + pyright strict + `ty` non-blocking), `make test` (pytest via uv), `make format`. Use `uv`, not pip.
- Pyright runs **strict** — keep the package fully typed (`py.typed`).
- Release: tag `py-v<version>`; the tag must match `pyproject.toml` (`scripts/check_version_tag.py` enforces this in CI).

Details: [../cards/python-sdk.md](../cards/python-sdk.md), [../cards/python-in-process-choice.md](../cards/python-in-process-choice.md)
