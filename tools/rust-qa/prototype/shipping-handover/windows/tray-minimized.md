# Restore the Windows editor and quit during a saved connection check

Use the [local Windows supervisor](../../../windows-local/desktop-connection/README.md)
after the [VM health checks](../../../windows-local/README.md). Provide a
verified Windows Server 2025 x64 ISO, embedded Python, the ordinary x64
ZIP with its matching repeat-build receipt and an unused evidence directory.
Use the [Job Notebook build](../../../desktop-consumer/README.md) from the
same revision for the independent desktop comparison.

~~~sh
python3 -IB tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$new_directory" \
  --trial tray-restart --storage encrypted-local --guest-ram-mib 3072 \
  --consumer-build "$notebook_compiler_output"
~~~

The standalone supervisor stages the observer before boot. Leave the input
desktop idle and allow normal guest shutdown. The same product observations
also run after portable login when adding `--check-tray-restart` to the
[portable update comparison](../../../windows-local/desktop-connection/README.md#updating-the-portable-directory-with-login-startup-enabled).
That comparison stages the deferred observer and records its separate
`tray-restart.json` in the new login session.

## What to check

The [observer](tray_restart.py) uses the disposable standard account
and three separate temporary profiles. Each editor starts with its own
synthetic folder and loopback HTTP peer. The [console driver](tray_restart.ps1)
holds the original editor, watcher and connection checker process handles.
All three starts must use the active console and the same Explorer process.

1. Change the album from **Saved** to **edited** and leave it unsaved.
   Minimize the editor and post `WM_CLOSE` only after Win32 confirms a
   visible iconic window. Require the original HWND to remain alive
   and become hidden. Add the first synthetic photo while hidden and
   hold its upload at the peer. Use Explorer's product **Open GUI**
   menu item. Verify the same restored foreground HWND, the focused
   album field, the unsaved value and both original child processes.
   The observer cannot activate the window or refocus the field to
   pass this check.
2. Keep the existing two **Restart** clicks while the upload and saved
   check are pending. Release the upload, verify exactly one replacement
   watcher, upload the second photo, stop monitoring and release the
   original check. Require the paused state, unchanged saved settings,
   both exact mappings and both assignments to **Saved**. Finish with
   **Quit** and **Discard and quit**.
3. In the second profile, hold the authenticated permission request
   and choose **Quit** without a draft. The watcher must stop normally.
   Keep the response blocked for at least 750 ms beyond the observed
   watcher exit and verify that the editor and original checker are
   still running. Release the response and require both processes to
   exit successfully without another interaction. No transfer or
   configuration change is expected.
4. In the third profile, leave the permission request pending and close
   the visible editor without minimizing it. Require the original HWND
   to be hidden when sampled 400 ms after a successful `--background`
   launch. This sample cannot rule out a brief appearance in between.
   Launch the same profile normally and check that the original HWND
   becomes visible and is not minimized. Verify the initial watcher
   and checker before and after the launches. Choose **Quit** from
   Explorer's product menu. Repeat the checks in step 3 for the
   pending reply, process exits, unchanged settings and empty history.

Require `trayVersion: 3`, `ui.minimizedClose`, `pendingQuit`, `menuQuit` and the
original restart results. With `--consumer-build`, check the separately
verified `jobNotebook` result. The test observes the ordinary product's
native window transitions. It cannot identify a particular internal
eframe pass or prove GPU device recovery.

On a timeout the observer reports both window handles, process IDs, visibility,
minimized state and whether the foreground window is the product's hidden tray
receiver. A restored editor with the receiver still in front fails this check.
Only the editor thread requests a [native foreground handoff](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setforegroundwindow)
from its own menu receiver. Windows can decline the request. Do not retry
by sending keyboard input or activating the editor from the observer.

## Verify the observer on the host

The following command parses the composed PowerShell and tests the host
checks with synthetic reports and two archived results. Set
`two_profile_report` to the earlier tray result from the local
[22-case batch](../../../../../docs/rust/local-1e7ddbf0.md#windows-x64-desktop-observations).
Only explicit `verify(report, version=1)` and `verify(report, version=2)`
accept the earlier restart-only and two-profile formats respectively.
Neither establishes the secondary launch and native Quit results.
Use the original observer tree for complete batch replay. For the
`1e7ddbf0` batch all ten staged tray observer files match `11642654`.
The batch reader compares the staged file hashes before invoking
that revision's default verifier.

~~~sh
old=artifacts/rust/prototype/6fb3f71156456944769cf20107ff49a8e343a022/local-1213
IFW_TEST_PWSH="$PWD/artifacts/rust/qa-powershell/7.7.0/pwsh" \
IFW_TRAY_V1="$old/checks/win-tray-notebook-01/result.json" \
IFW_TRAY_V2="$two_profile_report" \
  python3 -IB tools/rust-qa/prototype/shipping-handover/windows/test_tray_restart.py -v
~~~
