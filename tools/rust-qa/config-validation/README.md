# Watch and retry runtime validation

The [native apply and TLS trial](apply-connection/README.md) exercises the
product's connection check on three normalized synthetic profiles, with
separate private peers for each draft.

The five signed 32-bit settings pass runtime validation when their values are greater than zero.
The assessment parses synthetic UTF-16LE YAML with the existing typed reader, normalizes the configuration using the matching native casing observation, and passes its watch and retry values to the product validator. It records the original files and ordered diagnostics. The input cases include all 32 combinations of zero and the largest signed value, default values, duplicate assignments, integer overflow and the smallest signed value.

Use the pinned native Rust toolchain and Python 3.12 or later. A completed [native YAML assessment](../yaml/README.md) provides the filtered Cargo sources and its original casing observations. For its example Linux x64 output, run

```sh
python3 tools/rust-qa/config-validation/check.py \
  --filtered-sources artifacts/rust/yaml-assessment/runs/linux-x64/filtered-sources.tar \
  --reference artifacts/rust/yaml-assessment/runs/linux-x64/reference \
  --output artifacts/rust/config-validation/linux-x64
```

The check verifies the archive digest and native feature graph before compiling in a temporary, empty Cargo home. Its binary reads the five integers directly from the normalized YAML model and passes them to the same validator used by the product configuration view.

## Normalized server URL diagnostics on Linux x64

The server URI comparison writes 88 synthetic URL spellings to isolated YAML profiles and tests each with HTTP disabled and enabled. Both programs open the same file, normalize it for runtime and run their local settings checks. The other settings are valid. The cases include ordinary HTTPS and reverse-proxy paths, URI delimiters, percent escapes, international hostnames, IPv6 and lengths through 70,000 characters.

Supply the native `initialize_profile` example, the `StorageReadback.dll` test driver from the storage comparison, a Linux x64 `dotnet` host and the `files/lib/immich-folder-watch` directory from the verified 3.0.4 Flatpak. The test checks the original assembly and runtime hashes and records where the host loaded them. [Original package verification](../../../docs/development.md#original-package-install-and-repair)

```sh
python3 -B tools/rust-qa/config-validation/server_uri.py \
  --product "$product_example" --storage-readback "$storage_readback" \
  --dotnet "$dotnet_host" --signed-package "$signed_app_directory" \
  --output artifacts/rust/config-validation/server-uri-linux-x64
```

The new output directory retains both executables, each original YAML file, both programs' diagnostics, and the aggregate `result.json`. Exit code 0 means every diagnostic matched. Exit code 1 reports a disagreement or a failed check. Exit code 2 means the Rust parser explicitly deferred at least one spelling and all returned diagnostics matched.
