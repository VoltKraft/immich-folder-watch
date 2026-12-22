# Regular sources without the DLL and Wasm fixtures

Use one verified product revision throughout. The Cloud control on
December 22, 2026 used `3fd136ff17a138f7cd9032fb1bda11b15b9b3154`
(tree `dd285cd8714bfc63fce1c6a6a480a59eaf0910c0`). For the new
`--import-sources` option use a separate observer checkout containing
this document. Record its full commit as well. Keep all results private.
No Windows installer, native acceptance or third-party access is established.

## Changes to the supplied sources

From `8a82ffcb` both Linux inputs and the mixed Windows x64 kit carry
458 original registry archives and 14 modified ones. The four locks
still identify upstream. Keep the [first eleven modifications](cargo-regular-2.md)
and [base64 changes](regular-base64.md#what-to-preserve). The
[additional filter](../../tools/rust-qa/prototype/offline/kit_fixtures.py)
uses the [six path and digest checks](../../tools/rust-qa/prototype/offline/windows/fixture_archives.py)
from the earlier private reconstruction. Retain the source files and
license texts. Record both changes dated December 22, 2026.

| Archive | Removed | Remaining compiler files | Supplied archive SHA-256 |
| --- | --- | ---: | --- |
| libloading 0.8.9 | `tests/nagisa32.dll` and `tests/nagisa64.dll` | 23 | `4f06b19588878c9163d2d59674bedcb14b5f82728c4999f364032849ae425661` |
| wit-bindgen 0.57.1 | `src/rt/libwit_bindgen_cabi.a`, `src/rt/wit_bindgen_cabi_realloc.o`, `src/rt/wit_bindgen_cabi_wasip3.o` and `wasi-cli@0.2.0.wasm` | 38 | `a5cb12cb6f294bab7deb574cc2a0e2b3ed2f7818b29adedc0134e27407cd0ad0` |

Reject renamed copies of the original archives. The affected DLLs also
disappear from the four GUI target graphs. Use the corrected notice
readers from `3fd136ff`. Require the libloading ISC text, upstream
identity, reduced archive digest and both removals. Check for a modified
source in SPDX and no retained native input for that crate. No program
record for wit-bindgen was needed in these graphs. Review [other prebuilt
files](source-duties-e2845a6c.md#prebuilt-files-in-the-source-archives),
including [ring](ring-recipient-e2845a6c.md), separately. Earlier copies
keep their original review requirements.

## Standalone Linux source download

For a single portable or Flatpak download, authenticate its ZIP and the
matching `rust-linux-inputs-<label>-<revision>.zip` against the original
Actions listing. Check the source ID, run, full revision and SHA-256 in
`SOURCE.txt`. Extract the source ZIP into a fresh private directory.
Use the Bash block in the new `SOURCE.txt` from that directory with Git,
GNU coreutils, `grep` and `cmp`. It checks all three source files and restores
`candidate/project` without executing downloaded scripts. For the original
`4e5c443e` directions, verify the files before running the older block
from `candidate/` and then set `export REVISION="$revision"`.

For x64, continue from `candidate/`. Take the expected inventory hash
from the same authenticated source ZIP. Compare the build tools and
libraries in the guest with `native-packages.txt` before compiling.

```bash
set -euo pipefail
test "$(git -C project rev-parse HEAD)" = "$REVISION"
test "$(git -C project rev-list --count HEAD)" = 1
echo 'bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a  originals.tar' |
    sha256sum --strict -c -
read -r INVENTORY_SHA256 _ < <(sha256sum ../combined-profile/runs/candidate/inventory.json)
export INVENTORY_SHA256
```

In the disconnected build guest mount a disposable writable copy of
`project` at `/work` and
`originals.tar` read-only at `/originals.tar`. Pass `REVISION` and `INVENTORY_SHA256` through to
that shell and continue at [Linux x64 build and relinking](#linux-x64-build-and-relinking).
Skip acquisition below. This standalone route needs neither a Windows
project download nor the other Linux programs. The [complete candidate
review](candidate-project-receipts.md#verify-a-new-private-candidate)
still requires the full set and separate evidence of recipient access.

## Reconstruct the dependencies

Use a fresh private Debian 13 x64 guest with Git, Bash, Python 3.13,
curl, coreutils, tar, xz, Bubblewrap, a C compiler and binutils.
Allow 16 GiB RAM, an executable temporary filesystem and separate
workspaces. Run the builds sequentially. For a real private pair start
with the [23 authenticated downloads](candidate-project-receipts.md#verify-a-new-private-candidate).
For a public control set `REVISION` to the full commit above and
[fetch one project anonymously](../../tools/rust-qa/prototype/offline/candidate-project.md#separate-public-availability-test).
[Restore it](../../tools/rust-qa/prototype/offline/candidate-project.md#restore-one-project-tree)
through `fetch`, disconnect external networking and continue in the same shell.

```bash
set -euo pipefail
qa=tools/rust-qa/prototype/offline
python3.13 -IB "$qa/candidate_project.py" verify "$PROJECT" "$work/downloads"
python3.13 -IB "$qa/candidate_linux.py" "$REVISION" "$PROJECT" \
    "$work/downloads" "$work/originals.tar"
echo "bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a  $work/originals.tar" |
    sha256sum --strict -c -
```

The anonymous trial fetched 485 upstream inputs and one tracked patch.
Both routes produced the same digest for 111,902,720 bytes. Compare
the 472 registry, 13 GUI and one realtime input against each delivery.
The SHA-256 of the path map is
`7b153f38ccb52e60985b516ee18c57e8cd79432a35354d7d9fe0f461163689a6`
on Linux and `d701130485bfe8d23bb12793ead4a5e49a84a66b479340e7927455e432e552c7`
on Windows. Keep the acquisition cache out of the delivery.

## Windows x64 checks in Linux guests

Run the [Windows guest command](regular-base64.md#windows-x64)
with these inputs and the pinned Rust and LLVM-MinGW hosts. Use only
the `--regular-tar` command block. This product requires no fixture
patch. Check the original workflow pin before unpacking. The guest
obtained zero missing registry inputs. Compare program and receipt
hashes separately.

| Output | SHA-256 |
| --- | --- |
| Editor | `29f20a01ca64ea18991eb89c730b50ef4fcf13d0614796048bc8752e1224f068` |
| Editor compiler receipt | `dd9d113bbe8ff38393bb0019affb8a4e9d16e3907c07a4c64e68283371d0a1b0` |
| Worker | `79bdc81e9d41b4168c0107bf546afa2e867acf32ce71064b2e96bde4a7b1bcf5` |
| Worker build receipt | `5a0fe008978b6620403b07fb599b0443367f289ec2111e40462ce76ea3bad963` |

The [mixed kit](../../tools/rust-qa/prototype/offline/windows/README.md)
check matched both vendor TARs and receipts. Its source replay
verified 382 desktop crates with 20,456 files and 181 worker crates.
The check used a synthetic starter record and did not compile a starter.
Verify all three binaries against actual private downloads.

For each [standalone program](notebook-downloads.md#restore-both-standalone-msvc-notice-archives)
start with another clean tree, the same verified inputs and the pinned
Linux Rust tools on PATH. Leave `tools/rust-qa/gui/artifacts` absent.
Run the first command for Notebook and the second in the desktop tree.

```bash
python3.13 -IB "$qa/notebook_windows.py" --project "$PROJECT" \
    "$work/downloads" "$work/notebook.zip"
python3.13 -IB "$qa/notebook_windows.py" --desktop --project "$PROJECT" \
    "$work/downloads" "$work/desktop.zip"
```

A second anonymous acquisition reproduced both offline ZIPs. Compare
the results with the installed notices and each authenticated download.
The MSVC programs themselves remain untested here.

| Notice archive | Packages | Entries | SHA-256 |
| --- | ---: | ---: | --- |
| Notebook | 138 | 898 | `31de0a258d7fe6d8628e0206ddfb6759aadb38791bd7523aaa0a39b070de0fb9` |
| Desktop including five fonts | 142 | 932 | `fee1f9e0357b362a0dbe67dd8245eb0f000352f162b9216d2a32edfb69c7f68a` |

## Linux x64 build and relinking

For a byte comparison reproduce the [Linux job](../../.github/workflows/rust-candidate-linux.yaml)
on Ubuntu 24.04 x64 with its system Python 3.12 and the candidate's
native package versions. Use Git, Bash, GNU coreutils, tar and the
packages in the job's **Install native build tools** step, including
binutils, Flatpak, OSTree and Python GI. In a separate preparation tree
of the same revision run `bash tools/rust-qa/install-toolchain.sh x86_64-unknown-linux-gnu`.
Mount its authenticated Rust 1.100.0 `artifacts/rust/toolchain` directory
read-only at `/host`. Use a disposable writable one-commit checkout at
`/work`, the verified regular TAR at `/originals.tar` and an empty
`/results`. Use a private home without Cargo overrides, an executable
temporary filesystem and an offline network namespace with only loopback.

Use the full product commit as `REVISION` and the inventory hash from
[the candidate source ZIP](#standalone-linux-source-download). For the
separate Debian 13 and Python 3.13 control at `3fd136ff`, set
`INVENTORY_SHA256=ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9`.
Keep that control separate from a comparison with hosted builds.

```bash
set -euo pipefail
cd /work
[[ $REVISION =~ ^[a-f0-9]{40}$ && $INVENTORY_SHA256 =~ ^[a-f0-9]{64}$ ]]
test "$(git rev-parse HEAD)" = "$REVISION"
test "$(git rev-list --count HEAD)" = 1
echo 'bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a  /originals.tar' |
    sha256sum --strict -c -
tar -xf /originals.tar
ln -s /host artifacts/rust/toolchain
mkdir -p tools/rust-qa/gui/artifacts
export PATH="$PWD/artifacts/rust/toolchain/bin:/usr/bin:/bin"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home" CARGO_NET_OFFLINE=true LC_ALL=C.UTF-8
q=tools/rust-qa
review=artifacts/rust/combined-profile/runs/candidate
/usr/bin/python3 -B "$q/workspace_sources.py" x86_64-unknown-linux-gnu > /results/worker-inputs.json
/usr/bin/python3 -B -c 'import runpy; runpy.run_path("tools/codeql-rust/stage.py")["prepare_gui"](False)'
/usr/bin/python3 -B "$q/native-notice-input.py" cache
/usr/bin/python3 -B "$q/combined-profile/run.py" --output "$review"
echo "$INVENTORY_SHA256  $review/inventory.json" | sha256sum --strict -c -
/usr/bin/python3 -B "$q/prototype/build_linux.py" "$REVISION" --arch x86_64 --jobs 2 \
    --consumer --replay-stage "ifw-prototype-build-${REVISION:0:8}" \
    --notices "$review/inventory.json" --output /results/portable
archive=/results/portable/immich-folder-watch-linux-x64.tar.gz
read -r digest _ < <(sha256sum "$archive")
/usr/bin/python3 -B "$q/prototype/flatpak/build.py" --revision "$REVISION" --arch x86_64 \
    --archive "$archive" --sha256 "$digest" --notices "$review/inventory.json" \
    --output /results/flatpak
mkdir /results/unpacked
tar -xzf "$archive" -C /results/unpacked
(cd /results/unpacked/immich-folder-watch-linux-x64 && sha256sum --strict -c SHA256SUMS)
```

Preserve the original outputs and receipts under `/results` for the
[byte comparison](recipient-outputs.md#compare-the-rebuilt-files).
Continue in the same shell and checkout. Keep the generated GUI registry
and Cargo target cache. The relink test changes the build cache. Start
later clean builds in another tree.

```bash
/usr/bin/python3 -IB "$q/prototype/offline/candidate_relink.py" "$REVISION" /results/portable \
    --jobs 2 > /results/relink.json
```

Expect the marker `ifw_local_relink` in the modified editor and Notebook
and unchanged hashes for all six original files in `/results/portable`.
Keep the report and [relinking materials](linux-recipient-e2845a6c.md).
An independent build and installation remain **unperformed**.

On December 22, 2026 the Debian control at `4dfaed02` used the same
inventory digest as `3fd136ff`. It restored one commit and staged
the regular TAR locally. A separate offline Flatpak guest reimported
the bundle. All 16 files matched, including the inventory with 343
Cargo packages, five fonts and 1,937 notices. Both GUIs contained
the marker after modifying `wayland-protocols-plasma` 0.3.12. The
editor and Notebook matched 290 and 286 compiler units respectively.
All six originals retained their hashes. The egui and hyper-util
warnings remain. See the [private report reference](../status.md#later-assessment-copies-and-notebook-runtime).

| Local result at `4dfaed02` | SHA-256 |
| --- | --- |
| Portable TAR | `06eb8e6e1b38feca426a667944ccc960b3640b7b5a51c1b14501024eaa40f523` |
| Flatpak | `aa339a9d917320faa17c910ab5634f06590e675be08d241e0286965ac913942e` |
| Relinked editor | `8b81ce664b6ffe6d8ee612e10dca2f4f06dbbd2341e91ead0f7b9cb53f7aba49` |
| Relinked Notebook | `baf9ad1b4738ae9fa4b57d2fe9176da26b6bd7e75b4e5c6552d828e8af5c7a41` |

The four offline graphs match the earlier reports after accounting for
the two DLLs. The combined profile counts 507 native entries. The
[regular worksheet](../../tools/rust-qa/prototype/offline/regular_decisions.py)
still accounts for eight reviewed sources and two prior exclusions.
This covers the ten historical decisions only.

The offline build at `3fd136ff` used a locally staged TAR with the same
digest as the anonymous reconstruction. All packaged checksums and the
base64 and libloading notice checks passed. The Flatpak import matched
the export. Both modified programs contained `ifw_local_relink`.
The check matched 290 editor and 286 Notebook compiler units. Existing
egui and hyper-util warnings remain. Compare these local controls only
with the same inputs and tool versions. Archive metadata may vary.

| Local result | SHA-256 |
| --- | --- |
| Portable TAR | `069828fd76d2327b652cd7907a15201a35aa1a01a2f71bcd973a960f5366f203` |
| Portable notices | `9cb8f0432a9d3128d552adc7a319959a56d8cf93154ef87271d5112951973900` |
| Flatpak | `dc45c1b173f0c880c4d5fe9e68888772efbbd74385d0bd75a62e84a0d68747cb` |
| Relinked editor | `af99d26c128227b8cc161955ffb7960ae8fe3d29e7548dfdf465712f40f6a30c` |
| Relinked Notebook | `a461533297e2362afecc104f216bb1d8afdce203d2cf5f400a57d0f863707b30` |

## Microsoft import sources and permissions

For a recipient without either full upstream TAR [acquire just the
reviewed Microsoft sources](recipient-inputs.md#microsoft-sources-from-git).
The following comparison is for the authorized operator.

Use observer `d4606e35e327e42ffd698d669d6ca240542808eb` or a reviewed
successor with the product commit available locally. [Acquire the two
upstream TARs](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
privately. Use absolute paths for `PROJECT` (the six restored files),
`downloads` (original registry inputs), `area` (private working directory)
and `wix` (original WiX 6.0.2 TAR). Disconnect the guest. From the
observer root run the following command using fresh output paths.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
python3.13 -IB "$qa/windows/candidate_terms.py" "$REVISION" "$PROJECT" \
    "$downloads" "$area/windows-rs.tar.gz" "$wix" \
    --import-sources "$area/sources.tar" > "$area/selected-terms.json"
echo "eb6b8f174f2ae0c49b54e54bd991c6a6997f7dbc9d94b3de0a956b354026fbda  $area/sources.tar" |
    sha256sum --strict -c -
sha256sum "$area/selected-terms.json"
```

The local Git pack matched the anonymous one byte for byte. All eight
windows-rs 0.52.6 import libraries, target paths and both Microsoft
license texts matched the retained upstream inputs. Python 3.12 and 3.13 produced identical source TARs and reports.
Report SHA-256 was
`bc5a1367f42e5df8ed3a2ddc1f411e62d40b75de4365d0bd8b34dc89338d00e8`.
Omitting the optional export gives the previous report without its
source digest, `daa045555a4877c98de73efd8b5db820f37fbdc2c9d89902cf0f0c67a363caaa`.

In a new disconnected guest [mount only the reconstruction inputs](windows-imports-e2845a6c.md#repeat-without-the-original-libraries).
Use the selected TAR above, pinned LLVM-MinGW at `llvm` and Rust
1.100.0. Keep the original libraries and downloads outside this guest.

```bash
python3.13 -IB tools/rust-qa/prototype/offline/windows/recipient_imports.py \
    rebuild "$llvm" "$area/sources.tar" > "$area/rebuilt.json"
python3.13 -IB - "$area/rebuilt.json" <<'PY'
import json, sys
from pathlib import Path
r = json.loads(Path(sys.argv[1]).read_bytes())
if (r['libraries'], r['signatures']) != (371, 20551):
    raise SystemExit('Review the Microsoft metadata')
print(r['rebuilt'])
PY
```

The three GNU LLVM archives (x64, ARM64 and i686) matched the published
bytes after regeneration. The other five were compared only. Retain the
Microsoft attribution, MIT grant, disclaimer, alternative Apache text,
metadata README and editable generator. The MIT selection here applies
only to the reviewed imports. [Check each actual operator and host](wix-host-rights.md#which-rights-need-evidence)
including automation, VM, licensee, dates and applicable use terms.
Identify runtime and static components by actual link and file. For
each redistribution check the applicable grant and REDIST list, any
downstream restrictions and compatibility with AGPL. Include test
programs, earlier MSVC downloads and both standalone applications.

## WiX comparison and outstanding delivery

The MS-RL matched. None of the 3,682 Git files or four expanded streams
(19,261,440 bytes) contained an entire copy of any of the four Merge
DLLs or two validation databases. This comparison covers raw bytes and
one expansion layer. Partial copies, transformed code, deeper layers,
build outputs and historical transfers need separate review.

[Restore the editable WiX texts](wix-candidate-rebuild.md#prepare-a-clean-project-and-editable-sources)
for this revision and [repeat the disconnected build](wix-candidate-rebuild.md#rebuild-in-a-disconnected-linux-guest).
The Cloud trial acquired the 1,028 selected files via Git and checked
both Windows .NET SDK ZIPs against the approved SHA-512 digests. It
used the retained Linux toolchain, packages, icon and terms. All 161
paths, 26 assembly outputs and five binding checks agreed with the
`9e158880` control. Only the project pack, revision and tree changed
in the managed report. Compiler warnings remain in the build log.

| WiX record | SHA-256 |
| --- | --- |
| Preview | `62178e7a14475ca8d3b28dbd2f132a1fddc09e01106f51f521dc0dedb81d15c7` |
| Managed report | `c616605111d6d64d09f71be68bc33c8d445f217cb35c80d25f5e06dd0ef1a0d5` |
| 161-path layout | `b08362b8c2a73ba41a4bc1ad205b64e3e9c183811f0f29b2db9438c43b3968c0` |

The private Windows job still downloads the full upstream TAR. Keep it,
the diagnostic 193-file SDK and proprietary tool caches private. Preserve
the [actual WiX source and terms](wix-candidate-rebuild.md#source-and-redistribution-decisions)
for every distributed file containing WiX code. Include the complete
MS-RL, changes, attributions and applicable third-party notices. Resolve
earlier vendor binary use by entity, user, dates, project, revenue and
support terms. Independent compilation today cannot settle past use.

**Not performed for this revision.** Complete the [six operator and
recipient checks](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).
Document actual access for the entire applicable period, prior gaps and
remedies. For network delivery provide equivalent access to Corresponding
Source at no extra charge with clear instructions next to the download.
Include dependency sources, actual changes, generators, build and install
scripts, notices, relinking materials and any required installation
information. Test with an ordinary recipient's account. A separate
person must acquire their own tools, restore, modify, rebuild, relink
and install the programs and record failures and results.

Obtain the authorized private packages. On a licensed disconnected
Windows x64 VM [check the other 18 WiX paths](wix-candidate-rebuild.md#native-comparison-still-required)
and [bind twice](candidate-project-receipts.md#disconnected-windows-x64-binding).
Reassess both MSI inventories and installed notices. Repeat the
[Windows x64](candidate-checks.md#current-windows-procedure) and
[GNOME Wayland x64](candidate-checks.md#native-and-installed-gnome-checks)
checks with isolated profiles and synthetic data. ARM64 remains
experimental with package builds only. No release approval follows.
