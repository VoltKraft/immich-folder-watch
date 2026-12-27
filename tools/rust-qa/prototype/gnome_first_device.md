# GNOME cold start after a refused Vulkan device

[gnome_first_device.py](gnome_first_device.py) starts the ordinary Linux x64
editor on a new private GNOME Wayland desktop. The existing
[loss trial](README.md#restore-the-editor-after-graphics-device-loss)
requires a working first frame. This trial fails the first
`vkCreateDevice` before a device exists. The packaged editor and worker
are unchanged.

Use the same Fedora environment as the loss trial and the local pinned
toolchain under `artifacts/rust/toolchain`. Each invocation builds only
the [small observer](gnome_first_device.rs) with the pinned
[presentation counter](../performance/present.rs) in a private namespace.
The separate desktop namespace has a synthetic home and profile, loopback
only, no DRM node, a private bus and a single llvmpipe ICD. The editor
alone receives the observer's library search path and open trace stream.
The shell uses the system loader. Use a new directory for every attempt.

```sh
set -eu
qa=tools/rust-qa/prototype/gnome_first_device.py
p=artifacts/rust/prototype/25221fec504d627563d0a3a29d1b8dc0cbdf080f/local-1213
bin=$p/linux/immich-folder-watch-linux-x64/immich-folder-watch
python3 -B tools/rust-qa/prototype/gnome_first_device_test.py
python3 -B "$qa" --exe "$bin" --output "$p/checks/device-baseline-01" --baseline
python3 -B "$qa" --exe "$bin" --output "$p/checks/device-control-01" --expect-no-retry
python3 -B "$qa" --exe "$replacement/immich-folder-watch" --output "$checks/device-retry-01"
python3 -B "$qa" --exe "$replacement/immich-folder-watch" --output "$checks/device-limit-01" --unavailable
```

Set `replacement` to the extracted Linux x64 release directory and
`checks` to its evidence directory. Add `--local` only for a development
pair without a release receipt. These runs record both binary hashes
and a null revision. The negative control requires the two original
`25221fec` digests.

The observer queries `vkGetPhysicalDeviceProperties` on each attempted
device, requiring type CPU and an llvmpipe name. Event `C` records this
check. Event `X` records the synthetic first refusal with
`VK_ERROR_INITIALIZATION_FAILED`. All other attempts forward the
original creation request, recording `S` on success or `E` on error.
The existing presentation counter emits `R` on resolving presentation
and `F` for each successful or suboptimal present.

| Mode | Required trace | Required outcome |
| --- | --- | --- |
| `--baseline` | `CSRF…` | Editor usable, exit 0 |
| `--expect-no-retry` | Exactly `CX` | Original initialization error, exit 1, no upload |
| Default | `CXCSRF…` | Editor usable after one retry, exit 0 |
| `--unavailable` | Exactly `CXCX` | Both devices refused, exit 1, no upload |

Both usable cases require multiple presentations, the focused album
field accepting a real key, another frame, one exact synthetic upload
on the same watcher and a normal Quit with the edit discarded. The
original configuration digest must match after exit. The test checks
one software retry. It cannot establish a switch from a physical GPU,
Windows DX12 recovery or the behavior of a permanently unavailable ICD.

## Startup exit without a display

On Linux run the [startup exit observer](desktop_startup_exit.py)
with the editor path as its only argument.

```sh
python3 -IB tools/rust-qa/prototype/desktop_startup_exit.py "$replacement/immich-folder-watch"
```

The observer copies the editor to a temporary directory with a synthetic
worker. The private D-Bus session has no display. Release Describe first
and then Updates, then repeat in reverse order. The observer waits
for the first child to exit using a Linux process descriptor before
releasing the second. Both children must retain
the editor as their parent through release. The editor must report its
original event loop error and exit 1. This checks terminal shutdown
separately from Vulkan recovery with the packaged worker.
