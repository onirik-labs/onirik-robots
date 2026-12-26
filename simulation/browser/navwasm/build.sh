#!/bin/sh
# Build nav-rs for the browser simulation: simulation/browser/onirik_nav.wasm, which the Simulate page bundles.
#   rustup target add wasm32-unknown-unknown   (once)
#   make sim-nav
# nav-rs comes from crates.io; the built file is in git, so the site builds without Rust.
set -eu
cd "$(dirname "$0")"
# The .wasm keeps the source paths of its panic messages. Without this they name the build
# machine's home folder (~/.cargo/registry/src/...), and the file is public.
cargo_home="${CARGO_HOME:-$HOME/.cargo}"
# The standard library's paths are in the home folder too when the toolchain has the component rust-src.
rust_src="$(rustc --print sysroot)/lib/rustlib/src/rust"
export RUSTFLAGS="${RUSTFLAGS:-} --remap-path-prefix=$cargo_home=/cargo --remap-path-prefix=$rust_src=/rust --remap-path-prefix=$(pwd)=/navwasm"
cargo build --release --target wasm32-unknown-unknown
target="${CARGO_TARGET_DIR:-target}"
built="$target/wasm32-unknown-unknown/release/onirik_navwasm.wasm"
if grep -aqF "$HOME/" "$built"; then
	echo "build.sh: $built names $HOME; the file is public, so it is not copied" >&2
	exit 1
fi
cp "$built" ../onirik_nav.wasm
ls -l ../onirik_nav.wasm
