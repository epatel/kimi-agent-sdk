# releases-and-ci

How each package is versioned, tagged, and released, and how CI is scoped.

Three fully independent release cadences in one monorepo — commits look like `python: bump…`, `chore(vscode): bump…`, `chore: bump agent_sdk…`.

Per-package release mechanics:

- **Go**: git tags `go-v*` (semver); no publish step — pkg.go.dev picks up the tag.
- **Python**: push tag `py-v<version>` → `.github/workflows/python-release.yml` verifies the tag matches `pyproject.toml` via `scripts/check_version_tag.py --expected-version <version>`, then `uv build` + PyPI publish (`PYPI_API_TOKEN`).
- **npm (agent_sdk)**: manual `workflow_dispatch` on `.github/workflows/node.yml` (`NPM_TOKEN`) — not tag-driven.
- **VS Code extension**: manual `workflow_dispatch` on `.github/workflows/vscode.yml` — packages 6 platform VSIX with an embedded native CLI, verifies the bundled CLI version, publishes to VS Code Marketplace and/or Open VSX under the `release` environment.

CI is path-scoped: each workflow triggers only on its subtree (`go/**`, `node/**`, `python/**`), so cross-cutting changes may need attention to which workflows actually ran.

Other workflows: `.github/workflows/kimi-review.yml` dogfoods Kimi itself for automated PR review.

When bumping versions, keep in sync: `python/pyproject.toml` version + `py-v` tag; `node/agent_sdk/package.json` version; `node/vscode_extension/package.json` version; Go module version comes only from the `go-v*` tag.
