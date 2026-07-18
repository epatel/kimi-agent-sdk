# examples-and-guides

Inventory of runnable examples and user-facing guides.

Go examples (`examples/go/`, each with its own `go.mod`, `main.go`, `prompts/`):

- `rumor-buster` — fact-checking agent that verifies claims.
- `contributor-hunter` — analyzes a repo contributor.
- `anime-recognizer` — image/anime recognition agent.
- `ralph-loop` — "Ralph Loop" pattern: fresh-context iterative loop with external verification for unattended runs (test-coverage / lint-fix prompts).

Python examples (`examples/python/`, each with its own `pyproject.toml`):

- `quick-start` — minimal high-level `prompt()` usage.
- `message-logger` — logs streamed messages.
- `customized-tools` — register custom Python tools (`my_tools/ls.py`, `myagent.yaml`).
- `project-tracker` — session resume / persistence demo.
- `kaos/` — run agent tools inside sandbox backends: `sprites`, `e2b`, `boxlite` variants (each has `agent.yaml` + `*_kaos.py`).

Guides:

- `guides/go/`: quickstart, configuration, approval-requests, external-tools, thinking, turn-cancellation, costs-and-usage.
- `guides/python/`: quickstart, session, prompt, customized-tools, examples.

Node has no `guides/` entry — its quickstart lives in `node/agent_sdk/README.md`.

When changing SDK public APIs, update the matching guide and check that the examples still compile/run.
