# Measure the packaged Windows x64 editor

Follow the [local VM precautions](../../README.md) before running the
[fresh desktop supervisor](../README.md). Use a new, offline Server 2025
guest for each comparison. The input pair is the ordinary Windows x64
package and its authenticated repeat-build receipt.

~~~sh
python3 -IB tools/rust-qa/windows-local/desktop-connection/install.py \
  "$WINDOWS_ISO" "$PYTHON_ZIP" "$PACKAGE" "$RECEIPT" "$NEW_OUTPUT" \
  --trial product-budget --storage encrypted-local --guest-ram-mib 3072 \
  --msi artifacts/rust/legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-win-x64.msi
~~~

Staging reruns the [original ETW input verification](../../performance.md)
on the two archived Actions ZIPs in the documented locations. It requires the
historical compiler commits locally. The supervisor installs the original
shipping MSI before the standard user's first login. The observer checks
the registered WPF version and executable, the unlocked console and the
packaged editor and worker. Each launch uses a new private uploadNew profile,
an empty synthetic JPEG directory and an exclusive, unserved loopback port.
The installed application uses its real Known Folders only while the observer
owns the newly created data directory.

Each subject runs three times. The recorded WPF medians and
[original tolerances](../../../windows-performance/metrics.py) are frozen
before the first Rust launch. Both applications receive WM_CLOSE and their
native Open signal. The observer records the first visible window, two
calibration reopens, visible and hidden job samples over 15 seconds each,
and eight timed close/reopen pairs. After sampling it terminates the owned
process tree and checks for surviving processes. This trial does not measure
Quit or persistence.

The supervisor retains the COM1 evidence in `native-com1-result.json`.
The host recomputes the comparison using the recorded clocks and job
samples. Presentation rates require both PID-filtered ETW calibration
reopens. An ETW refusal stays recorded under the original user token.
The file observer probes admission only. The product worker lacks the
old inventory probe's pre-scan gate and completion markers for both
100,000-file passes. Both scan p95 values therefore remain open even if
the guest admits file ETW. A partial comparison or measured excess makes
the supervisor fail after normal shutdown.

Run the portable evidence tests without an installed guest.

~~~sh
python3 -IB tools/rust-qa/windows-local/desktop-connection/product_budget/test_observer.py
~~~
