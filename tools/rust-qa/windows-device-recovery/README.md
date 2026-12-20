# Windows x64 device recovery

For the [current diagnostic at e2845a6c](../../../docs/rust/device-recovery-e2845a6c.md)
use the offline Linux x64 build and the original LLVM-MinGW product.
Keep all diagnostic files outside the portable and installer inputs.

## Historical MSVC build

The [compile workflow](../../../.github/workflows/rust-windows-device-recovery.yaml)
requires private visibility on `rewrite/rust` and never starts the program.
Its older diagnostic belongs only to the matching control package.

The build extracts the [candidate at `07e3a7ef`](https://github.com/VoltKraft/immich-folder-watch/commit/07e3a7efc245916cccf2236985b6cb91d56fd93c)
into a temporary directory.
It adds an observer to that copy and retains the original CPU retry decision,
draft handling and loss callback. Compare the changes in
[build.py](build.py) with that revision before use. Verify the archive
digest from the workflow, both QA source hashes, the compiler receipt and
the diagnostic PE hash. The [ordinary editor](../../../rust/desktop/src/main.rs)
and the worker must still come from the original repeated package.

## Expected observations

Use separate private profiles on an offline Desktop Experience console.
In all successful editor sessions change the URL draft twice, check both UI
Automation providers, foreground ownership and changed pixels, then discard
and quit. Compare the settings bytes and NTFS identity. Keep the following
cases separate.

| Editor | Stimulus | Required observation |
| --- | --- | --- |
| Ordinary package | Two edits | One foreground window and no diagnostic trace |
| Diagnostic, retry | Request a texture dimension above the adapter limit | One CPU retry, successful WARP attachment and working editor |
| Diagnostic, limit | Exceed that limit on both attempts | One CPU retry, controlled failure and exit 1 |
| Diagnostic, visible | Remove the editor's own idle D3D12 device | Device error, Unknown callback and new window in the original process with the focused draft |
| Diagnostic, hidden | Close the window before removing the same kind of device | Remain hidden through the callback until a second launch requests activation, then restore the draft |

The test requests a query heap on the removed device so the backend can
report the failure even while the editor is hidden. This measures recovery
once the backend reports loss. It cannot establish how quickly a hidden
production editor will detect a physical GPU failure. The guest uses WARP.
No display driver, system graphics policy or other process is changed.

## Run the five cases

Use the [local Windows setup](../windows-local/desktop-connection/README.md).
Verify the Actions ZIP digest against its run, check the compiler's
`observerRevision` against the workflow commit and extract the two
members into a new private directory. Set `compiler_sha256` to the
verified receipt digest. The supervisor stages the additional editor
separately and verifies its hash and sources. It rejects the ordinary
package as a substitute for the diagnostic image.

```sh
export IFW_QA_DEVICE_INPUT="$verified_directory"
export IFW_QA_DEVICE_COMPILER_SHA256="$compiler_sha256"
python3 -IB tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --storage encrypted-local --guest-ram-mib 3072 --trial device-recovery
```

Check `native-com1-result.json` against the job inputs and
[host verifier](../windows-local/desktop-connection/device_recovery.py).
Require a successful shutdown and removal of the temporary directory,
disk and key. A missing event, another editor process or a lost draft
keeps the affected result open.
