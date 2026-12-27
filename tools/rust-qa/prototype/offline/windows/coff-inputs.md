# Compare the final Windows x64 link inputs

The original compiler and the cold Windows guest produced different worker and
editor executables at `6dc70469`. Their receipts contain the Cargo units and
linker settings. Comparing the [PE sections and function ranges](native-guest.md)
shows that executable code moved. Identifying which object or library changed
requires collecting inputs from the two actual links.

Both historical receipts identify Rust 1.100.0 at commit `0ef1bc386`, the
same native `rust-lld.exe` digest, SDK 10.0.26100.0, VC 14.52.37025 and
the flags `/timestamp:0` and `/debug:none`. The starter receipt additionally
hashes its three imported SDK libraries. The cold guest's `returned/smoke.json`
hashes its Rust and VC tools individually. The original worker and editor
receipts lack that individual VC tool inventory and the bytes or digests of
the objects produced. A new capture can explain a historical image only when
its relink also reproduces that image's digest.

## Capture in the native build

With the original kit extracted and the pinned Rust, Git, VC and Windows SDK
environment active, run the following in the isolated standard account. Use
a short fresh build path. The Python process and the compiler must be x64.

```powershell
python.exe -B C:\qa\capture_replay.py C:\q\n\kit C:\q\d
```

Place `coff_inputs.py` beside `capture_replay.py`. The latter verifies the
kit manifest, revision and complete input inventory, then uses the kit's own
preparation and compilation functions. Cargo runs one job at a time. The
environment variable `LLD_REPRODUCE` records LLD's response file and input
bytes in separate `link-inputs\worker.tar` and `link-inputs\desktop.tar`.
The receipt comparison still checks each built PE against the original.

For comparison with another native build, set `LLD_REPRODUCE` to an absolute
private TAR path for **one** product's compiler invocation. Collect the archive
immediately after linking that product. For the editor, do this before the
separate Job Notebook build. A single shared capture filename can be
overwritten by a subsequent linker invocation. Each compiler environment needs
the same complete source selection and linker flags as its ordinary product build.

Use the following commands on a trusted local capture and the executable
produced by its compiler. The output directories must be new. Only the pinned
linker runs during replay. The matched image hash, SHA-256 of every materialized
input, archive members in stored order, verbose linker output and map remain in
the private test directory. Keep the TAR private because it contains original
Microsoft library bytes.

```powershell
$linkerSha = '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62'
python.exe -B C:\qa\coff_inputs.py index $captureA $imageA $rustLld C:\q\a --linker-sha256 $linkerSha
python.exe -B C:\qa\coff_inputs.py index $captureB $imageB $rustLld C:\q\b --linker-sha256 $linkerSha
python.exe -B C:\qa\coff_inputs.py compare C:\q\a\index.json C:\q\b\index.json
```

The comparison reports the first changed raw response line, the first changed
explicit input by filename and digest in command-line order, and the first
changed file in the TAR's recorded order. For a changing archive it compares
members by position, name and body digest. The archive digest also covers
header and alignment bytes. LLD can report the same member name for different
SDK imports. The index preserves each import object's ordinal and symbol
and records the count of each member name seen in the verbose replay.
The map gives output offsets. The TAR order alone does not establish which
member supplied a particular output instruction.

## Compare the Rust objects in the data section

For indexes produced after `db0ade09`, inspect `dataContributions`.
Each entry identifies one nonempty `.data` contribution from an explicit
Rust code generation unit in the verified link map. Its offset is relative
to the start of `.data`. Use the zero-based `responseIndex` into
`orderedResponse` and compare the object's SHA-256 with that in `files`.
The array follows output order. Archive members, zero-length sections and
ambiguous or unmatched names are excluded. This diagnostic supplements
the complete PE, response and map hashes. It cannot certify equality
between different executables.

On the [historical desktop control](#offline-amd64-coff-controls) the
replay reported response entries 12, 13 and 15 at offsets 0, 32 and 40.
Their sizes were 32, 8 and 8 bytes. The two maps and executable hashes
matched. The two verbose logs had the same 65,925 lines with multiplicity
in different orders.

## Compare the hosted compiler with the local Windows guest

The [Windows x64 reference build](../../../../../.github/workflows/rust-windows-x64-reference-link.yaml)
defaults to the archived `0caf8165` editor and worker at the ordinary hosted
compiler checkout path. For each program it compares the new image to the
hash in the tested portable package and links the captured inputs again.
Only `comparison.json` and `index.json` are retained in the candidate
artifact. A `matchesOriginal` value of `false` identifies a new compiler
sample. Compare its ordered inputs with the local guest, and report
separately whether either image matches the original ZIP. The private
compiler DVD and raw Microsoft library files stay on their build machines.

For `0caf8165`, inspect `comparison.json` under `nativeContributions`.
The [observer](reference_link.py) checks the replay map against the
index digest. It groups nonempty input sections for native object names
by basename and section. It excludes Rust codegen units. LLD can omit the
archive path from the map. Only a name unique across captured members
and standalone inputs can identify an archive member here. Check the
reported archive and member digest against the index. Keep ambiguous
names open. Sizes are hexadecimal in the map and decimal in the report.
These are mapped section sizes and can include zero-initialized data.
They do not measure installed file size or establish permission to
distribute the object. Preserve both JSON files for each role. No raw
map, library or executable is uploaded by this workflow.

The [archived-revision compiler run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48681725048)
reproduced the exact editor and worker from the tested `589014bd` ZIP.
The SHA-256 values were `9c31f2f63b5fc31d95afa62ac4980f6e78d397708130a1bbbfcbb7014183fff9`
and `9aa45e395d6d6195ca79dd4a98bf2add2f6ad0a1208cc12ff8a48be8d6223caa`.
Each captured link also reproduced its own image. The verified GitHub
archives, compiler receipts and ordered indexes are in
`artifacts/rust/prototype/589014b/offline/windows-current/guest-build/hosted-reference`.

## Offline AMD64-COFF controls

The Linux-hosted Rust compiler at the same commit and its LLVM 23.1.5 linker
compiled the historical portable starter source for the Windows x64 ABI.
The Windows Rust target libraries and the three SDK import libraries came
from the verified local Windows build medium. With capture off, with
`LLD_REPRODUCE`, and on relinking only the captured inputs, the starter had
the published prototype's SHA-256
`ff2b67b58482f29a85600fb48ed37fd0338b0660558fdf256830f92b9a6e3d45`.
A replay against a different supplied executable was rejected.

A second pair put the starter object into a COFF library and changed one
UTF-16 title character in the second source copy. Both captures reproduced
their own executables. The comparison located the first changed explicit
library at index 0 and `launcher.obj` at member index 2. Both objects were
7,589 bytes. The local evidence under
`artifacts/rust/prototype/6dc7046/offline/guest-build/link-capture-control-01/checked`
contains `portable-starter/index.json` (SHA-256
`8d2ab7c6751270cb0d2b3cd57aa9e09c7f7de5f11ad3be25ecce86e4e9b8d0a7`)
and `member-comparison.json` (SHA-256
`61903c329e1ef4c81547c36f58f37c737f9e46eeefbff33f27f2ca5e536a162c`).

The complete desktop at the same revision also compiled on Linux for
`x86_64-pc-windows-msvc` using the restored Git tree, reviewed offline
Cargo directory and Windows Rust, SDK and VC target libraries. Its 30,697,984
byte PE had SHA-256
`544c624e0cc8debf5b2a76cef38c8c8caf04582f213c0834eb9462659c7a8134`.
The 410,257,408 byte reproducer yielded the same PE in a fresh directory.
The response contains 175 explicit file arguments. The linker recorded
166 different input files, including 148 archives with 41,657 stored
members. Three implicit libraries were `msvcrt.lib`, `vcruntime.lib` and
`ucrt.lib`. The checked index under
`artifacts/rust/prototype/6dc7046/offline/guest-build/cross-desktop-control-01/checked-02/index.json`
has SHA-256 `e463e26dca4ea4b0e4d49df813ef2f815a88374a12ea84083c465f99d28caf9b`.

The same captured desktop inputs yielded that digest with one and two LLD
threads. Exchanging only the `desktop-tray` and `safe-fs` libraries on
response lines 22 and 23 yielded
`0c9ea15915000a8f33958538ccd3b0aa3c14ad9086fbbce168cc26e9eca2d436`.
Restoring their order restored the initial digest. The adjacent
`order-control.json` records the inputs, order and all four outputs.
This establishes an order-sensitive link of the full application. Both
historical Windows editor hashes differ from the Linux-hosted output. Their
original ordered linker inputs are still needed to identify the first
difference between those native builds.
