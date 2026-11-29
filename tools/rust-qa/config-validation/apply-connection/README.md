# Apply connection on a private TLS peer

This Linux x64 trial runs the application's `check_apply_connection` with the reqwest `AccessHttp` adapter in one native process. It opens three synthetic configurations using the product's held-file reader and normalizes each draft before applying local settings. Three TLS listeners bind to different ports on `127.0.0.1` and use a private test CA.

Supply the pinned Rust toolchain and the offline inputs from the [workspace source check](../../../../docs/development.md#rust-feasibility-workspace) and the [realtime transport assessment](../../realtime/README.md). From the repository root, use fresh output directories:

```sh
python3 -B tools/rust-qa/config-validation/apply-connection/build.py \
  --product-cargo-home artifacts/rust/cargo-home \
  --transport-cargo-home artifacts/rust/realtime-assessment/cargo-home \
  --output artifacts/rust/apply-connection-build
python3 -B tools/rust-qa/config-validation/apply-connection/check.py \
  --build artifacts/rust/apply-connection-build \
  --output artifacts/rust/apply-connection-run
```

The native build uses the two existing release manifests and lockfiles. Its test harness adds one module to a private copy of the realtime crate root. The app and HTTP adapter link against the exact same `ifw-immich` library from the product compiler. A private Rust crate metadata tag distinguishes third-party artifacts that Cargo builds from different source directories. The build receipt records the executable, original sources, compiler streams, selected libraries and link command. The optional `--product-target` and `--transport-target` arguments reuse native Cargo build caches.

The peer records method, authority, path, User-Agent, digest of the synthetic API-key header and TLS version. The first UTF-8 draft reaches the server on its first ping. The UTF-16 draft uses a different API base and key and falls back to the second ping endpoint. Both key checks return an intermediate result requiring permission checks. A third file fails local retry validation before opening a connection. The harness verifies that the earlier result still references its original draft and that all three files retain their original bytes. `peer.json` holds the observations. `result.json` binds them to the actual binary and public certificate. The fixture removes its temporary certificate keys when the run exits.
