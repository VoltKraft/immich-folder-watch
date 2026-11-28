# Compile both ordinary Windows x64 programs

The native x64 developer prompt builds `ifw-combined-assessment.exe` and the ordinary WARP
editor `native-gui-assessment.exe` in one offline Cargo invocation. The input is the x64 row of
the ordinary four-target selection. Its original Fedora x64 resolver receipt was captured at
`74424e01c198fe238e333c39c61ab7f1cd684310`. The seven original file digests and receipt
digest are in [source-index.json](source-index.json).

Use the pinned toolchain, a full rewrite checkout and the completed single-program compiler
baseline from the same job. In its x64 Visual Studio developer environment run

```powershell
python -B tools/rust-qa/combined-profile/ordinary/windows/compile_x64.py --baseline artifacts/rust/combined-profile/runs/local-x64-inputs --fetch --output artifacts/rust/combined-profile/runs/ordinary-x64-inputs
```

The output directory must be new. Initial acquisition uses the existing source and font pins.
The baseline inventory supplies the reviewed registry trees. The normal editor stager reconstructs the
retained window and painter from their original archives. The two clean lock resolutions, combined
feature graph, projected first-party inputs, renderer archive and notices must reproduce the seven
original files byte for byte. The complete resolution has 255 normal/build package identities and
624 edges. The checked source directories, SQLite configuration and five verified fonts are used
when compiling. Cargo uses two build jobs. Source and lock checks run again after the link.

The archive contains the following evidence.

- `bin/` holds both native PEs. Each has its own original MSVC `/dependents` output under `imports/`.
- `build.log` holds Cargo's original compiler stream. The compiler checks every manifest and target
  against the verified Cargo metadata. The portable [binary-target reader](cargo_witness.py) checks
  each program's package identity, manifest, entry source, native release output and completed build.
- `selection/` contains the seven reproduced originals. `project-sources.zip` preserves the first-party
  sources, generated manifests and lock, and project license. `compiler-units.json` records the actual
  units, features and native link directives. `x86_64-pc-windows-msvc.json` contains the target features
  used by the existing unit checker.
- `compiler.json` binds the native revision, run and attempt, original selection, both images and
  import reports, compiler version and every other archive member's digest. Runtime and desktop
  observations require the original archive on the local Windows VM.

## Reproduce or update the source index

For a legitimate change to projected first-party inputs, run the existing four-target
[ordinary resolver](../run.py) on native Linux x64. Keep its complete result and record the SHA-256
of its original `receipt.json`. Generate the proposed index with

```sh
python3 -B tools/rust-qa/combined-profile/ordinary/windows/source_index.py --original "$selection_directory" --receipt-sha256 "$original_receipt_sha256"
```

The generator verifies the supplied receipt digest and every x64 file before printing the index.
Review source, graph and notice differences against the previous selection before committing an
updated index. The native compiler always reads the checked-in index. For the original selection,
running this command with receipt SHA-256
`cbf7518754093124c4dfb10fb440f0f3158c23a649601f34623f5d4840b1e637` reproduces the checked-in file.
