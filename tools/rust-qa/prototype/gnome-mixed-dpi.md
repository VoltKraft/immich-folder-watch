# Move one packaged editor between GNOME displays

Run the [observer](gnome_mixed_dpi.py) on Linux x64 with an independently
verified, extracted release package. Pass its full Git revision and a new
output directory. The observer checks `REVISION.txt`, the x64 release
compiler receipt and the two executable digests against `SHA256SUMS`.
These checks assume the original archive has already been authenticated.

~~~sh
python3 -IB tools/rust-qa/prototype/gnome_mixed_dpi_test.py -v

revision=5f8f36445e48589207b4bf9781de56e44281070e
base="artifacts/rust/prototype/$revision/local-1213"
python3 -IB tools/rust-qa/prototype/gnome_mixed_dpi.py \
  "$base/linux/immich-folder-watch-linux-x64" \
  "$base/checks/gnome-mixed-dpi-01" --revision "$revision"
~~~

Use the local GNOME stack with Bubblewrap user and network namespaces,
GNOME Shell, D-Bus, Mesa software Vulkan, AT-SPI, PipeWire, WirePlumber,
GStreamer (`pipewiresrc`, `videoconvert`, `pngenc`), Python GI and Pillow.
Run outside resource measurements. A missing namespace or a denied
loopback setup stops the trial. Keep the isolation enabled.

## What the observer verifies

The [desktop namespace](../performance/linux.py) supplies a private home,
runtime directory, network, D-Bus session and process tree. GNOME runs
headless with X11 disabled. Its keyfile settings and temporary monitor
configuration belong to this session only. The package is read-only.
There is no account, key, server or media library. The editor creates
an empty profile in private temporary storage.

1. Require one ordinary product process and one titled Wayland toplevel.
   Open Connection and focus **Immich API URL** through AT-SPI once.
   Enter eight letters through Mutter's virtual keyboard at 1×.
2. Move the window with Super+Shift+Right from 1920 × 1080 at 1×
   to 2560 × 1440 at 2×. Require the exact unsaved text, keyboard
   focus and accessible field focus before replacing the text. Return
   with Super+Shift+Left and repeat the check and edit at 1×.
3. Compare the [client protocol observations](../gui/wayland_input.py)
   with Mutter's current layout and server trace at each step. Require
   output membership, the preferred Wayland scale and a committed root
   buffer matching the logical viewport. Refuse a remapped or replaced
   product window, even if its object IDs were reused.
4. Read the actual monitor frames through private PipeWire streams. Locate
   the opaque editor panel and crop the accessible URL field before and
   after each edit. Apply the [Windows display check](../windows-local/desktop-connection/product-display.md)
   limits of at least 12 changed columns and four changed rows per unit
   of scale. Check the client and field dimensions with a tolerance of
   four pixels or 2.5% of the expected dimension, whichever is larger.
5. Require **Unsaved changes**, **Quit**, **Discard and quit**, exit
   code zero and the original settings digest after shutdown.

Check `result.json` after a successful exit. It records the input digests,
namespaces, display geometry, original PID and Wayland objects, field
text, frame dimensions, pixel counts and hashes. The output also preserves
the initial and applied configurations, protocol logs and intermediate
steps for diagnosis. Captured images and the synthetic profile stay
inside the private temporary filesystem. A partial steps file cannot
establish a pass.

The scales are real GNOME logical output scales on virtual displays.
This procedure covers the packaged editor with software rendering.
Physical monitor DPI, hardware GPU changes, fractional scales, RDP,
the installed Flatpak and resource budgets require separate observations.
