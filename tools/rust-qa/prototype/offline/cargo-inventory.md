# Compare the eight compiled Cargo package sets

Use [cargo_inventory.py](cargo_inventory.py) with the matching checkout,
offline registries and toolchain described in the [offline build guide](README.md).
Start with the same original archives and authenticated receipt as the
[notice comparison](notice-inventory.md). Run both comparisons. This one
checks the worker and editor dependency lists against the compiler units
and the selected top-level license terms in the four portable notices.
The other compares installed files, SPDX records and source attributions.

## Inputs and run

On Linux x64 use Python 3.11+, Git, Bubblewrap and the pinned Rust SDK.
Download [cargo-deny 0.22.3](https://github.com/EmbarkStudios/cargo-deny/releases/tag/0.22.3)
for the QA host only. Check both the release asset digest and the executable
before use. Keep the tool outside the checkout's source directories.
Run from the root with a fresh private output directory.

```bash
set -euo pipefail
umask 077
revision=473eca1e0359b33561aef7531243c9dc78895991
area=artifacts/rust/prototype/$revision/local-1213
qa=tools/rust-qa/prototype/offline
tools=$(mktemp -d)
name=cargo-deny-0.22.3-x86_64-unknown-linux-musl
url=https://github.com/EmbarkStudios/cargo-deny/releases/download/0.22.3
curl -fLsS "$url/$name.tar.gz" -o "$tools/deny.tar.gz"
echo "f035cdae94653ba549241b4ef9e442b35649e9f7f5c1ee462381571763a9ff8c  $tools/deny.tar.gz" | sha256sum -c -
tar -xOzf "$tools/deny.tar.gz" "$name/cargo-deny" > "$tools/cargo-deny"
echo "5e7b8eeebfd444dad8e949ca7ba2148091fd56e5a7e6464dc59c76a2225f81ad  $tools/cargo-deny" | sha256sum -c -
chmod 700 "$tools/cargo-deny"
python3 -B -m unittest discover -s "$qa" -p test_cargo_inventory.py
python3 -IB "$qa/cargo_inventory.py" --revision "$revision" "$area/verified.json" \
  "$tools/cargo-deny" "$area/checks/deny-repeat"
```

The driver reads six original ZIPs, checks both lockfiles and runs frozen
Cargo metadata and cargo-deny in separate network namespaces with read-only
inputs. The worker uses the workspace registry and the editor uses the
reviewed GUI registry. The [check command](https://embarkstudios.github.io/cargo-deny/cli/check.html)
takes the same filtered metadata as the list command. Keeping the namespace
offline also isolates the [fetch step](https://github.com/EmbarkStudios/cargo-deny/blob/0.22.3/src/cargo-deny/check.rs#L287-L303).
Keep the per-role metadata, effective policy, list and JSON diagnostics
beside the summary. Hashes of diagnostics can change with message order.

## Policy and limits

The [policy](cargo-inventory.toml) rejects unknown registries, Git sources
and wildcard versions. The driver confines the [path rule](https://embarkstudios.github.io/cargo-deny/checks/bans/cfg.html#allow-wildcard-paths)
to unpublished project crates and exact project paths. The four local
third-party trees are checked separately from those project paths.
Review [every duplicate warning](duplicate-versions.md) with its declared
parent constraints. No skip list is applied.

Each package must occur at the version and source in the report. The
compiler units must cover the same names and versions, and both programs
together must cover the complete Cargo notice list. Each selected term
must appear in the cargo-deny license list. The comparison uses the
existing reviewed top-level choices. For the Windows editor only, it adds
BSL-1.0 after checking the [original Boost text](https://www.boost.org/LICENSE_1_0.txt)
in the notices for exactly `clipboard-win 5.4.3` and `error-code 3.4.0`.
Both files have SHA-256 `c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566`.

Scope is limited to licenses, sources and duplicate versions. This does
not verify the precise feature set, inspect the directly compiled launcher,
decide open SPDX conclusions or complete [RDS-07](../../../../docs/rust-desktop-standard.md#rds-07-dependencies-and-licensing).
No target binary runs during the comparison.
