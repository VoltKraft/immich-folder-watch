# Independent inventory of a private x64 Flatpak

[verify_inventory.py](verify_inventory.py) compares the contents of the
original Flatpak with the portable package and Git sources at the same
revision. It works offline and prints one JSON record on success. It needs
the local Git objects, Python 3.11 or later, Git, Flatpak, OSTree and GNU
readelf. It leaves the checkout and both archives unchanged.

## Run on Linux

For the [private 55eead68 builds](../../../../docs/rust/candidate-artifacts.md#linux-x64-at-55eead68),
point `build` at a directory containing `portable/` and `flatpak/`.
Use each build directory separately. The verifier checks the three
local hashes before parsing, rejects critical import diagnostics
and refuses the Actions route for either private revision. For
[239ac522](../../../../docs/rust/candidate-artifacts.md#linux-x64-at-239ac522)
use its own full commit and build directory.

```sh
python3 -IB tools/rust-qa/prototype/flatpak/verify_inventory.py \
  --revision 55eead6822509b025979cf925052a50540d51928 --rebuilt "$build"
```

### Historical Actions archives

Use the original `rust-flatpak-x86_64-<revision>.zip` and
`rust-portable-x86_64-<revision>.zip` from the same
[private candidate run](../../../../docs/rust/candidate-artifacts.md).
The [replay pins](../../../tests/linux_replay_pins.py) select the Actions
checksum manifest and the separate hashes of the inner portable archive,
Flatpak build receipt and bundle. A new revision needs reviewed pins before
this check can run. Run in the repository root.

```sh
set -eu
qa=tools/rust-qa/prototype/flatpak
revision=dab7a4d5637924fb013f96e0e300b31bbb11ae06
archives=artifacts/rust/prototype/$revision/local-1213/archives
IFW_INVENTORY_ARCHIVES="$archives" python3 -IB -m unittest discover \
  -s "$qa" -p test_verify_inventory.py
python3 -IB "$qa/verify_inventory.py" --revision "$revision" "$archives"
```

The [tests](test_verify_inventory.py) use a synthetic directory listing and
in-memory substitutions. Four additional tests use the original `dab7a4d5`
archives when `IFW_INVENTORY_ARCHIVES` is set. They change copies in memory
after the outer checks, including an incorrect SPDX executable digest with
a recomputed document namespace. The last command performs the real reimport.

## What the receipt covers

The verifier places a copy of the authenticated bundle in a fresh private
directory under `/tmp`. Child processes use that directory for their home,
runtime, temporary files and separate Flatpak state. The verifier imports
the bundle into a disposable OSTree archive repository, checks the single
application ref and commit and runs `ostree fsck`. It never installs or
launches the application.

The comparison covers every directory and file in the imported commit.
Only root-owned directories with mode 0755, two 0755 executables and
0644 data files are accepted. Extended attributes must be empty. It reads
the exact bytes of all nine files in `/files`, the three exported copies
of the desktop entry and icons, and `/metadata`. The latter fixes the
x86_64 runtime and SDK at 26.08, the application command and the permission
set. The desktop entry and both icons come from the selected Git revision
with the two desktop substitutions checked independently. The portable
archive supplies the programs, compiler receipt, revision, license and
notice archive.

The verifier compares both Cargo lockfiles with Git, reads the ELF headers
and direct imports, verifies every original member digest listed by the
notice manifest, and checks the portable SPDX namespace, package references,
program hashes, Cargo build roles, native linker directives, dependencies
and font references against the compiler and notice records. A successful
comparison records 1,809 original archive members, 346 Cargo packages,
five font records and 460 SPDX packages for each control below.

| Revision | SHA-256 of JSON on stdout including the final newline |
| --- | --- |
| `dab7a4d5637924fb013f96e0e300b31bbb11ae06` | `9c25b5731a3a95690b9f742d05c8dccb2c4b70037f48f74d5e0a271783051993` |
| `77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e` | `ebe552a470f58a85175c28c07beaed28085ac9e97a659680e28ba9587c54c53b` |
| `182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d` | `82bb7a28e2283a7a580455b229da0bc60251ecfb5abe6941cccb4d6a6145a85e` |

This inventory covers the reimported x64 commit. The referenced runtime
and SDK contents, installed desktop behavior, original upstream source
archives, object-level static linkage, independent compilation and license
assessment remain separate checks. The verifier compares selected SPDX
fields and references. Full schema validation and a distribution decision
remain outside its scope. The existing [host helper review](helper_pins.py)
also checks the tree during review of a proposed update.
