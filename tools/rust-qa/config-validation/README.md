# Watch and retry runtime validation

The five signed 32-bit settings pass runtime validation when their values are greater than zero.
The assessment parses synthetic UTF-16LE YAML with the existing typed reader, normalizes the configuration using the matching native casing observation, and passes its watch and retry values to the product validator. It records the original files and ordered diagnostics. The input cases include all 32 combinations of zero and the largest signed value, default values, duplicate assignments, integer overflow and the smallest signed value.

Use the pinned native Rust toolchain and Python 3.12 or later. A completed [native YAML assessment](../yaml/README.md) provides the filtered Cargo sources and its original casing observations. For its example Linux x64 output, run

```sh
python3 tools/rust-qa/config-validation/check.py \
  --filtered-sources artifacts/rust/yaml-assessment/runs/linux-x64/filtered-sources.tar \
  --reference artifacts/rust/yaml-assessment/runs/linux-x64/reference \
  --output artifacts/rust/config-validation/linux-x64
```

The check verifies the archive digest and native feature graph before compiling in a temporary, empty Cargo home. Its binary uses the existing YAML model's Serde representation to read the numeric fields. The product validator accepts those five integers directly and has no YAML or Serde dependency.
