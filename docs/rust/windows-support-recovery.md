# Windows support and compiler source checks

The private [Windows workflow](../../.github/workflows/rust-candidate-windows.yaml)
at `060f42a1` adds evidence next to the separate program downloads.
At `9e158880694c74e4f23a9021814806e53184bfd9` it also covers the
mixed x64 source kit. It keeps the original compiler folders,
portable ZIP, MSI and 23-download layout. The [private build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50927566420)
was skipped on the public repository. Keep the existing visibility
guards. No new native package or independent delivery is claimed.

## Verify the downloads

Use the [full private import](candidate-project-receipts.md#verify-a-new-private-candidate)
on a trusted observer containing the product commit. Use new private
directories. Check both raw service listings, original archives and an
independent digest of the manifest. The original workflow selects the
checks. Read `windowsBinaries` and `installers` in `projects.json` and
keep the archived ZIPs intact.

| Download per architecture | Required comparison |
| --- | --- |
| `windows-support` | Starter, immediate process guard and message DLL with three compiler records, the committed LICENSE and SOURCE.txt pointing to the same early project ID, run and ZIP digest |
| `windows-compiler` | Same eight files, the editor, worker, two application compiler records, source report and third-party-notices.zip |
| `windows-x64-sources` (x64 only) | Source TAR, desktop and worker ZIPs, SHA256SUMS and all three texts from the x64 compiler download |
| `windows-payload` | Original portable ZIP, event and guard files with their records, plus the original Windows package record on x64 |
| `windows-linked` | Original MSI, SDK, host and build records with the matching LICENSE and SOURCE.txt |
| `private-rust-msi` | Identical linked files, companion and exact checksums for all seven files |

For the workflow with `candidate_binaries.py payload` also require
the [two payload attachments](candidate-project-receipts.md#verify-source-directions-and-the-windows-kit)
on each architecture. Its reviewed Windows workflow SHA-256 is
`29ec34a73556622973df32715e9619210da6cb097eab889b423809ccdae848c5`.
The only workflow change from `729c4ea9` stages these texts between
the compiler and payload uploads. Keep the historical observer and
workflow together for earlier WiX comparisons.

The [binary checks](../../tools/rust-qa/prototype/offline/candidate_binaries.py)
compare the six support inputs across stages. For the starter and
guard they check the named import route, pinned images and linker.
For the resource they check the message source, resource digest and
Rust linker invocation. The compiler download receives the portable
notice ZIP only after the three EXEs and their compiler records agree.
The notice manifest binds the target, revision, three programs,
compiler records and notice hashes. The entire portable file list
must match the installer record. The portable SPDX document in the
companion must equal the one in the notice ZIP.

The [MSI checks](../../tools/rust-qa/prototype/offline/candidate_msi_source.py)
also compare the inner portable ZIP, both native DLLs and their build
records, the x64 package record, companion inventory, guard sources,
message source and SPDX package identities. These are consistency
checks. Repeat the cabinet, installed notice, import, native SDK,
license and access reviews for the actual new packages.

For the updated mixed x64 kit the `windowsKit` record binds the
three input hashes. The outer ZIP digest covers all seven members.
The inner `SHA256SUMS` covers the TAR and both compiler ZIPs only.
Each embedded ZIP must match the package receipt. All seven files in
the two ZIPs must match their counterparts in the compiler download.
The three root attachments must agree with the compiler copies.
The full import checks this before accepting the report. The standalone
reader enforces it even without `--verify-compiler` for this layout.
Keep the notices with the distributed programs. Only the original
inputs and sums go to the isolated replay.

For the x64 kit place the authenticated ZIPs under `$area/archives`
beside `$area/verified.json`. Use the same `revision` and observer
as for the full import. With Python 3.13 run

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype
python3.13 -IB "$qa/offline/windows/candidate_inputs.py" --revision "$revision" \
    --verified "$area/verified.json" --verify-compiler --output "$area/restore"
```

Expect the original source TAR, reference and portable hashes with
`nativeBuilt=false`. Earlier compiler archives retain their exact nine-
or eleven-member layout. New downloads require fourteen. Only original
build files enter the replay. The historical [WiX receipt comparison](candidate-e2845a6c.md#check-the-product-without-installing-it)
requires exactly six support members. In its separate temporary
product directory, extract only those six after verifying the original
eight-member ZIP through the complete import. Set `products` to that
directory with the other original per-architecture folders in place.
Do this instead of extracting the support ZIPs in full there.

```bash
for arch in x64 arm64; do
  target="$products/windows-support-$arch"
  mkdir "$target"
  unzip -q -d "$target" "$area/archives/windows-support-$arch-$revision.zip" \
    -x LICENSE SOURCE.txt
  test "$(find "$target" -type f | wc -l)" = 6
done
```

Keep the complete originals, source directions and license separately.
Use the pinned WiX reader and matching host and SDK records for its
product checks. Do not copy previous package approvals or identities.

## Repeat twelve links without Windows tools

Use a fresh private Linux x64 guest with Git, Bash, Python 3.13,
curl, coreutils, tar, xz, a C compiler and 5 GiB of disposable space.
For the control set `REVISION=9e158880694c74e4f23a9021814806e53184bfd9`.
For an actual product require its independently verified revision
containing this build check. Follow the [public retrieval instructions](../../tools/rust-qa/prototype/offline/candidate-project.md#separate-public-availability-test)
through checkout or use a clean, authenticated one-commit tree. Start at
its root without a toolchain or prior target cache. For the Linux host
and two Windows target archives use only the URLs and SHA-256 values
from the checked commit.

```bash
set -euo pipefail
umask 077
test "$(git rev-parse HEAD)" = "$REVISION"
review=$(mktemp -d)
mkdir -p artifacts/rust/toolchain-inputs "$review/std"
python3.13 -IB - "$review/std" <<'PY'
import hashlib, json, pathlib, subprocess, sys
targets = json.loads(pathlib.Path('rust/toolchain-inputs.json').read_bytes())['targets']
for target, key in [('x86_64-unknown-linux-gnu', 'rust'), ('x86_64-pc-windows-msvc', 'rust-std'),
                    ('aarch64-pc-windows-msvc', 'rust-std')]:
    record = targets[target][key]
    url = record['url']
    if not url.startswith('https://static.rust-lang.org/dist/'):
        raise SystemExit('Review upstream')
    path = (pathlib.Path('artifacts/rust/toolchain-inputs') / url.split('/')[-1] if key == 'rust'
            else pathlib.Path(sys.argv[1]) / (target + '.tar.xz'))
    subprocess.run(['curl', '-q', '-fsSL', '--proto', '=https', '--proto-redir', '=https',
                    '--max-filesize', '450000000', '-o', path, url], check=True)
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != record['sha256']:
            raise SystemExit('Different Rust input')
PY
```

Disconnect the guest network and continue in the same shell.

```bash
bash tools/rust-qa/install-toolchain.sh x86_64-unknown-linux-gnu
python3.13 -IB tools/rust-qa/prototype/msi/test_named_imports.py \
    --cross-link-support "$review/std" | tee "$review/links.txt"
test "$(wc -l < "$review/links.txt")" = 12
```

Expect two matches for each of the three support files on each
architecture. The Linux Rust linker generates the import libraries
from named functions and creates the message DLL from the pinned
100-byte resource. Its PE must have no code, entry point or imports.
No Windows binary is executed. The historical `--cross-link` option
retains its eight outputs.

For an actual delivery set `projects` to the authenticated
`projects.json` and `report_sha256` to its independently confirmed
digest. Compare the twelve lines in the guest with the original
download records for the same product.

```bash
printf '%s  %s\n' "$report_sha256" "$projects" | sha256sum --strict -c -
python3.13 -IB - "$projects" "$review/links.txt" "$REVISION" <<'PY'
from pathlib import Path
import json, sys
report = json.loads(Path(sys.argv[1]).read_bytes())
if report['revision'] != sys.argv[3]:
    raise SystemExit('Different product')
paths = ['prototype-worker/Start-Immich-Folder-Watch.exe',
         'process-guard/process-guard.dll', 'message-resource/ImmichFolderWatchMessages.dll']
expected = [(arch, Path(path).name, repeat, report['windowsBinaries'][arch]['supportFiles'][path])
            for arch in ('x64', 'arm64') for path in paths for repeat in ('1', '2')]
actual = [tuple(line.split()) for line in Path(sys.argv[2]).read_text().splitlines()]
if sorted(actual) != sorted(expected):
    raise SystemExit('Different or incomplete support links')
print('All twelve support links match')
PY
```

## Results for 9e158880

Two separate anonymous single-commit checkouts through the Cloud
HTTPS proxy yielded tree `a7d5e62609340cf052f3c47ab7a2bcd6d666b501`.
One obtained the three pinned Rust archives. After disconnecting it
reproduced the twelve local results and all six original Windows
support images from `e2845a6c`. A missing line failed the comparison.
The earlier `636d162b` rehearsal gave the same twelve lines.

In the private offline control we verified ten historical ZIPs
against the [original manifest](candidate-e2845a6c.sha256) for
both targets and the separate eleventh x64 kit ZIP. We kept the
historical inputs intact. In temporary copies we simulated the
project reference with a license-only ZIP, service IDs, attachments
and updated installer sums. Both payload and companion checks passed.
The standalone x64 test selected the new workflow layout for a copy
of the old kit. Its original TAR, portable ZIP and package receipt
hashes matched the unmodified historical import. An initial fixture
used the wrong project ID when restaging the kit. The import refused
it and passed after the fixture preserved the ID. The six-file
extraction command also passed on synthetic support ZIPs. These
tests exercise the component checks. They do not authenticate a
new project, service listing, current product or recipient.

The other guest acquired the matching early project, 1,028 WiX
paths from 1,025 distinct Git blobs and the .NET Standard MIT text.
Repeat the [managed build](wix-candidate-rebuild.md#recheck-at-the-recovery-commit)
using the commit above and its workflow digest
`f335793ed29a471c87b1af3afc410bd00b6f0d6bd6d874a05b59d1bbee49c848`.
The offline build used retained SDK media, packages and icon.
The two reference profiles, 113 preview paths and 161 managed
paths agreed with the previous rehearsal. Only the revision, Git
tree and project pack digest in the preview and managed reports
changed. The 26 assemblies and five binding checks agreed. Retain
warnings CS0108, CS1701, SYSLIB0012 and SYSLIB0021.

| Private record | SHA-256 |
| --- | --- |
| Twelve lines, in build order | `496a22041c32d090ca4a0b802a4c07decf291ba131f93d0ea4a2334dff2e0617` |
| Microsoft and WiX operator check | `7d0dafa7589e45122ef0bfaf3f3bc739bcfe9ca4460cb22614f4221eb890a288` |
| Preview | `66a72a5c50d0916da9c2d6dd03a4e1f821750537b2cf00ebb63a771fccb6ed9a` |
| Managed comparison | `9e92eca9063efd1b6ec62abde653bbf3cecddd527a576ce0c800209fef7e6761` |

The isolated regression log covers 3,467 test cases counting
repeated interpreter runs. Fifteen were skipped. These include six
offline skips per interpreter and three Windows helper skips. The
837 MSI cases on each interpreter and 40 workflow checks passed.

## Operator decisions before providing a copy

1. **Microsoft.** These three helpers per architecture can be built
   from the project and pinned Rust archives on Linux without Windows
   SDK libraries, message compiler or resource compiler. Preserve
   [the generation scripts and named imports](msi-operator-obligations.md#regular-packaging).
   The separate [operator comparison](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
   matched all eight windows-rs imports and both license texts.
   Apply the MIT selection to those imports only. None of the 3,677
   project files matched a complete Merge DLL or validation database.
   This comparison cannot exclude embedded portions. Keep all six
   files, raw SDKs and tools outside the recipient selection.
   Record the actual Windows, Visual Studio, .NET, VM and automation
   terms by licensee, host, user, date and channel. For any retained
   Microsoft code check the exact applicable list and downstream
   conditions, including [earlier uses and separate MSVC applications](microsoft-operator-e2845a6c.md#which-conditions-to-verify).
2. **WiX.** Preserve independent compilation evidence for the 179-file
   route and [resolve previous use of prebuilt files](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
   by entity, dates, revenue and applicable support agreement. Keep
   the 193-file diagnostic SDK separate. For distributed files with
   WiX code provide matching source, MS-RL and notices. Independently
   review [the actual modified generator and its inputs](wix-operator-e2845a6c.md#two-different-source-obligations)
   with the project's build and installation scripts. Recheck the
   actual cabinets and actions before drawing MSI license conclusions.
3. **Source delivery.** For the download route make complete
   Corresponding Source equally accessible at no extra charge.
   Include editable changes, required dependency sources, instructions
   and Linux relinking materials. Preserve notices and [review files
   included only for acquisition](source-duties-e2845a6c.md#what-the-actual-archives-supply).
   Record who could obtain each copy, when and under what terms.
   Test access through the recipient's account and remedy past gaps.
   The Actions link expires. The early project ZIP by itself lacks
   the complete dependency and modified tool sources. Keep a working
   source route for the required period.
4. **Still untested.** Obtain the actual paired private packages on
   one corrected revision. Arrange a [separate recipient trial](recipient-record-e2845a6c.md)
   with fresh inputs, independently provisioned tools and measured
   access, edits, rebuilds, installation and relinking. Keep historical
   receipt pins separate. Run the [18 native WiX paths](wix-candidate-rebuild.md#native-comparison-still-required),
   [double product binding](candidate-project-receipts.md#disconnected-windows-x64-binding)
   and [Windows x64 and signed GNOME checks](candidate-checks.md).
   Reassess the files and both installers. No operator entitlement,
   independent delivery or distribution approval was established.
   ARM64 remains experimental with package checks only.
