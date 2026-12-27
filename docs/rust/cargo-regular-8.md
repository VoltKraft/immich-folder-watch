# Eight remaining source decisions for the regular kits

**Two remained open at 1ec515d9.** See the [subsequent decisions](cargo-regular-2.md)
for the current kits. Keep the packages private. This review covers the
sources delivered to a recipient. It does not change the
[historical worksheet](cargo-notice-review-07e3a7ef.md#review-of-the-last-17-keys)
or any SPDX conclusion. That worksheet still covers 261 of 271 original
keys. Of its ten open keys, the earlier [AT-SPI change](zbus-lockstep-resolution.md)
removed zbus-lockstep and the [first three reductions](source-kit-trial.md)
removed the Intel quotation in libm. The following six decisions apply
only to the modified sources introduced in `16859c15`.

## Retained grants and changes

Select MIT for each of the six upstream crates. Apply the additional
terms below to retained third-party material. The [change record](../../rust/audit/notices/reduced-sources.md)
identifies the project additions under AGPL-3.0-only. Preserve the
notices, including copyright, permission and disclaimer texts, with
source and binary packages. Keep advertising and endorsement restrictions.

| Modified source | Review and checks |
| --- | --- |
| memchr 2.8.3 | Omit the adapted AI policy. [Library and documentation comparison](cargo-ports-17.md#isolated-removal-experiment) retained identical library bytes. |
| zerocopy 0.8.63 | Replace 35 lines of quoted discussion in a negative test with comment padding. The [nine E0277 diagnostics](cargo-ports-17.md#isolated-removal-experiment) and library bytes matched. |
| x11rb 0.13.2 | Remove the [tutorial and record examples](cargo-data-17.md#isolated-linux-source-experiment), their manifest entries and the tutorial notice excerpt. Ten examples and the record extension remain. Keep the [xcb-demo, xcb-util-cursor and xcb-util-xrm grants](../../rust/audit/notices/x11rb-credits.txt). |
| xkeysym 0.2.1 | Replace the [reverse mapping](cargo-keysym-8.md). Keep the public domain mapping, test grant and [X11 header terms](../../rust/audit/notices/xkeysym-credits.txt), including XFree86 1.0. All 1,112,064 Unicode scalars matched. |
| egui-wgpu 0.37.0 | Replace the Shadertoy adaptation with a WGSL port of the MIT-licensed IGNLDS function. [Optimized SPIR-V matched](cargo-samples-8.md). The source and unoptimized modules differ. |
| read-fonts 0.41.0 | Modify 12 files. Use synthetic cases, external fixtures and fingerprints for the disputed samples. Keep [MIT, BSD-3-Clause, FTL and W3C terms](../../rust/audit/notices/samples-8.md). All [60 tests and 16 optimized objects](cargo-samples-8.md) matched. Rust metadata differed. A fingerprint can miss a collision. |

The combined dependency trees include x11rb and xkeysym only on Linux.
The other six keys in this review occur on all four targets. Both source
kits carry all nine modified archives, including the first three. Package
notices follow actual target ownership. Verify installed copies separately.

## Open decisions

- **pxfm 0.1.30.** The [comparison with LLVM libc and CORE-MATH](cargo-math-8.md)
  found substantial matches. Complete attribution for the LLVM exception
  and MIT inputs before relying on the crate's BSD grant. Replacing the
  moxcms calls preserved sampled RGB conversions but changed 6,336 of
  2,097,152 finite transfer results. Keep the original pending review.
- **vello_common 0.2.0.** The [Neon sketch](cargo-math-8.md#replacing-the-vello-cubic-path)
  lacks a confirmed grant. Obtain permission or qualify an independent
  replacement. Both Kurbo trials changed all 256 coordinate sequences.
  The tighter tolerance generated about 40% more segments.

Neither experiment changed the production math or rendering path. Other
obligations, including ShareAlike scope, executable and runtime terms,
[Linux relinking](wayland-license-07e3a7ef.md), installed credits and
[WiX operator coverage](wix-license-07e3a7ef.md#resolving-the-operator-question),
remain separate. RI-AC09 stays open.

## Reproduce the review

Use a private Linux x64 profile on Debian 13 with Python 3.13, Bash,
GNU coreutils, Rust 1.100.0 and the [verified Cloud inputs](codex-cloud.md#run-checks).
For this historical reproduction use the `3c19b21c` checkout of `rewrite/rust`. Set `summary` to the
unchanged [historical summary.json](cargo-notice-review-07e3a7ef.md#offline-replay)
and `inputs` to the extracted `rust-linux-inputs-x86_64` directory from
[the Linux build at 1ec515d9](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50526151046).
Check the ZIP before extraction. Run at the repository root with a fresh
output directory. No media or external service is needed.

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

Expect four reviewed target trees, five passing controls and the following
SHA-256 values. The [checker](../../tools/rust-qa/prototype/offline/regular_decisions.py)
binds the older worksheet, normalized inventory, exact TAR, transformation
list and overlaid notice texts. It rejects retired inputs, including
renamed copies. Never populate a public registry cache with these archives.

| File | SHA-256 |
| --- | --- |
| inventory.json | `ee1a490c67c99f6a9e40f4b691eba86ccdd06b5eab14f0df4a9237cf9ab08516` |
| originals.tar | `63aa2e70fdbfb20ca9708b6a375f5805b6bb595a6db900b7bccf0e9b4c391a88` |
| decisions.json | `036678713a864e55f760905d59c73b04726805432c7e3bbaa413920d1057bb8e` |

Two local runs at `16859c15` agreed on all 20 ordinary outputs and the
receipt. The receipt includes the checkout revision. At `1ec515d9`
the Linux TAR contained 486 files including 463 originals and nine
[modified registry archives](../../tools/rust-qa/kit-sources.json).
The Windows staging and restore on Linux checked 488 files including
the Git pack and replay script, all 472 registry inputs and four locks.
An extra copy of the original xkeysym under a different name failed.
The earlier Linux x64 notice review at `01bab378` also reproduced its
previous report exactly.

## Linux package verification at 1ec515d9

The [private Linux build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50526151046)
used `1ec515d9c34cad30237b7fa9692b9949e8887ace`. Both release package jobs
passed. Check the [ZIP digests](license-build-1ec515d9.sha256) before
extracting with the [private package procedure](../../tools/rust-qa/prototype/flatpak/README.md).
In the download directory with the original archive names, set `repo`
to this review checkout and run
`sha256sum --strict --check "$repo/docs/rust/license-build-1ec515d9.sha256"`.

| Verified file | Linux x64 SHA-256 | Experimental Linux ARM64 SHA-256 |
| --- | --- | --- |
| Portable tar.gz | `51f0299ed38859b7dfe75aa9a915cd8cba98325c9afd5852eba609e965ff9b2e` | `4ecd31821ee097e21595950262fffcf53acc921b863999d208a5f983f8dd747c` |
| third-party-notices.zip | `cdf75e36428815d146f29872b1b6d1ed454097ddf8ea82b8d9661db6e46a74f1` | `88760b96a170f011ae1fc77d13e712fedeb12ad9b51e6f3bdc2beda7e2be36ab` |
| Flatpak | `d5e81f2336a8efc272220b58bfd0fc95bb2051cf2524017a6bf58e017303de0c` | `24f1e82bfbe4910cf7f7e28b2b9d30f4f5d4c2b4aac52c85f361ebc3aaa97bc5` |

Both source TARs matched the local one. The portable package checks
regenerated both notice archives exactly. Each covered 102 ranges in
84 files across 44 owners. The [four-target inventory reader](../../tools/rust-qa/prototype/offline/notice-inventory.md)
initially rejected the new shader because it expected the removed
attribution excerpt. The regression test reproduced the error. The
reader now checks the exact two shader hashes, modified compiler tree,
reconstruction receipt, MIT and sample credits. The package bytes are
unchanged. All nine projections passed. Of 264 x64 and 263 ARM64 open
Cargo rows, 255 and 254 matched historical decisions by key and upstream
hash. Both had the same nine remaining upstream keys, including libm.

Repackaging the x64 binaries with the [Ubuntu tools](license-build-01bab378.md#hosted-linux-results)
reproduced the portable and Flatpak bytes in a networkless namespace.
Three GLib and OSTree diagnostics about a missing remote recurred during
Ubuntu import on Debian. A separate Debian 13 import verified all 16
files and commit `e9be1fde702c459009a6adb50743b5bdf8244b6e123b6ad8bfda6fdb9b4dab4d`.
This checks repackaging. An independent recipient compile and Wayland
relink of this revision are **not run**.

The six [synthetic worker tests](license-build-01bab378.md#repeat-the-checks)
passed on the extracted and verified x64 worker. For a repeat use the
final shell loop in that section with `binary` pointing to the extracted
worker and a new private results directory. Expect SHA-256
`e7796cf6a4a7f59cd98195b6b4e4748c3f19204c645cd89778360f788b4eb787`.
The isolated hosted Immich 3.4.2 trial preserved uploaded bytes without
a duplicate after restart. All four Stop cases recovered and the
disconnect trial passed. Both hosted GNOME jobs passed. The portable
app exited normally twice and retained one asset. The Flatpak trial
reported one successful upload, the same imported commit and retained
profile data after uninstall. All ten ZIPs matched their Actions records.

## Remaining local checks

**Not run for this revision.** No new paired Windows MSI exists. Keep
the [07e3a7ef pair](candidate-checks.md) together for the earlier
acceptance tasks. Do not mix builds. After toolchain qualification and
a fresh matched build, use disposable VMs, fresh profiles and synthetic
inputs only. Record the revision and hashes before each operation.

1. Repeat the [Windows SDK checks](wix-sdk-build.md#repeat-the-compilation)
   and complete [MSI qualification](wix-license-07e3a7ef.md#independent-compilation-for-future-builds).
   Compare the [Windows offline reconstruction](../../tools/rust-qa/prototype/offline/windows/README.md)
   and [Linux offline reconstruction](../../tools/rust-qa/prototype/offline/README.md)
   against the actual candidate. Require matching receipts and notices.
2. Follow the [Windows x64 procedure](candidate-checks.md#current-windows-procedure)
   and [GNOME checks](candidate-checks.md#linux-x64-with-gnome), including
   graphics recovery, keyboard input, fonts, tray, upgrade and removal.
   Verify the installed target notices and [profile exchange](candidate-checks.md#both-x64-desktops).
   Require normal shutdown, no duplicate upload after restart and no
   loss of profile or media state. Both ARM64 targets stay experimental.
