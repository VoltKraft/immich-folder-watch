# Apply connection on a private TLS peer

The ordinary Cargo integration test for `immich-folder-watch` calls `check_apply_connection_http` on three drafts loaded through the held-file YAML reader. The production HTTP library selects its TLS provider and the operating system's trust configuration. The peer listens on three ephemeral ports at `127.0.0.1`. The test requires an explicit invocation so ordinary unit runs can finish without a peer.

Each desktop session opens the configuration relative to the same directory
handle on which the fixture checked its marker. The second connection check
starts on its own snapshot before the session receives another URL and key.
Inspect the peer requests and the original YAML. The test checks the held
file again after the asynchronous result arrives.

During the same private CA trial, a fourth profile exercises
`check_apply_access_http` on an edited snapshot. Its TLS peer checks all
ten permissions, including the four possible routes for adding an asset to
an album. The peer checks the synthetic key, exact JSON and empty multipart
bytes. It refuses asset deletion with HTTP 403. The application must return
that single blocking error with the original snapshot. The editor has since
changed and refuses this superseded result. A fifth, upload-only profile
sends the same fifteen requests. Its delete permission is optional and the
editor prepares the checked draft after the same HTTP 403. See
`permissions/peer.json`, `optional-delete/peer.json` and `result.json`.
When the normal trust store rejects the issuer, the editor returns the
blocking URL diagnostic before sending an HTTP request.

With the [native toolchain and reviewed workspace sources](../../../../docs/development.md#rust-feasibility-workspace) prepared, run these commands from the repository root on the native target. Use fresh output directories.

```sh
python3 -B tools/rust-qa/config-validation/apply-connection/build.py \
  --output artifacts/rust/apply-connection-build
python3 -B tools/rust-qa/config-validation/apply-connection/check.py \
  --build artifacts/rust/apply-connection-build \
  --output artifacts/rust/apply-connection-run
```

The build uses the normal workspace lock, Cargo home and target cache. The optional `--source-receipt` accepts the verification result from the same native workspace run. The compiler stream, first-party hashes, source review and executable digest are retained with the build. The executable stays in the Cargo target directory. To run a native compiler archive on a different machine, use `--binary PATH --sha256 DIGEST` in place of `--build`. The digest must come from the verified compiler archive. In archive mode the output can be a new absolute directory under the disposable guest’s results directory.

On Linux the test process uses a private CA file and an empty certificate directory. For the positive Windows trial, run on a disposable interactive account and append `--disposable-windows-user`. Windows can ask the desktop user to confirm the certificate. Import and removal each allow two minutes to inspect and answer the system dialog. The observer generates a one-day CA, deletes its private key immediately after leaf issuance, imports only the public certificate into `CurrentUser/Root`, verifies its exact DER bytes, and removes it in a cleanup block. It reopens the store to verify removal. A forced host shutdown can interrupt cleanup. The public DER and its SHA-256 identify the entry in that disposable account. The test child uses an explicit loopback proxy bypass.

The UTF-8 draft sends two authenticated GETs. The UTF-16 file contains an earlier API path and key. The test edits both fields in memory, keeps the loaded HTTP policy, and reopens the serialized draft to verify the changed values. Its peer observes four GETs on the edited path with the edited key through both ping fallbacks and the album check. The third draft fails local validation before opening a connection. Checks cover the request method, path, authority, synthetic API-key digest, User-Agent and TLS 1.2 or newer. Both successful checks retain their own draft and still require permission checks. The observer verifies the original bytes of all three profiles after the run. `result.json` binds the program digest, `peer.json`, the Rust test log and the public certificates. Windows also records the successful store cleanup in `windows-trust.json`.

For the unattended Windows trial, run the same native binary with a separate fresh output directory:

```sh
python3 -B tools/rust-qa/config-validation/apply-connection/check.py \
  --build artifacts/rust/apply-connection-build --system-untrusted \
  --output artifacts/rust/apply-connection-untrusted
```

The normal application verifier receives a correctly signed and correctly named loopback server certificate with a new issuer. The test reads the Windows ROOT store before and after the run to check the issuer is absent. The peer records all three ClientHellos, the three unknown-CA alerts, zero completed TLS handshakes and zero HTTP requests. The signed chain and its public issuer are retained for offline verification. The native Ubuntu jobs use the positive private-CA trial. On Windows, the [realtime transport suite](../../realtime/README.md) independently exercises a successful connection with an explicitly supplied test CA. The positive application test with the Windows user's own trust store still requires the separate interactive trial.
