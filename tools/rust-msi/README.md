# Windows Installer writer for private Rust builds

Build on Linux x86-64. This is a separate Cargo workspace. The
applications and the installed files do not depend on these crates.
Use the [product driver](../rust-qa/prototype/msi/linux/README.md)
to authenticate the inputs, assemble both versions of each package,
compare their bytes and independently verify the outputs. The writer
alone cannot establish provenance or qualify a package for installation.

## Local checks

With the project's Linux Rust toolchain on PATH and a private Cargo home,
run these commands from the repository root. Fetch once when preparing
the cache. All subsequent commands work offline.

```bash
cd tools/rust-msi
cargo fetch --locked
cargo fmt --check
cargo test --frozen
cargo clippy --all-targets --frozen -- -D warnings
cargo build --release --frozen
cd ../rust-qa/prototype/msi
python3 -IB -m unittest discover -s . -p 'test_rust_readback.py'
python3 -IB -m unittest discover -s . -p 'test_linux.py'
python3 -IB -m unittest discover -s linux -p 'test_rebuild.py'
```

Unit tests use synthetic files. Never install their output.

## Format and review

The driver passes the architecture, private version, product and package
GUIDs, staging directory and new output path to `ifw-msi`. Each line in
`files.tsv` contains the exact long filename, component GUID and four
signed decimal Windows Installer file hash words separated by tabs.
The event resource sits next to that manifest and the eleven portable
files under `files/`. The process guard is a separate Binary stream.

The cabinet uses MSZIP, File keys and fixed timestamps. The database
defines a per-machine installation with an advertised shortcut, a
registered event source and separate architecture families. It checks
for [equal or newer versions](https://learn.microsoft.com/en-us/windows/win32/msi/upgrade-table)
to prevent another product code sharing the same installation. It checks
for active processes before validation and removes the previous version
inside the [installation transaction](https://learn.microsoft.com/en-us/windows/win32/msi/removeexistingproducts-action).

[Readback](../rust-qa/prototype/msi/rust_readback.py) compares independent
7-Zip and libmsi results. The fixed digests cover table definitions,
actions, component identities and all constant fields. Before changing
them, inspect the exported rows for both targets and review each change.
Verify the remaining fields against the exact payload and recipe.
Keep [license evidence](../../docs/rust/windows-tooling-review.md),
native Windows x64 tests and authorization to distribute separate.
