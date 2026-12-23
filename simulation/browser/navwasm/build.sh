#!/bin/sh
# Build nav-rs for the browser simulation: simulation/browser/onirik_nav.wasm, which the Simulate page bundles.
#   rustup target add wasm32-unknown-unknown   (once)
#   make sim-nav
# nav-rs is public; the built file is in git, so the site builds without Rust.
set -eu
cd "$(dirname "$0")"
# The .wasm keeps the source paths of its panic messages. Without this they name the build
# machine's home folder (~/.cargo/git/checkouts/...), and the file is public.
cargo_home="${CARGO_HOME:-$HOME/.cargo}"
export RUSTFLAGS="${RUSTFLAGS:-} --remap-path-prefix=$cargo_home=/cargo --remap-path-prefix=$(pwd)=/navwasm"
cargo build --release --target wasm32-unknown-unknown
target="${CARGO_TARGET_DIR:-target}"
cp "$target/wasm32-unknown-unknown/release/onirik_navwasm.wasm" ../onirik_nav.wasm
ls -l ../onirik_nav.wasm
