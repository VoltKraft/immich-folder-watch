# Cargo outputs outside the two Windows link captures

For the [compiler guest](README.md) at `56a25007`, `6db1b8ec`, `bcb582c1` or `d0e8d92e`, append
`--observe-cargo-outputs` to both the preparation command and the one
native invocation of `guest_vm.py`. Use a new output directory for each.
The option changes only the disposable session script and the required
return files. Keep the two original DVDs and the standard compiler checks.

After compilation the [guest observer](cargo_outputs.ps1) reads the
editor's `presser` and worker's `libc` target archives in the two fresh
Cargo trees. It also returns each library's dependency file and fingerprint.
The worker's host build script has a separate output directory. Neither
Cargo nor the linker runs again for this observation.

Keep all six files in `returned/`. Check `cargoOutputs` in `verified.json`
after successful shutdown. The [reader](cargo_outputs.py) checks the
selected revision, versioned library source, target path, features, compiler unit and archive
metadata. It compares each output digest and library name with that
program's COFF inputs. A missing or ambiguous output, unexpected captured
archive or failed original comparison prevents acceptance. The result
does not identify inlined code, retained sections or license obligations.

Run the host controls from the repository root with
`python3 -IB -m unittest discover -s tools/rust-qa/prototype/offline/windows -p test_cargo_outputs.py`.
