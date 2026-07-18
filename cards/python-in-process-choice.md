# python-in-process-choice

Decision: Python imports the kimi-cli library in-process; Go and Node spawn the CLI binary over stdio.

The CLI itself is written in Python, so the Python SDK co-locates with it: it imports `kimi_cli` directly and drives its runtime in-process, re-exporting wire types from `kimi_cli.wire.types`. Go and Node cross a language boundary, so they spawn the `kimi` executable and negotiate the versioned wire protocol over stdio.

Consequences:

- Only Python hard-pins the CLI (`kimi-cli>=1.45.0,<1.46.0` style bounds); a CLI upgrade is a dependency bump plus a `py-v*` release.
- Go/Node auto-detect the wire protocol version at runtime and degrade gracefully; they never need a lockstep release with the CLI.
- Python API changes can surface CLI-internal types directly; Go/Node can only see what the wire protocol serializes.
