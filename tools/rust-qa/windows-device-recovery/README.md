# Windows x64 device recovery

The [compile workflow](../../../.github/workflows/rust-windows-device-recovery.yaml)
builds a diagnostic editor for the local offline guest. Only changes to the
workflow or its two compiler inputs on `rewrite/rust` trigger it. The runner
never starts this program. Keep the executable outside all portable and
installer inputs.

The build extracts the candidate at `bc7b7918` into a temporary directory.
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
