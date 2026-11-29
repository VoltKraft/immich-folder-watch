# Apply connection on a private TLS peer

The ordinary Cargo integration test for `immich-folder-watch` calls `check_apply_connection_http` on three drafts loaded through the held-file YAML reader. The production HTTP library selects its TLS provider and the operating system's trust configuration. The peer listens on three ephemeral ports at `127.0.0.1`. The test requires an explicit invocation so ordinary unit runs can finish without a peer.

With the [native toolchain and reviewed workspace sources](../../../../docs/development.md#rust-feasibility-workspace) prepared, run these commands from the repository root on the native target. Use fresh output directories.

```sh
python3 -B tools/rust-qa/config-validation/apply-connection/build.py \
  --output artifacts/rust/apply-connection-build
python3 -B tools/rust-qa/config-validation/apply-connection/check.py \
  --build artifacts/rust/apply-connection-build \
  --output artifacts/rust/apply-connection-run
```

The build uses the normal workspace lock, Cargo home and target cache. The optional `--source-receipt` accepts the verification result from the same native workspace run. The compiler stream, first-party hashes, source review and executable digest are retained with the build. The executable stays in the Cargo target directory. To run a native compiler archive on a different machine, use `--binary PATH --sha256 DIGEST` in place of `--build`. The digest must come from the verified compiler archive. In archive mode the output can be a new absolute directory under the disposable guest’s results directory.

On Linux the test process uses a private CA file and an empty certificate directory. On Windows run the observer only on a disposable CI or VM account and append `--disposable-windows-user`. The observer generates a one-day CA, deletes its private key immediately after leaf issuance, imports only the public certificate into `CurrentUser/Root`, verifies its exact DER bytes, and removes it in a cleanup block. It reopens the store to verify removal. A forced host shutdown can interrupt cleanup. The public DER and its SHA-256 identify the entry in that disposable account. The test child uses an explicit loopback proxy bypass.

The UTF-8 draft sends two authenticated GETs. The UTF-16 draft uses a different base URL and API key and sends four GETs through both ping fallbacks and the album check. The third draft fails local validation before opening a connection. Checks cover the request method, path, authority, synthetic API-key digest, User-Agent and TLS 1.2 or newer. Both successful checks retain their own draft and still require permission checks. The observer verifies the original bytes of all three profiles after the run. `result.json` binds the program digest, `peer.json`, the Rust test log and the public certificates. Windows also records the successful store cleanup in `windows-trust.json`.
