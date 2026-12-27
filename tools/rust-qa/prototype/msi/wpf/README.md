# Build the Windows x64 upgrade client on Linux

This helper builds the unsealed Windows Installer client for the private
WPF upgrade test. It uses the same package and reviewed worker graph as
the selected x64 application. Keep the product checkout separate from
the observer checkout. The product checkout needs its prepared host
toolchain, original host archive and unpacked components, reviewed Rust
vendor and realtime sources in `artifacts/rust`. The two LLVM-MinGW
inputs are `llvm.tar.xz` and `x86_64.tar.xz` from the
[Windows recipe](../../../../../docs/rust/windows-gnullvm.md).

Use private storage on Linux x64 and a disconnected build environment.
Select the full product commit, the original portable ZIP and its
independently verified SHA-256. Use fresh work and output directories.
The product and work paths must contain no spaces or commas. Retain the
private work directory at its original path for independent relinking.
Keep the raw compiler logs, linker capture and maps out of Git and off
the Windows test media.

```sh
umask 077
client=tools/rust-qa/prototype/msi/wpf
python3 -IB "$client/test_client.py"
python3 -IB "$client/client.py" build "$revision" "$project" "$llvm_inputs" \
    "$portable_zip" "$portable_sha256" "$work" "$output"
python3 -IB "$client/client.py" verify "$revision" "$project" "$llvm_inputs" \
    "$portable_zip" "$portable_sha256" "$work" "$output"
```

The build selects `immich-folder-watch-upgrade` and limits Cargo to two
jobs. Each invocation checks both portable compiler receipts and
compares the new Cargo units with the worker after accounting for the
one different bin target. Each independently relinks the trusted capture
using the pinned LLD, checks the opened inputs and compares mapped
native contributions and the full executable digest. The output contains
only `immich-folder-watch-upgrade.exe` and `build.json`.

Keep the original output untouched. The local Windows x64 VM separately
binds a copy to the exact installer with the selected MSI SHA-256
resource and checks installation and rollback. The build alone supplies
no Windows execution results. Earlier MSVC clients retain their original
compiler receipts.
