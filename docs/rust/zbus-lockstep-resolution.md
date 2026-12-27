# Removing zbus-lockstep from the desktop build

**The desktop build now uses upstream AT-SPI test gating.**
[AT-SPI change 377](https://github.com/odilia-app/atspi/commit/c1c855f27e52c71b0649b63469c6b4be6b28f804)
moves both lockstep dependencies to development and gates all five
validation attributes on `test`. The [merged manifest](https://github.com/odilia-app/atspi/blob/c1c855f27e52c71b0649b63469c6b4be6b28f804/atspi-common/Cargo.toml)
and the [published 0.13.0 source](https://github.com/odilia-app/atspi/blob/f486755b9bf993613f63a779133aafc54925004a/atspi-common/Cargo.toml)
offer Apache-2.0 or MIT. For this backport select MIT and retain
[Tait Hoyem's original notice](https://github.com/odilia-app/atspi/blob/c1c855f27e52c71b0649b63469c6b4be6b28f804/atspi-common/LICENSE-MIT.txt)
and the existing package notices. The [registry entries](https://index.crates.io/at/sp/atspi-common)
checked for 0.13.0 and 0.14.0 both list normal dependencies. Neither
version alone removes them. The backport entered the four locks in
`70c7c471` on 2026-12-19. The older source kits still require separate review.

## Why the historical grant stays open

The [original macro](https://github.com/TTWNO/zbus-xml-match/blob/a9503a385078a533e74b6940fd8f2825b32b91c3/src/lib.rs)
has no explicit license in its repository at that revision. The
[history and author acknowledgement](cargo-source-history-1782c07f.md#history-of-zbus-lockstep)
and the [later contribution](https://github.com/luukvanderduim/zbus-lockstep/pull/8)
support the provenance. The latter changes argument handling and a macro.
It contains no explicit retroactive grant for the first implementation.
A way to retain the current sources would be to obtain and archive an
explicit permission from the relevant rights holders that identifies
the inherited revision and covers modification and redistribution of
the original and derived code, including source kits, under MIT. No
request was sent. Keep `zbus-lockstep 0.5.2` at `NOASSERTION` for
`07e3a7ef`. The [separate macros crate](cargo-notice-review-982ec3a9.md#source-decisions)
already has a source decision.

The [historical link evidence](cargo-notice-review-07e3a7ef.md#compiler-and-link-observations)
shows a host library, a host procedural macro and a target library
for each Linux editor. LLD did not read the x64 target archive.
The ARM64 observation is a compiler receipt only. Neither Windows
program nor either Linux worker compiled the crates. The
[attribute implementation](https://github.com/luukvanderduim/zbus-lockstep/blob/9bda5264dfe1dc7eaa7738f839ff977315c31b84/zbus-lockstep-macros/src/lib.rs#L100-L276)
reads XML during compilation and emits a test behind `cfg(test)`.
The existing host path therefore still matters.

**The Windows source kit also includes both archives.** The two Linux
`candidate/originals.tar` files and `windows-x64-sources.tar` contained
the following identical bytes. Keep all three source kits private.

| Crate | SHA-256 |
| --- | --- |
| zbus-lockstep 0.5.2 | `6998de05217a084b7578728a9443d04ea4cd80f2a0839b8d78770b76ccd45863` |
| zbus-lockstep-macros 0.5.2 | `10da05367f3a7b7553c8cdf8fa91aee6b64afebe32b51c95177957efc47ca3a0` |

After [authenticating the original archives](candidate-07e3a7ef-parity.md#prepare-the-private-inputs)
run this read-only comparison from the repository root in Bash. Expect
two matching hashes per TAR.

```bash
set -euo pipefail
area=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
for kit in "$area"/rust-linux-inputs-*/candidate/originals.tar "$area/windows-x64-sources/windows-x64-sources.tar"; do
  for crate in zbus-lockstep zbus-lockstep-macros; do
    tar -xOf "$kit" --wildcards "*/$crate-0.5.2.crate" | sha256sum
  done
done
```

## Reviewed compiler inputs

The [backport](../../tools/rust-qa/gui/flatpak-accessibility/atspi_source.py)
reconstructs the normalized Cargo manifest and four Rust files from
`atspi-common 0.13.0`. It moves the two validator crates to
`dev-dependencies` and wraps the five signal validators in
`cfg_attr(test, ...)`. The package's XML, original manifest, licenses
and runtime signal implementations stay intact. The validators remain
available for upstream tests with the original development dependencies.
Desktop tests compile AT-SPI as a regular dependency.

The [review record](../../tools/rust-qa/gui/flatpak-accessibility/atspi-review.json)
pins the original Git revision, notices, file-level changes and both
57-file trees. The archive hash remains the registry package checksum.
Each tree digest covers the canonical JSON map of relative filenames
to file hashes. Cargo checks the reconstructed file contents against
its local checksum manifest. The registry verifier also compares that
manifest and the actual files with the independently pinned receipt.

| Input | SHA-256 |
| --- | --- |
| Published archive | `20c5617155740c98003016429ad13fe43ce7a77b007479350a9f8bf95a29f63d` |
| Original tree | `de4b8b3f2ca1406f1dcdd1400e8a5944bca83b63d09e337d5cb8b6811eddf0d2` |
| Compiler tree | `85f12248805563357ddc009719749a8581cd629e4016ddd2d6fa7241da5df419` |
| 382-crate GUI receipt with the corrected AccessKit adapter | `6180fb196854c578a398941baffb13c57983db14814a7fc34d4a87c7d0fab2ac` |
| 382-crate control with the stock AccessKit adapter | `1c0606bf5dd52fb519a598f8a8d787d3de09cd6ec4bd0d20298cd69828d99ea7` |

The desktop, GUI, desktop-consumer and combined locks drop exactly
`zbus-lockstep 0.5.2`, `zbus-lockstep-macros 0.5.2` and
`zbus_xml 5.2.1`. No versions changed. The isolated desktop trial
found 237 distinct Linux normal/build name-version pairs per target,
down from 240. Both Windows targets retained 142. Linux still uses
`accesskit_unix 0.24.1`, `atspi`, `atspi-proxies` and `zbus`.
The GUI audit has its own wider scope and
[reviewed target reports](../../rust/audit/gui-profile.json).

## Reproduce the comparison

Use Linux x64, Bash, Python 3.11+ and the
[verified Cloud inputs](codex-cloud.md#run-checks), including Rust
1.100.0. Use the repository root and private caches. The setup command
may fetch missing checksum-pinned inputs. Keep the Cargo directory
source selected by the review tools. Resolving the published manifest
directly would reintroduce normal validator dependencies.

```bash
set -euo pipefail
umask 077
python3 tools/codex-cloud/ifw.py setup
python3 tools/codex-cloud/ifw.py check
python3 -IB tools/rust-qa/gui/test_atspi_source.py -v
python3 -IB -m unittest discover -s tools/rust-qa/gui/startup
git diff 867a40bb 70c7c471 -- rust/desktop/Cargo.lock \
  tools/rust-qa/{gui,combined-profile,desktop-consumer}/Cargo.lock
```

Expect all four lock checks and both current AccessKit selections to
pass. An altered archive and a changed compiler file with a rewritten
Cargo checksum manifest must fail verification. The historical control
runs only when the old corrected 385-crate registry and its Git
revision are available. For a private replay with those original
archives in the assessment cache and a full Git checkout, use the
[historical startup command](../../tools/rust-qa/gui/startup/README.md).
The original source tree and both normal validator dependencies must
remain present for historical locks.

The isolated Linux x64 trial built the debug editor offline and passed
133 ordinary desktop tests and one separate private-bus portal test.
The production registry replay verified both current receipts and
both pre-backport 385-crate receipts. The four target GUI reports were
regenerated with the corrected source. Windows checks here covered
staging, Cargo feature selection and source reconstruction on Linux.

## Candidate boundary

The [offline checks](../../tools/rust-qa/prototype/offline/zbus_removal.py)
distinguish the old and new lock pairs. Require absence of all three
retired packages from compiler units and **all** distributed archives,
including Windows source kits. Check the original AT-SPI MIT text and
the transformation record in each new inventory. Prefer a compatible
upstream release incorporating the change at the next dependency review.

This source comparison did not run installed GNOME screen-reader or
Flatpak bus checks, Windows runtime tests, ARM64 execution or recipient
package rebuilds. Use the [candidate checks](candidate-checks.md) for
the exact new package revision. This change leaves the 271-key historical
review intact and grants no release approval.
