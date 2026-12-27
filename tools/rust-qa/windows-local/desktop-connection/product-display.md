# Move one Windows x64 product window between two RDP monitors

This observation uses a new, isolated Server 2025 x64 guest on a
disposable encrypted disk. Follow the [local VM checks](../README.md) and
the [desktop supervisor instructions](README.md) before use. Supply the
verified ISO, embedded Python and the matching portable product archive
and repeat-build receipt. Keep the console and the test session idle.

~~~sh
IFW_TEST_PWSH="$PWD/artifacts/rust/qa-powershell/7.7.0/pwsh" \
  python3 -IB tools/rust-qa/windows-local/desktop-connection/test_product_display.py -v

python3 -IB tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$new_output" \
  --trial product-display --storage encrypted-local --guest-ram-mib 3072
~~~

## Isolation and transport

The [client](product_display_client.py) needs the host's D-Bus daemon,
Mutter, gdctl, SDL3 and sdl-freerdp. It creates a private home, Wayland
socket and bus without activation services. Both host display outputs
are virtual. Mutter exposes 1600 × 1000 at scale 1 and 2560 × 1600 at
scale 2. Only the private compositor receives the layout change.
The client checks both SDL display scales and FreeRDP's monitor count.
It enables monitor attributes for the private session. Require Windows
to report the actual DPI on each monitor before judging scaling.

The supervisor's [restricted RDP transport](service_rdp.py) verifies the
QEMU loopback forwarding rule. The client pins the fresh listener certificate
from the serial console and passes the temporary login on stdin.
Clipboard sharing is disabled and no drives are redirected. The guest has
no outbound network. The console retains the serial channels while the
[second Explorer session](product_display_peer.ps1) runs under the same
disposable standard account. A fresh request nonce links the two observations.
A client exit before the result fails the trial. Allow the supervisor to
request normal guest shutdown before it closes the client, compositor and bus.

## Required observations

Check the [receipt](product_display.py) for the matching product revision
and both executable hashes. The remote foreground window must remain on
the unlocked input desktop in the second session with WTS protocol 2.
The [observer](product_display_guest.py) uses per-monitor-aware hidden
witness windows to read both Windows DPIs. The original, visible product
window must report the same values at 96 and 192 DPI. The observer moves
only that window. Windows and the product choose the new size.

The [UI Automation check](product_display_ui.ps1) enters two different
eight-letter strings in the Connection URL editor. It requires the
existing unsaved value and focus on arrival at the second display before
another edit. Check the original PID and HWND, client dimensions,
field bounds, both text providers and a rendered change in each stationary
field. The field and client should double in physical dimensions, allowing
four pixels or 2.5% of the expected new dimension for rounding. A change
must cover at least 12 columns and four rows per unit of scale. The observer
returns only field digests and pixel counts. No screenshots leave the guest.
Discard and Quit must leave the empty synthetic settings byte-identical.
The temporary profile is removed before the guest returns its report.

This comparison covers the packaged portable editor in a remote session.
It does not establish physical display behavior, GPU device recovery,
system resume, installed MSI behavior or a same-machine resource budget.
