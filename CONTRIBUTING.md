# Contributing to `ctxflame`

Contributions are welcome — especially new harness scanners, static security rules (`CF-SEC-*`), MCP schema baselines, and flamegraph UX improvements.

## Design Constraints
1. **Zero third-party runtime dependencies**: Keep `src/ctxflame/` strictly on the Python 3.10+ standard library so installation stays instant and offline-safe.
2. **Read-only by default**: Scanning must never mutate user agent configs or make outbound network calls.
3. **Deterministic tests**: Every new rule, parser, or CLI option must include unit tests in `tests/test_ctxflame.py`.

## Running Tests Locally
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --no-build-isolation -e .
python3 -m unittest discover -s tests -v
```
