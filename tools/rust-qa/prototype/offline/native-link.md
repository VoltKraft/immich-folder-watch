# Final native links of the portable Linux x64 package

Use a verified ordinary package and its completed offline build. The host needs Python,
Bubblewrap, GNU ar and GNU strip, and enough space on a reflink-capable filesystem for
the target snapshots and linker input archives. Use a fresh evidence directory.

```sh
python3 -B tools/rust-qa/prototype/offline/native_link.py \
  --kit /path/to/extracted-source-kit --build-dir /path/to/completed-build \
  --archive-sha256 "$EXPECTED_PACKAGE_SHA256" --output /path/to/new-evidence
python3 -B tools/rust-qa/prototype/offline/native_link_map.py \
  --build-dir /path/to/completed-build --evidence /path/to/new-evidence
```

The first command opens the verified kit and build read-only, copies the two Cargo target
directories with reflinks and repeats each final Cargo unit in the original Ubuntu
compiler environment. Rust's LLD writes its input archive. A replay with a link map and
archive extraction diagnostics must reproduce the pre-strip ELF and the exact stripped
program from the supplied portable package. The ordinary Cargo unit records must also match.

Each program directory contains the linker inputs, command response, map, archive
statistics, extraction reasons and compiler messages. The second command verifies their
hashes and writes an object index. Each extracted archive member has a SHA-256 and
counts of its retained input sections, including the sections that contribute to
`.text`. The unabridged map has addresses, input sections and symbols. The index
also identifies the Cargo artifact or native input path that supplied each object.
For native static libraries produced by Cargo build scripts, it compares the actual
member bytes from the build-script archive with the Rlib member selected by LLD.

An archive may be read without contributing any object. An extracted member may have
all its sections discarded. Inlined and generic code can appear in another crate's
compiled object. Linker-synthetic sections are recorded separately. A shared library
or linker script in the input archive records a link-time dependency. Its presence does
not measure which shared-library functions execute on a particular user system.
The result describes the ordinary portable Linux x64 ELF pair for the specified package.

## Verified portable pair

The offline build at revision `9b4e8e5d23a86ac45a86b7da9bbf857dcb5aad98`
reproduced the package with SHA-256
`6ab57cd429b3ceeae9a169b796498a4afee2624f9fe035591a31fa60bc723644`.
LLD 23.1.5 reproduced both original ELFs before and after stripping.

| Link evidence | Desktop | Worker |
| --- | ---: | ---: |
| Input files | 260 | 177 |
| Distinct archives | 229 | 146 |
| Extracted archive members | 834 | 364 |
| Extracted members with a retained section | 795 | 344 |
| Object input sections in output `.text` | 28,930 | 15,335 |

The worker's Ring build-script archive contributed 27 of its 29 members.
The Ring test archive contributed zero of one. The SQLite archive's sole object
contributed 1,875 text sections. These member hashes matched the corresponding
objects in the Rlibs read by LLD. The editor extracted 16 members of
`wayland-protocols-plasma 0.3.12` contributing 30 text sections. The map
also identifies instantiations using its generated blur types in `winit` objects.

The local evidence directory is
`artifacts/rust/prototype/9b4e8e5/offline/final-native-link/`.
The summary `object-index.json` has SHA-256
`e4dbc08218c6185062feae749af5b7f2168f2cf8766bca3c4edf80a4a2d32f66`.
It identifies the capture, per-program indices and shipped ELF hashes. The capture
records the hashes of both raw linker maps and input archives. A fresh capture can
contain different temporary rustc paths. ELF equality and the member contents are
the reproducibility checks.

After removal of the historical build cache, the
[compact control](compact_link_control.py) can reconstruct the two worker
Rlibs from the verified LLD archive and the three native archives from
their original member order in a temporary directory. It uses the shared
registry archives and vendor tree matching the historical manifest.
The [test](test_linked_objects.py) still requires the original archive
hashes, linked sections and full report checksum. Run
`python3 -B tools/rust-qa/prototype/offline/test_linked_objects.py -v`
and check that the historical case ran.

## Hosted Ubuntu replay

The [native link workflow](../../../../.github/workflows/rust-linux-link-replay.yaml)
uses the original package archive pins from the
[regular replay](../../../../.github/workflows/rust-linux-archive-replay.yaml).
It fetches three pinned Python observers from the workflow commit into
a separate read-only directory. The product and its build helpers come
from the archived Git pack. The offline namespace has only loopback.

After both release builds finish, [hosted_link.py](hosted_link.py)
repeats the last Cargo unit for each executable under the same build
lock. It requires the complete compiler unit records and both pre-strip
hashes to match before accepting the independent LLD replays. The
[SQLite and ring comparison](linked-objects.md) then reads the actual
linker inputs and the worker in the rebuilt tarball. The job compares
the entire tarball, Flatpak and receipt against the original digests.
Only the archive manifest, capture summary, index summary, native
object report and their checksums leave the runner. Raw linker inputs
stay inside its temporary namespace.

For each executable, inspect `targetRlibs` in the compact
`link/object-index.json` from the extended replay. It lists the Cargo
target archives under the release directory, including those absent from
the LLD reproducer. Match each registry package and package ID digest to
the corresponding Cargo unit. Local package paths remain on the runner.
For each archive present in LLD, compare the input hash, total members,
extractions, members with retained sections and the text section counts
and bytes. Zero extractions differ from an extracted member whose sections
were all discarded. For `zbus-lockstep` also check the host library and
procedural macro separately in the [compiler evidence](../../../../docs/rust/cargo-source-history-1782c07f.md#history-of-zbus-lockstep).
Inlined functions and generated code may reside in another crate's
objects. The counts alone cannot settle attribution.

When selecting another package, update the original archive and three
output pins in both workflows and [the checked receipts](../../../tests/linux_replay_pins.py).
After observer changes review the three script hashes separately.
Run `python3 -B -m unittest discover -s tools/tests -p 'test_linux*replay.py'`
from the repository root.
