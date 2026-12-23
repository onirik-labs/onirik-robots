# Contributing
1. Open an issue first for anything larger than a small fix. The issue forms ask what we need: a build report, a guide that stopped you, or a change to the design.
2. Run `cargo fmt`, `cargo clippy` and `cargo test` before opening a PR.
3. Hardware changes: update `hardware/bom.csv` and the CAD source together.
4. Run `make check && make test` before opening a PR. Docs changes also need `make docs docs-test`.
