# Windows support and compiler source checks

The private [Windows workflow](../../.github/workflows/rust-candidate-windows.yaml)
at `060f42a164fc653a02de3868ca976b7e0019c5dc` adds evidence next to
the separate program downloads. It keeps the original compiler folders,
portable ZIP, MSI and 23-download layout. The [private build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50925892147)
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
For the control set `REVISION=636d162bb1aacbab71e9cfb4df880365055d7bfb`.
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
