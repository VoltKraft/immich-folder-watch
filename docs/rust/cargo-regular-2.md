# The last two regular source decisions

**No open keys remain in the regular source worksheet at
`3d674467c147afcb836a73df5784120272694ee5`. Keep the packages private.**
This decision covers the two modified inputs described below. It leaves
the [historical worksheet](cargo-notice-review-07e3a7ef.md#review-of-the-last-17-keys)
at 261 of 271 original keys and retains all SPDX `NOASSERTION` values.
RI-AC09 remains open. See [remaining local checks](#remaining-local-checks).

## What changed

The [earlier decisions](cargo-regular-8.md) account for eight of the ten
historical exceptions, including two earlier exclusions. For the last two,
retain the following grants for the respective third-party portions.
The [new project code](../../rust/audit/notices/reduced-sources.md)
is AGPL-3.0-only. Preserve the full texts and dated changes.

- **[pxfm 0.1.30](pxfm-review.md)** uses BSD-3-Clause with the additional
  [upstream notices](../../rust/audit/notices/pxfm-credits.txt) for
  MIT, Apache-2.0 WITH LLVM-exception, Zlib, BSD-2-Clause, the Sun
  permissions and BSL-1.0. Replace seven rounding bodies with Rust
  operations and explicit NaN handling. The initial comparison missed
  a quiet-bit difference for signalling NaNs. The final implementation
  matched all output bits on 2,752,527 f32 and 17,432,591 f64 inputs
  on Linux x64. All 233 crate tests passed. This is a sample on one
  toolchain. Other targets need their own evidence.
- **[vello_common 0.2.0](vello-projection.md)** uses MIT and BSD-3-Clause
  for the retained material. Replace the disputed curve mapping and
  subdivision, reword specification passages and preserve [credits](../../rust/audit/notices/vello-credits.txt).
  Both versions passed 156 default tests plus the separately enabled
  exhaustive lookup-table test.
  Fallback, SSE4.2 and AVX2 matched within each backend on 16,640 curves
  and 512 synthetic raster images. No Neon or native Windows run was made.

Each kit carries 461 originals and eleven modified registry archives.
The lockfiles still identify the originals. The [archive map](../../tools/rust-qa/kit-sources.json)
pins both sides and the changed files. Supply the modified archives in
the private directory-source layout only. Windows notices cover eight
changes and Linux notices all eleven. Both platforms include the two new
credit files. The automatic reader already captures the pxfm header.
The [separate credit ranges](../../tools/rust-qa/combined-profile/source-credits.json)
include the Kurbo comment in Vello.

## Reproduce the review

Use Linux x64 with Python 3.13, Git, GNU coreutils, Rust 1.100.0 and
[the prepared inputs](codex-cloud.md#run-checks). Use a clean checkout of
`rewrite/rust` at the package revision. Set `summary` to the [historical
summary.json](cargo-notice-review-07e3a7ef.md#offline-replay) and `inputs`
to the extracted `rust-linux-inputs-x86_64` directory from the
[private run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50529967655).
Save the [archive hashes](license-build-3d674467.sha256) from this
review outside the package checkout and set `list` to that absolute
path. The file postdates the package revision. With all ten original
ZIPs in `archives`, run the following at the repository root before
extraction. No media or external service is required for the replay.

```bash
set -euo pipefail
(cd "$archives" && sha256sum --strict --check "$list")
```

```bash
set -euo pipefail
umask 077
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
qa=tools/rust-qa/prototype/offline
cpdir=tools/rust-qa/combined-profile
mkdir -p artifacts/rust/combined-profile/runs
out=$(mktemp -d artifacts/rust/combined-profile/runs/review.XXXXXXXX)
inv="$inputs/combined-profile/runs/candidate/inventory.json"
tarfile="$inputs/candidate/originals.tar"
python3.13 -B "$cpdir/run.py" --output "$out/baseline"
cmp "$inv" "$out/baseline/inventory.json"
python3.13 -B "$cpdir/ordinary/run.py" --baseline "$out/baseline" --output "$out/ordinary"
python3.13 -IB -m unittest discover -s "$qa" -p test_regular_decisions.py
python3.13 -IB "$qa/regular_decisions.py" "$summary" "$inv" "$tarfile" > "$out/decisions.json"
sha256sum "$inv" "$tarfile" "$out/decisions.json"
```

Expect four reviewed targets, six passing controls, two previous
exclusions, eight reviewed records, `remainingSources: []` and
`distributionApproved: false`. These hashes cover the actual files.

| File | SHA-256 |
| --- | --- |
| inventory.json | `f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2` |
| originals.tar | `c5e800dadb27feb61e48badde65ef1d8441dc6504a060b18b9bcea1324728a8b` |
| decisions.json | `d7981c220285f3570c3511cb63f3b03fb1c037b8cb7ea2aa61a710b8f71b7625` |

Both inventory runs agreed. Only the two new compiler trees changed.
All four target graphs and lock hashes stayed fixed. Two ordinary runs
at the package revision matched on all 20 files and the receipt
(`eda45d08105ae313a33375bdd5531e521416f006c0b992ed7f58878628f0625c`).
The Linux TAR contained 486 files including the 472 registry inputs.
A renamed original pxfm archive failed admission. On Linux, Windows
staging restored 488 files including the Git pack and replay script,
then checked all 472 registry inputs and four locks. A second rehearsal
used synthetic source records for the desktop and launcher with real
vendor TARs and worker source verification. The offline replay checked
382 desktop and 181 worker crates and resolved the frozen Windows x64
graph. This provides no Windows binary or installation evidence.

The [reader](../../tools/rust-qa/prototype/offline/notice-inventory.md)
also reproduced the earlier three-archive x64 report, both nine-archive
Linux notice reports and the older decision file with two open keys.
Do not mix any of the three inventories.

## Linux package checks

The [private Linux build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50529967655)
produced the following SHA-256 values.

| File | Linux x64 | Experimental Linux ARM64 |
| --- | --- | --- |
| Portable tar.gz | `f733c03163306460e4748e6d09228278e8fc85acf6694a09129b5647278979e0` | `456a2af1632e4f415bb79c352bf5f6fe5df6929fb8672950a37096956d964762` |
| third-party-notices.zip | `1ab9725eb70793f48406728e69b48cc40e38b597a7cbb3e3f528b674b25a86d4` | `932b22b080eff45b8369cbff192548dc801af975885b45e27fc327e4a9fe6fae` |
| Flatpak | `a7d5d4d381492d78739372bb7c448e3e21ae9448c5e31810485d4cf0576d3b76` | `3195d1f5224c88cc5e8f3d5838e7b29c27b9ecd9a1838daf08fd42e7c7cda403` |

Both source TARs and inventories matched the local files byte for byte.
Both portable notice ZIPs regenerated exactly. The reader authenticated
each of the eleven projections and 68 distinct supplemental excerpts at
103 ranges in 85 files across 45 owners. Of 264 x64 and 263 ARM64 open
SPDX Cargo entries, 255 and 254 matched historical decisions by original
archive identity. The other nine include libm and the eight records in
the new decision file. These decisions rely on the delivered changes.

For x64, repackaging the binaries with Ubuntu tools reproduced both
artifacts. Three known GLib and OSTree diagnostics about an unset remote
recurred during Ubuntu import on Debian. An independent Debian 13
reimport verified all 16 files at commit
`295abc6d97e3a3b1ccddd4d089b0dfc2cb5d6fb91f3554e854736e48a3bc9e16`.
The [six worker scenarios](license-build-01bab378.md#repeat-the-checks)
passed with worker SHA-256
`278b7dd7881229393d140d1b45f81bc0ff017ff4bb8559f77fec9951c1e38bf6`.
Use the last loop in that procedure with the verified x64 worker.
Use a fresh private home, loopback and a tmpfs with more than 1 GiB
free. Repackaging does not test the independent recipient compile.

All ten hosted ZIPs matched the Actions hashes. The isolated Immich
3.4.2 trial preserved the transferred bytes without a duplicate after
restart. The disconnect test and four Stop cases passed. In the two
hosted GNOME runs, Quit exited normally twice, one asset remained
after restart, and the Flatpak transferred one file and preserved its
profile through uninstall. The four-target source-only notice check
confirmed 34 Windows owners, 72 files, 85 ranges and 57 distinct
excerpts on each architecture. Installed notices remain unverified.

The [Linux x64 Plasma check](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50529967639)
passed. In optional ARM64 runtime observations the Plasma accessibility
proxy timed out in `get_role`. The [Windows ARM64 observer](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50529967607)
reported `Waiting for the source HWND at its field center`. Neither is
a successful desktop observation. The [ordinary Windows ARM64 compile](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50529967647)
passed. No new Windows product package is claimed.

## Remaining local checks

**Not run for this generation.** The Linux build has no matching Windows
candidate. Keep the [earlier 07e3a7ef pair](candidate-07e3a7ef-parity.md)
together. Exclude `56a25007`. Use isolated accounts and synthetic data.

1. On a licensed disposable Windows x64 VM repeat the
   [private SDK commands](wix-sdk-build.md#synthetic-msi-qualification).
   Expect two identical inert builds per architecture. Never install
   those files. Check [Microsoft terms](wix-microsoft.md) for the actual
   edition, build devices, hosted use and any redistribution. Resolve
   [earlier vendor access](wix-license-07e3a7ef.md#resolving-the-operator-question)
   privately. A new approved toolchain would need independent package
   identity, real-payload binding and inspection before a paired build.
2. With a matching x64 pair, perform the [Windows VM procedure](candidate-checks.md#windows-x64),
   [upgrade and refusal cases](candidate-checks.md#repeat-the-private-msi-upgrade),
   [GNOME checks](candidate-checks.md#linux-x64-with-gnome) and
   [two-way profile exchange](candidate-checks.md#both-x64-desktops).
   Expect a running app to prevent the upgrade, a closed app to upgrade
   cleanly and both profiles to survive removal. Verify installed notices
   before removal. On Windows set `$portable` and `$installed` to the
   verified extracted and installed directories containing the programs.

```powershell
$zip = 'third-party-notices.zip'
if ((Get-FileHash (Join-Path $portable $zip)).Hash -ne
    (Get-FileHash (Join-Path $installed $zip)).Hash) { throw 'Installed notices differ' }
python -B C:\ifw-src\replay.py --work C:\ifw-work
```

Use a new work directory and the [complete Windows source kit](../../tools/rust-qa/prototype/offline/windows/README.md).
Expect 461 originals and eleven matching projections. On GNOME use a
fresh Wayland account with the matching Freedesktop runtime. Set
`portable` to the verified extracted program directory. With the user
Flatpak installed, expect an identical ZIP and both new texts.

```bash
set -euo pipefail
app=io.github.voltkraft.immich-folder-watch
installed=$(flatpak info --user --show-location "$app")
zip="$installed/files/share/licenses/$app/third-party-notices.zip"
cmp "$portable/third-party-notices.zip" "$zip"
for name in pxfm vello; do
  file="rust/audit/notices/$name-credits.txt"
  unzip -p "$zip" "repository/$file" | cmp "$file" -
done
```

3. Use a separate x64 recipient machine with [the offline prerequisites](../../tools/rust-qa/prototype/offline/README.md)
   and the complete matching rebuild kit. From its extracted directory run

```bash
set -euo pipefail
out=$(mktemp -d)
python3 -B rebuild.py --output "$out/build" --jobs 2
python3 -B relink.py --build-dir "$out/build" --output "$out/relink" --example
```

Expect identical original package digests and a successful changed
[Wayland relink](wayland-license-07e3a7ef.md#before-distribution).
Check accessible notices, corresponding sources, modification rights
and continued access to all necessary inputs. A private Actions archive
cannot serve as a durable source offer. ARM64 remains experimental.
