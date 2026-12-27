# Shipping timestamp repair JSON reader

This Linux reference calls the shipping `SqliteSyncStateStore.GetTimestampRepairsAsync`
on a fresh database for each JSON payload. The inputs come from the two
path-casing variants of the [C# legacy corpus](../../../../rust/tests/fixtures/legacy/linux).
The driver verifies their manifest and compares each public model field or
exception type with its expected value.

Run from the repository root with Python 3.11 or later, the SDK in
[`global.json`](../../../../global.json), .NET 10.0.12 and the Linux
`America/New_York` timezone data. Select a new output directory for each run.

```sh
build="$PWD/artifacts/rust/repair-codec-build"
dotnet build tools/rust-qa/storage/dotnet/StorageReadback.csproj \
  -c Release --artifacts-path "$build" -p:EnableWindowsTargeting=false
python3 -B tools/rust-qa/storage/repair-codec/run.py \
  --dotnet dotnet \
  --readback "$build/bin/StorageReadback/release/StorageReadback.dll" \
  --output artifacts/rust/repair-codec-reference-01
```

The UTC run covers JSON escaping, order, duplicate and unknown properties,
constructor defaults, explicit nulls, integer and enum conversion, the digest,
timestamp precision, and the distinction between the SQLite lookup keys and
the paths inside the selected record. Separate Linux processes read five of
the same payloads in UTC and America/New_York. These check the local offset
for dates in February 2024 and the independence of explicitly zoned timestamps.

`result.json` records the runtime and assembly identities, corpus and source
hashes, expected base records, observed differences and refusals. Its
`timestampCases` array pairs each decoded input string with its observed
UTC-normalized result or JSON null on refusal. `newYork` appears for the five
timezone controls. The temporary databases are removed after each run.

On Linux the native storage runner's `--repair-codec` option builds the Rust
scalar reader, runs both reference processes and compares their results. The
comparison supplies the winter offset for the five New York observations. To
repeat just the comparison with the same verified Cargo toolchain and cache:

```sh
(cd rust && cargo build --frozen --release -p ifw-legacy --bin legacy-probe)
python3 -B tools/rust-qa/storage/repair-codec/compare_times.py \
  --reference artifacts/rust/repair-codec-reference-01/result.json \
  --probe rust/target/release/legacy-probe \
  --output artifacts/rust/repair-codec-reference-01/rust-times.json
```

Use the actual Cargo output path if `CARGO_TARGET_DIR` is set.
