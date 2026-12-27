# Windows x64 COFF inputs at bc7b7918

[The offline comparison](coff_provenance.py) reads the [hosted and guest
link indexes](coff-inputs.md#compare-the-hosted-compiler-with-the-local-windows-guest)
for the editor and worker. It needs Python 3.11 or later and the retained
local archives. It opens archive members in place. It does not start
Windows, run the compiler or extract a source tree.

## Repeat the comparison

Run from the repository root. The command compares a fresh report with
the recorded result. Use Bash with pipeline failure detection so a failed
readback fails the check even if the comparison also stops early.

```sh
set -eo pipefail
qa=tools/rust-qa/prototype/offline/windows
base=artifacts/rust/prototype
candidate=$base/bc7b7918849bf5d16f182fd3b583315599b774b5/local-1216
offline=$base/bc7b791/offline/windows-current
python3 -B -m unittest discover -s "$qa" -p 'test_coff*.py' -v
python3 -IB "$qa/coff_provenance.py" "$candidate" "$offline" |
  cmp - "$candidate/checks/coff-provenance-01/verified.json"
```

The pinned [candidate ZIP](../../../../../docs/status.md#native-windows-offline-compiler-at-bc7b7918)
supplies the PE and compiler receipt hashes. The comparison binds
`checks/hosted-comparisons-01/{desktop,worker}.zip` to those hashes and to
`guest-build/native-01/verified.json` under the offline directory.
The guest receipt pins `returned/coff.zip`. The two linkers also match
the executable inside `candidate-media/files/tools.zip`, pinned through
the media receipt. The two original crates come from
`isolated/kit/inputs/artifacts/rust/assessment-cache/registry/cache/reviewed`.
Retain these inputs to repeat the checks. The digests and observed
differences apply only to these captures.

## Read the result

| Windows x64 | Editor | Worker |
| --- | ---: | ---: |
| Captured files | 166 | 173 |
| Explicit file entries including repeats | 175 | 183 |
| Archive members compared in order | 41,662 | 13,552 |
| Target library units | 127 | 128 |
| Target Rlibs in the capture | 119 | 126 |
| Target Rlibs with observed member names | 82 | 75 |
| Rust sysroot libraries matched to the DVD inputs | 13 | 13 |
| SDK and VC libraries matched to the DVD inputs | 15 | 16 |

The file order matched by unique basename in both the response and
the capture. Library search paths differed. The editor used nine paths
on the hosted machine and seven in the guest. The worker used ten and
eight respectively. The comparison records these counts, compares
NATVIS files by basename and keeps the remaining arguments in order.
Repeated archive member names are compared by position. The
[negative controls](test_coff_provenance.py) include a swapped pair
of import objects with the same DLL name.

Each of the 37 changed editor archives had one differing member,
`lib.rmeta`. All other indexed members matched. The worker's two
differing inputs were individual code generation objects. In the
guest, object 04 was 155 bytes larger and object 11 was 155 bytes
smaller. The 32-byte direct `.data` contribution at offset zero
moved from response index 13 to 6. The packaged PE hashes matched
on both machines. The indexes alone do not explain why the intermediate
objects differed.

The editor also used `windows.0.52.0.lib` from
[windows_x86_64_msvc 0.52.6](../../../../../docs/rust/rw02-windows-imports.md).
The worker's ring archive contained 28 native objects. The twelve
prebuilt NASM objects matched their original crate members. The linker
log recorded those twelve names, twelve other native ring names and
the SQLite object name. The remaining four ring names are listed under
`programs.worker.native.ring.unobserved`.

The compiler comparison counts target library names with multiplicity.
For example, one of two editor `miniz_oxide` units had a matching archive
name. The name alone cannot identify its version. Observed member names
do not establish which sections or inlined code reached the executable.
The receipt records technical observations only.
