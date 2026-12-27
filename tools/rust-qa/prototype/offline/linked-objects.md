# Native SQLite and ring objects in the Linux x64 worker

[linked_objects.py](linked_objects.py) checks a completed [final-link capture](native-link.md)
against the portable worker itself. It needs Python 3.11 or later, GNU `ar` and GNU
`readelf`. It reads the retained build and evidence in place and writes one new JSON file.
Run the tests from this directory with
`python3 -B -m unittest test_linked_objects test_native_link_map`. The historical package
test skips when its private object index is unavailable.

## Recheck the historical control

Run from the repository root with the retained offline build and a fresh output name.

```sh
control=artifacts/rust/prototype/9b4e8e5/offline
python3 -B tools/rust-qa/prototype/offline/linked_objects.py \
  --build-dir "$control/build" --evidence "$control/final-native-link" \
  --archive-sha256 6ab57cd429b3ceeae9a169b796498a4afee2624f9fe035591a31fa60bc723644 \
  --index-sha256 e4dbc08218c6185062feae749af5b7f2168f2cf8766bca3c4edf80a4a2d32f66 \
  --output "$control/linked-objects.json"
sha256sum "$control/linked-objects.json"
```

Only revision `9b4e8e5d23a86ac45a86b7da9bbf857dcb5aad98` has the measurements below.
The worker SHA-256 was `128069ce33087ee04c95936cc79978e8a0ce36a4896ea107006924950c5d5f1f`.
The JSON SHA-256 for this capture was
`84ab1008d99ced0556b5daa7fd56c22f9914542c9b2a6859041594fbf3c0b6cc`.

| Static archive | Objects | Extracted | With text | Text sections | Text bytes | Identical bytes | Relocation bytes | MOV to LEA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| libsqlite3-sys 0.40.0 | 1 | 1 | 1 | 1,875 | 1,618,183 | 1,521,818 | 96,340 | 25 |
| ring 0.17.14 core | 29 | 27 | 26 | 90 | 259,456 | 255,602 | 3,840 | 14 |
| ring 0.17.14 test | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

The original crates, reviewed source manifest and vendor files agreed for all 22
libsqlite3-sys and 391 ring files. The archive's compiler receipt pins the lock and
worker registry manifest. Each ring compilation unit in DWARF identifies its reviewed
C or pregenerated assembly file. SQLite has a single `STT_FILE` entry naming
`sqlite3.c`. Its amalgamation's exact `SQLITE_SOURCE_ID` occurs in both the object
and packaged worker. The JSON includes each source and object hash.

The verifier compares every loose native object with the corresponding static library
and Rust archive members. It reads the Rust archives from LLD's input tar as well as
the build tree. Cargo's native search directories, the extraction log and object index
must agree. LLD's map selects input sections and their addresses in the shipped
ELF's `.text`. The probe checks size, range, overlap and byte equality. It skips only
the four displacement bytes at supported x86-64 PC32, PLT32, GOTPCREL and
REX_GOTPCRELX relocations. For the last type it also accepts the specific RIP-relative
MOV to LEA opcode change shown separately above. Unknown relocation types fail.

## Repeat on a new package

For an offline kit, first reproduce the exact portable archive and follow the
[link capture and indexing steps](native-link.md) with fresh evidence. Preserve the
original crates, source tree, Cargo targets and both linker records. Supply the verified
archive digest and the independently recorded digest of that run's root
`object-index.json` in the command above. Temporary linker paths can change the index.

For a native Ubuntu replay, [hosted_link.py](hosted_link.py) calls
`verify_hosted(evidence, target_dir, project, package)` after `index_hosted`. Keep the
restored project, worker registry under `artifacts/rust/workspace-sources`, archives
under `artifacts/rust/cargo-home/registry/cache`, both Cargo target trees and portable
output available until the check finishes. The replay must still compare the complete
archive hash with the authenticated original. The local index digest in this mode
binds records from the same run. Retain the compact `linked-objects.json` and its
digest alongside the capture summary. Keep raw linker archives and build paths on
the runner.

## Scope of the evidence

Attribution relies on the compiler's recorded identity of each translation unit.
The check does not independently reconstruct compilation flags, header use or the
generator history of assembly. It does not resolve relocation targets or compare
data sections. Repeat the check for each candidate and verify other native inputs,
including platform libraries and Windows binaries, separately. Licensing, required
notices and RI-AC09 remain subject to review.
