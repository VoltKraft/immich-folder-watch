# Windows notification history trial

Run the x64 trial on the [local VM with the archived sender](#original-sender-on-a-disposable-windows-x64-vm). On the native ARM64 rewrite runner the recorder uses the existing Rust executable from the same job and checks its source, native compiler, test results, dependencies and PE import table before it uses the desktop.

```powershell
python -B tools/rust-qa/windows-services/toast_console.py --observe-arm64
```

A fresh UUID identifies one synthetic app. The recorder creates a new private folder under the current user's Programs known folder. Its single shortcut targets the probe and carries the app's AUMID and a unique stub CLSID. Each subsequent process opens the installed shortcut and verifies its executable, arguments and both properties. Windows documents this mode for unpackaged apps with a protocol-type toast. The trial uses a unique inert protocol URI and requests no activation. Each toast is silent, disables mirroring and expires after five minutes. [Microsoft's shortcut instructions](https://learn.microsoft.com/en-us/windows/win32/shell/enable-desktop-toast-with-appusermodelid) · [Microsoft's unpackaged desktop activation options](https://github.com/MicrosoftDocs/windows-dev-docs/blob/2e559c1c7064af00d993650b1eb2f380a7153c94/hub/apps/design/shell/tiles-and-notifications/toast-desktop-apps.md#alternative-option---no-com--stub-clsid)

Each sender records its session, token elevation, setting query and the HRESULT of any `Show` call. One request sets `SuppressPopup`; the other allows normal presentation under Windows settings. Separate processes read the app's history through `GetHistoryWithId` and compare the actual tags, group, titles and bodies. A successful run finds both messages, removes the normal tag while the quiet tag survives, removes the quiet tag and reads an empty history. The recorder holds its runner directories and shortcut during the trial and checks removal of the synthetic profile and Start Menu folder. [Popup setting](https://learn.microsoft.com/en-us/uwp/api/windows.ui.notifications.toastnotification.suppresspopup) · [History lookup](https://learn.microsoft.com/en-us/uwp/api/windows.ui.notifications.toastnotificationhistory.gethistory?view=winrt-26100) · [Exact removal](https://learn.microsoft.com/en-us/uwp/api/windows.ui.notifications.toastnotificationhistory.remove)

The stand-alone service keeps its lockfile and all 15 exact registry archives. The `windows 0.62.2` feature change adds XML DOM and notification interfaces, WinRT apartment initialization, the Shell property store, typed property keys and PROPVARIANT support. Both target graphs were checked against the complete unpacked inputs. Their archive contents have 31 license and attribution files and contain no native binaries or fonts. The selected licenses are MIT and the additional Unicode-3.0 terms for `unicode-ident`. The native calls use the Windows Shell, COM, property system, token query and WinRT system interfaces. Each native run records the complete import table in `pe-imports.json`. [Exact archive, notice and feature-graph hashes](inputs.json) · [Microsoft Rust bindings](https://github.com/microsoft/windows-rs) · [Microsoft's original source archive](https://static.crates.io/crates/windows/windows-0.62.2.crate)

The result and raw per-process logs are under `artifacts/rust/windows-services/toast-history-<target>/`. Exit 0 records both independent history observations and exact cleanup. Exit 2 records an unavailable desktop or notification capability. Exit 1 records an invalid result, unexpected native error or unconfirmed cleanup. Banner visibility and user activation have separate desktop acceptance criteria. Detached replay verifies the complete captured import table against the original native build report, which identifies the executable by SHA-256. It also checks the original Windows desktop context and each process's session, operation and history-read phase. To replay the original positive result on any host, supply the downloaded evidence directory.

```sh
python3 -B tools/rust-qa/windows-services/toast_history.py x86_64-pc-windows-msvc --replay /path/to/evidence
```

## First notification on a fresh Windows ARM64 console

The [focused ARM64 workflow](../../../.github/workflows/rust-windows-arm64-notification.yaml)
builds the same source-bound sender on a fresh Windows 11 ARM64 runner.
It exercises the ordinary and suppressed notifications immediately after
the native Shell controls. The general desktop assessment also exercises
the sender later in its session. The fresh trial archives the compiler
and service receipt, the two notification histories and the physical
screen evidence together. Its last step requires independent confirmation
of both visible labels. When the point provider misses a label, the
original crop remains available for visual review.

The original console job queries both notification switches after the
sender exits. A second job uses its own fresh ARM64 runner. Before sending,
it opens Windows Settings and requires notifications to be on. If Do not
disturb is on, the fixture saves a run- and session-bound rollback record
to disk, switches Do not disturb off and verifies the new state. After the
sender, it restores the original setting and opens Settings once more for
an independent read. Each observation identifies and closes its own Settings
window. When Do not disturb is already off, the comparison records that
state before and after the sender.

Extract either complete archive into a separate directory. Supply its
sender directory and the corresponding policy to replay the console
identity, Settings script digest, original state and any restoration.

```powershell
python -B tools/rust-qa/windows-services/toast_console.py --check-policy permitted $historyDirectory
```

The earlier [ARM64 history at 3d55500](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46043105348/artifacts/15244648584)
contained both messages. The normal sender returned success from Show,
and selective removal ended with an empty history. Its point observer
made 93 samples across the Show call and the following ten seconds.
It saw two known Shell roots and recorded zero provider errors. Neither
label was visible to that observer. This archive predates the separate
physical screen observer.

At `6c4a364` the native ARM64 sender posted both messages and completed
selective removal. The physical observer stopped before process creation
because its launcher had received the ambient environment without the
fixture token or isolated-profile flag. Windows Settings subsequently
reported notifications on and Do not disturb on. The owned Settings
window closed. This run has no physical popup observation. The corrected
physical observer uses its own pinned marker and scratch directory, checks
them in PowerShell and records cleanup. [Original fresh-console receipt](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46103222352/artifacts/15246364381).

At `8474f1f` the native ARM64 physical observer started in session 2.
Windows PowerShell 5.1 could not resolve `Get-FileHash` before the
observer armed. The child exited, its process job drained and the private
profile was removed. The independent history replay confirmed both sends
and selective removal. Its 92 screen samples found neither label and
Settings again reported Do not disturb on. The physical observer now
uses the runtime SHA-256 implementation to hash its script and image.
[Original native process log and histories](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46104122444/artifacts/15247386025).

At `1fe4a36` the original ARM64 physical observer reached readiness
before the sender, sampled the console after Show and exited zero. It
found no matching popup. Its private job drained and its profile was
removed. The separate timed observer completed 92 samples. History replay
verified the normal and quiet messages and their selective removal.
In the sibling job, Windows PowerShell rejected the settings reader's
omitted by-reference argument before any toggle. The corrected default
supplies a reference and the regression test calls both parameter forms.
[Original console](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46105006703/artifacts/15247072856) ·
[Companion settings trial](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46105006703/artifacts/15247930467).

At `ee0bcd2` both fresh ARM64 consoles completed the settings and sender
checks. On the original console the master notification switch and Do not
disturb were on. On the comparison console the master stayed on. The
fixture observed Do not disturb on, switched it off before the sender,
read it back off after the sender, then restored it to on. A new Settings
window confirmed that restoration. The run, session and script hashes
matched the native sender receipts. The Shell reported state 6 when the
comparison started and again immediately before restoration.

Both normal and quiet sends appeared in the corresponding histories and
selective removal succeeded. Neither physical observer found the popup.
Both armed before their sender, exited zero and removed their private
profile. The independent timed observers made 92 and 93 samples
respectively. Visible ARM64 presentation remains open. Microsoft
identifies Shell state 6 as quiet time after first logon. On the local
x64 console a banner had been visible during that state.
[Original runner](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46105620407/artifacts/15246969338) ·
[Runner with verified restoration](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46105620407/artifacts/15247358753) ·
[Shell state definitions](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/ne-shellapi-query_user_notification_state) ·
[Observed x64 banner](../../../docs/rust/rw02-windows-services.md#visible-winrt-banner-on-the-local-windows-server-2025-x64-console).

## Visible normal WinRT popup

On the hosted ARM64 desktop the command above starts a second, native
PowerShell observer before the original sender. It checks the ordinary
Shell popup at the notification corner and the visible CoreWindow
candidates on the same desktop. The expected title and body must appear
inside the Shell's normal toast view and have distinct physical hit
points on the original Shell HWND. The observer
captures the screen crop containing both labels.

The focused workflow retains the history and physical observations in one
archive per console. To verify a positive physical observation, extract
both directories from the same archive and run the command below. Replay checks the original sender's
Show interval, its run and revision, the observer's native process and
desktop, and the image digest. An empty history or an unobserved popup
leaves the corresponding native check open.

Replay reports `presentation=visible` when the independent timed UI
Automation point queries also found both labels on that same Shell window.
With `review-screen-crop`, inspect the archived PNG for both strings and the
sender's token before recording a presentation result. Another surface
inside the same native window can cover accessible text.

```powershell
python -B tools/rust-qa/windows-services/toast_console.py $historyDirectory $physicalDirectory
```

The normal sender records the native performance-counter frequency and the interval around its single synchronous `Show`. An independent UI Automation process on the runner's unlocked `WinSta0\Default` desktop starts before the normal sender. It first checks for the absence of the two fresh labels, then searches for the exact normal title and body through ten seconds after the sender returns. The quiet toast has different text and uses `SuppressPopup`. The observer supplies no input and leaves notification settings and the notification center alone.

The shared Shell observer verifies two distinct on-screen points, their UI Automation labels and the native window under each point. The match must belong to a same-user Shell process in the original console session. A popup observation also requires a common ancestor with the normal toast window's automation ID, `NormalToastView` or `Normal Toast View`, on a `Windows.UI.Core.CoreWindow` host. Replay checks the recorded ancestor path from the common label container. A visible label pair from an unrecognized Shell surface is retained as a diagnostic. A Windows version exposing a different popup identity leaves the banner outcome open. The popup criterion follows the original accessibility observation from the NVDA project. [Native toast window identification](https://github.com/nvaccess/nvda/issues/5136)

The numbered `*-normal-popup.json` file binds the normal sender's original PID and creation time to the observer process, active desktop and clock interval. The matching `.log` retains its baseline, timed sweeps and terminal result when the observer ran. A complete positive trace sets `presentationObserved` to true. `normalBanners` records unavailable or incomplete observations, and `historyStatus` records the independent native delivery and exact removal. The process journal still limits each tag to one `Show`. Detached replay uses the source list from the native build to identify earlier history-only archives.

Each sender checks its installed shortcut and records the HRESULT from
`CreateToastNotifierWithId` and, when creation succeeds, the HRESULT from
`ToastNotifier.Setting`. Each pair appears in order in the original log
and in the process record's `notifierReadiness` list. A newly registered
app can return `0x80070490` during either read-only call. Only that result
permits another query. Queries are spaced 500 ms apart and bounded by
eight seconds and seventeen starts. Each child retains its 25-second
process limit. An explicit disabled setting ends the sender. If the final
notifier was created successfully and its setting alone still returns
`0x80070490`, the sender records the elapsed wait and `setting=unavailable`.
It issues one `Show` on that same notifier, as it does for an observed
enabled setting. A failed final creation, access denial or other setting
error ends the attempt. Each sender that queried a notifier records its
`postResult.setting` and signed `postResult.showHresult`. A missing Show
has a null HRESULT. Independent history reads and exact removal determine
delivery. Microsoft's Win32 example uses the verified shortcut's AUMID and
calls `Show` directly. [Desktop toast quickstart](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/legacy/hh802768%28v%3Dvs.85%29) · [Setting return values](https://learn.microsoft.com/en-us/uwp/api/windows.ui.notifications.toastnotifier.setting?view=winrt-26100)

## Per-user display name comparison

The earlier sender ended its trial on the unavailable setting. Replay
retains that sender's original contract for historical positive results.
When both shortcut-only senders stopped on `ERROR_NOT_FOUND` from the
notification setting and an independent final reader found zero entries,
the observer attempted to add one volatile display-name value under
`HKCU\Software\Classes\AppUserModelId\IFW.RustQA.Toast.<token>`.
This follows the unpackaged desktop reference's display-name registration.
The comparison retained the same shortcut, stub CLSID, caller, executable
and tags. After reading the value from a separate handle, it ran both senders
and the independent history readers again. A disabled setting or access
refusal ended the original trial. The current sender uses the shortcut-only
exchange for the unavailable-setting case. Once a sender reaches `Show`,
the observer skips the display-name comparison even if the history stays
empty or Windows refuses the call. Each tag can reach `Show` at most once
across both runs. [Microsoft's unpackaged desktop registration example](https://github.com/WindowsNotifications/desktop-toasts/blob/master/CPP-WINRT/DesktopToastsCppWinRtApp/DesktopNotificationManagerCompat.cpp)

The recorder keeps the first exchange in `shortcutOnly` and records the
second exchange's process range in `display-name.json`. Before preparing
the shortcut it checks that the UUID leaf is absent from the per-user
registry. Creating the leaf also checks the native creation disposition
for a collision. On the disposable hosted runner, the observer opens
`HKCU\Software\Classes\AppUserModelId` with rights to read and create a
child. When the namespace is missing, it opens the current user's existing
`Software\Classes` and creates the single standard container with ordinary
registry lifetime. The receipt records whether Windows created it or
another caller supplied it first. Only the UUID leaf receives a value.
A newly created shared container remains in the disposable runner profile
until the VM is discarded. On exit the observer removes
its display name, deletes the empty UUID leaf by its original handle and
checks that the name is absent. The shortcut and synthetic profile
remain pinned throughout both exchanges.
[Registry creation and dispositions](https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regcreatekeyexw) · [User-mode removal by handle](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-zwdeletekey).

## Original sender on a disposable Windows x64 VM

The former Server 2022 notification workflow uploaded `rust-native-toast-sender-<revision>`
after compiling the sender. Save the original ZIP and its Actions SHA-256 digest.
In a fresh Windows checkout of that revision, sign in on the disposable
VM's unlocked console with the standard test account. Run the following with
native x64 Python and Git from an ordinary, non-elevated shell.

```powershell
python -B tools/rust-qa/windows-services/toast_history.py x86_64-pc-windows-msvc --isolated-vm C:\QA\sender.zip --archive-sha256 $digest
```

The fixture verifies the archive, executable, compiler, dependency graph and
checkout bytes before posting. It uses the same native sender, scoped history
operations and timed Shell observer as the hosted test. The result in
`artifacts/rust/windows-services/toast-history-x86_64-pc-windows-msvc/` records
the VM observation separately from its compiler run. Replay the directory with
`--replay` and check `presentationObserved` for the visible banner.

## Ordinary notification after the ARM64 console accepts notifications

The [dedicated ARM64 trial](../../../.github/workflows/rust-windows-arm64-eligible-notification.yaml)
uses one fresh Windows 11 ARM64 console. A change to that workflow on
`rewrite/rust` or an explicit dispatch requests the longer test. The usual
fresh-console comparisons keep their 35-minute job limit.

The trial builds the original Rust sender, records both notification switches,
temporarily turns off Do not disturb if necessary, and closes its Settings
window. It checks the unlocked input desktop and calls
`SHQueryUserNotificationState` every 30 seconds for up to 65 minutes.
Each sample preserves the native HRESULT, returned state, performance
counters and elapsed time. Only a successful return of
`QUNS_ACCEPTS_NOTIFICATIONS` (5) releases the sender trial. It reads both
switches again and arms the physical observer before invoking the existing
history test. The restoration and independent Settings read also run when
the eligibility wait expires.

A separate read-only observer samples the same Shell API roughly every 25 ms
while the original sender runs. Offline replay finds the successful ordinary
WinRT `Show` in the native process log and compares its counter interval with
the raw queries. The complete queries immediately before and after the call
must each fall within 500 ms of it. Replay reports both measured gaps and
any overlapping queries. The archive retains the original executable, compiler
receipt, SHA-256 of the actual observer scripts, job and session identities,
and the source revision. The physical observer counts visits to visible
CoreWindows, verified Shell windows, completed toast-view queries and their
matches. Positive visibility still requires both synthetic labels on the
original physical Shell popup and the independent provider match.

For a downloaded archive, use the two original directories from that job.

```powershell
$target = 'aarch64-pc-windows-msvc'
python -B tools/rust-qa/windows-services/toast_eligibility.py --verify "toast-history-$target" "toast-physical-$target"
python -B tools/rust-qa/windows-services/toast_console.py --require-visible "toast-history-$target" "toast-physical-$target"
```

### Shell states over 65 minutes at 85936d4

On November 28, 2026, the fresh Windows 11 ARM64 console returned
`S_OK` in all 131 queries over 3,900.003 seconds. The first 99 samples
reported `QUNS_QUIET_TIME` (6). At 2,970.338 seconds, the state changed
to `QUNS_APP` (7) and stayed there for the remaining 32 samples.
Microsoft describes state 7 as a running Windows Store app. The API
returns a state code, with no application identity. The test recorded
the same unlocked `WinSta0\Default` console in session 2 at both ends of
the wait. [Microsoft Shell state values](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/ne-shellapi-query_user_notification_state)

The eligibility check failed at its deadline. Without an observed
`QUNS_ACCEPTS_NOTIFICATIONS` (5), the workflow skipped the ordinary
WinRT send and its physical banner capture. Visible presentation on an
eligible ARM64 console remains open. The permitted-settings comparison
observed Notifications On and temporarily turned Do not disturb Off.
Restoration observed Off before returning it to On. A separately opened
Settings window then confirmed both switches On.

The [native job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46107366401/job/140863008512)
ran at `85936d49b4acecf2a5e17a5c78a0561c2e3f07ba`. The
[original 182,294-byte ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46107366401/artifacts/15249954131)
had SHA-256 `d7c59ab411ad3d60b7e3c591a936e4927610cf5e6e8978db7de838efc4e65a99`.
Offline replay verified all 54 source hashes, the original compiled sender
(`89c66b130dbfc5abed5e90dd14111a3c2efe553c327f8ade62c9f1c60ef75619`),
the raw Shell query sequence and the Settings restoration receipts. The
archive and replay are under
`artifacts/rust/hosted-toast-history/arm64-eligible-85936d4/`.

### Ordinary notification in app state after quiet time

The [separate app-state comparison](../../../.github/workflows/rust-windows-arm64-after-quiet-app.yaml)
waits for two consecutive successful native queries reporting quiet time (6)
and then app state (7), on the same unlocked ARM64 console. On the original
131-sample trace above, only sample 100 satisfied that transition. The
strict state-5 comparison retains its own workflow and result.

The app-state comparison reopens Settings to verify Notifications On and
Do not disturb Off, closes that test window and arms the physical observer.
It checks state 7 again before starting the history trial and immediately
before launching the ordinary sender process. Replay requires exactly one
ordinary WinRT `Show`, checks state 7 around its native timing interval and
correlates its two labels, Shell view queries and physical screen observation.
The observer reads the foreground and Shell window handles, owner processes
and threads, executable basenames, classes and bounds; each snapshot retains
its counter interval and an ownership recheck. A missing window is recorded.
The observer leaves the foreground window and its process alone.

The dedicated ZIP is named `rust-after-quiet-app-arm64-<revision>`. Use the
same offline CLI commands to replay it. `requestedStateObserved` refers to
the selected comparison and `eligible` specifically to state 5.

On November 28, 2026, the [native app-state job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46113460191/job/140881921736)
at `a47dc9c7af0793111ed954f8fafa183d11aab866` recorded 95 quiet-time
queries and then state 7 at 2,850.423 seconds. Notifications were On and
Do not disturb was Off. In the same unlocked session 2, sender PID 3764
issued one ordinary WinRT `Show` with popup suppression disabled. The
call returned `S_OK` after 5.4269 ms. The nearest completed Shell queries
returned state 7 at 1.8656 ms before and 24.1467 ms after the call.

The foreground readbacks at the transition and either side of the send
identified HWND `0x10204`, class `Windows.UI.Core.CoreWindow`, owned by
`WWAHost.exe` PID 7600, thread 8588. Its bounds covered the 1024 × 768
display. The Shell desktop belonged to `explorer.exe` PID 1304.
Both window observations were read-only. The cause of the unavailable
presentation remains open.

Notification history acquired both exact tags, then removed each in turn
and returned to empty. The independent physical observer sampled 90 times
over 9.936 seconds. Its point and enumerated-window checks reached zero
verified Shell notification windows and zero matching toast views. The
visible-label requirement failed. The separate foreground readback still
identified the CoreWindow above; Microsoft limits `EnumWindows` to
top-level desktop-app windows on current Windows. Settings restored Do
not disturb to On and an independent read confirmed both switches On.
[Windows enumeration scope](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-enumwindows)

The [original ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46113460191/artifacts/15252680904)
contained 50 entries, 228,318 bytes, with SHA-256
`b7be562bb6c0254b70031a4deede47e8a4169679f43aff2f309796ffdd2385fe`.
Offline replay verified all 54 source hashes, the native compiler receipt,
the sender binary (`b0b4e2f27c315cd9ee076b4cd04488050134162c0cd388bf46ad3cb49f405d39`),
both observation streams and the independent Settings readback. The
archive and replay are under
`artifacts/rust/hosted-toast-history/app-state-trial/46113460191/`.

The original `005-post-normal.txt` recorded `setting=0` from
`ToastNotifier.Setting` (`NotificationSetting.Enabled`) and
`suppressPopup=false` for that notification. Windows exposes a separate
**Show notification banners** preference on each sender's Settings page.
The archived Settings windows measured the global Notifications and
Do not disturb switches. The per-sender banner preference for this test
identity remains unknown.
[WinRT notifier setting](https://learn.microsoft.com/en-us/uwp/api/windows.ui.notifications.toastnotifier.setting) ·
[Windows per-app notification settings](https://support.microsoft.com/en-us/windows/experience/notifications-and-do-not-disturb-in-windows)

### Foreground and desktop-root coverage on Windows ARM64

Each physical sweep adds the current foreground HWND and the immediate UI
Automation children of the input desktop to the physical point and the
classic enumerator. The raw receipt records the foreground HWND, PID, native
CoreWindow and visibility flags, and per-source candidate counts. UI
Automation supplies the top-level provider directly. A Shell child without
an HWND can supply an on-screen ordinary toast view whose center resolves
to a native CoreWindow owned by that same Shell PID. Unresolved Shell
children and provider errors have separate counts. The probe reads window
identities without saving unrelated desktop labels or window images.
[UI Automation desktop children](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.automationelement.findall)

The independent accessibility observer verifies the session, user, executable
and physical hits. A candidate screenshot requires the two exact, fresh
labels under a recognized Shell popup. The ARM64 recorder checks the capture
area against that view and its native window before and after the screen copy.
The two observers must still identify the same native HWND, Shell PID and
label runtime IDs in the original sender's timed interval for
`--require-visible` to pass. Offline replay binds the discovery helper to the
native compiler receipt and recounts each sweep, including foreground
CoreWindows omitted by classic enumeration.

The notifier's documented setting returns the app-wide notification state.
The documented Settings URI opens the Notifications page. The comparison
records the separate banner switch for the synthetic AUMID as unknown.
[WinRT notification states](https://learn.microsoft.com/en-us/uwp/api/windows.ui.notifications.notificationsetting) ·
[Windows Settings URIs](https://learn.microsoft.com/en-us/windows/apps/develop/launch/launch-settings)

The [native ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46118613866/job/140897906180)
at `bc41f495c7a5c56bea39bb7c6d6f57e88aae218e` recorded 96 quiet-time
queries before state 7 at 2,880.410 seconds. In session 2, sender PID 7972
reported `setting=0`, `suppressPopup=false` and a successful 5.3204 ms
WinRT `Show`. Separate queries returned state 7 at 28.1808 ms before and
29.5077 ms after the call. Independent history reads acquired both synthetic
notifications, removed each and confirmed an empty history. The permitted
trial recorded Do not disturb Off and restored On. Its final Settings
readback confirmed Notifications and Do not disturb both On.

Physical observer PID 4340 sampled from 15.9123 to 9,973.5997 ms after
the call returned. All 87 sweeps found the visible foreground CoreWindow,
HWND `0x10202`, belonging to `WWAHost.exe` PID 8332. All 87 matched the
independent foreground identity from the nearest sample, at most 15.9068 ms
away. Classic enumeration returned zero CoreWindows throughout. The 87
successful UI Automation root queries visited 461 direct children in total.
The physical observer found zero Shell popup candidates and took no image.
A separate accessibility observer, PID 9640, completed 92 sweeps with up to
two known Shell roots, zero provider errors and zero exact visible label
pairs. The visibility check failed. These results establish foreground
coverage on this desktop and leave ARM64 banner presentation open.

The raw sender record reported `elevated=true`. The local x64 sender
PID 6732 that produced the archived banner reported `elevated=false`.
The ARM64 Shell desktop belonged to `explorer.exe` PID 6772, thread 6328,
HWND `0x20122`. Its token elevation and integrity level, and the integrity
level of the sender, remain unmeasured. The archive therefore supports a
difference in sender elevation between these two tests. Windows provides
read-only access to the elevation flag and integrity label using a process
handle with limited query rights and a token opened with `TOKEN_QUERY`.
[Process token access](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-openprocesstoken) ·
[Token information classes](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ne-winnt-token_information_class)

The [original ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46118613866/artifacts/15254213665)
contained 50 entries, 229,993 bytes, with SHA-256
`0904e1815dcb9db2b944a5e07a62b39de231476de8377bb75e7c4b0e30e23701`.
Offline replay verified all 55 source hashes, the native sender SHA-256
`2f35b917e1f5c52eb83240fdc97e86187af8c08a80d5c449d6bd7a40e41e4b20`,
the full raw accessibility interval, the physical discovery rows and the
Settings receipts. The original inputs and `discovery-comparison.json`
are under `artifacts/rust/hosted-toast-history/app-state-trial/46118613866/`.

### Reading sender and Explorer integrity on ARM64

The [fresh ARM64 notification workflow](../../../.github/workflows/rust-windows-arm64-notification.yaml)
passes `--token-context` to the existing sender observation on its immediate,
original-policy console. In `rust-fresh-console-arm64-<revision>`, the
`toast-history-aarch64-pc-windows-msvc/result.json` field `normalTokenContext`
records the measurement request. Read the adjacent `*-normal-token.json`
for its outcome or run the ordinary detached history replay to obtain the
samples in `normalTokenContext`. Before the normal sender's
initial thread resumes, the observer checks the process handle from its
launch and the Explorer process that owns both the Shell window and the
visible taskbar on the same unlocked desktop. It rechecks those owners
after reading the tokens. The numbered `*-normal-token.json` file records
the process IDs, session numbers, sender integrity class and whether the
two accounts match. For a matching account it also records Explorer's
integrity class. The account comparison uses `EqualSid` in memory. An
unverified Shell or failed query produces an unavailable observation.
The ordinary detached history replay verifies the file against the sender
journal. Banner visibility still requires a matching on-screen observation.
[Token information](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-gettokeninformation) ·
[SID equality](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-equalsid) ·
[Mandatory integrity control](https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control)

At `3b53bd7`, the normal sender (PID 3156) and Explorer (PID 7232) on the
original console had the same TokenUser and both had high integrity in
session 2. Notifications and Do not disturb were on. The sibling job
verified Do not disturb off before its sender ran and restored it to on.
Both ordinary Show calls returned S_OK. Independent history readers found
the normal and quiet messages, verified their separate removal and read
an empty history. The physical observers found zero matching popup views
in 76 and 89 sweeps respectively. Both jobs failed the visible-label check.
Both removed their synthetic profiles and Start Menu folders and returned
to their original unlocked desktops. The original-console ZIP had 44 CRC-checked
members and 43,694 bytes, SHA-256 `ab0db813fd418d151c1fb3aaca3dee121adf7ad904778f704c5e1263aa9cb0cb`.
The sibling ZIP had 46 members and 45,314 bytes, SHA-256
`c0db85e80387850eca8ac33677cd1e18a6270d028da52230cbca6c1b2a52e916`.
Both matched their Actions digests. [Original console](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46188154479/artifacts/15280990944) · [Permitted console](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46188154479/artifacts/15281161256)

### Show Desktop on the original ARM64 Explorer

The [Show Desktop comparison](../../../.github/workflows/rust-windows-arm64-show-desktop.yaml)
has its own disposable ARM64 runner and artifact, `rust-show-desktop-arm64-<revision>`.
The earlier app-state run recorded a full-screen WWAHost window in 87 of 87
physical sweeps. This comparison waits for the same transition from quiet
time to app state, confirms the notification settings, then asks the original
Explorer to show the desktop once. It uses the public taskbar operation.
[Microsoft Shell.ToggleDesktop](https://learn.microsoft.com/en-us/windows/win32/shell/shell-toggledesktop).

The observer records the original Explorer and taskbar HWNDs, owner threads,
process creation times, unlocked input desktop and two physical hit points.
The center must initially hit the system WWAHost window identified during
the wait. After the switch it must hit Explorer's desktop, and the taskbar
point must hit the original taskbar. If the retained WWAHost HWND changes
its rectangle, the observer reads `IsIconic` twice to confirm that Windows
minimized it. The original and restored HWND must be unminimized and cover
the original screen. The physical switch is recorded even if the Shell
continues to report app state. An ordinary send requires those hits
and Shell state 5 immediately before launching the sender. The timed
observer also measures the state on both sides of the WinRT call. The
existing independent observers must find the exact title and body on the
physical Shell banner and verify its screen crop.

The workflow attempts restoration before reopening Settings, even if the
sender or the first Shell call fails. A run-bound intent is written before
each call. If the original foreground and physical hits have already
returned, the observer verifies them directly. An exposed original Explorer
permits one inverse action. An ambiguous surface or replaced process makes
restoration fail. The observer verifies the restored full-screen window and
physical hits independently of the sampled notification state. Its result is
`toast-show-desktop-aarch64-pc-windows-msvc/transition.json` in the dedicated
archive. When the sender runs, replay both `toast_eligibility.py --verify`
and `toast_console.py --require-visible` as above.

### Show Desktop result at 5ab3940

On November 28, 2026, the original Windows 11 ARM64 console reported
`QUNS_QUIET_TIME` in its first 105 samples. At 3,150.429 seconds the next
sample reported `QUNS_APP`. Session 2 remained unlocked. Explorer PID
2860 owned the desktop and taskbar, while the full-screen WWAHost window
`0x10202` (PID 8292, thread 7056) covered both the screen center
(512, 384) and the taskbar point (512, 744). Both hits and the foreground
matched immediately before the single Shell call. [Native job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46177332699/job/141078888394)

`Shell.ToggleDesktop()` returned. The observer's six-second window
expired before it could confirm a stable Explorer desktop. In its final
sample both physical hits and the foreground still named the original
WWAHost HWND. Its rectangle was (0, 0) to (1024, 768), `IsIconic` was
false and the Shell still reported `QUNS_APP`. That sample failed its
stability check. Both subsequent cleanup reads confirmed the original
full-screen foreground and physical hits, so cleanup completed without a
second toggle. The workflow skipped the ordinary sender. This trial
therefore produced neither a normal WinRT call nor a physical banner
capture. The independent Settings readback confirmed that notifications
stayed on and Do not disturb returned from off to its original on state.

The detached check matched all 58 source hashes, the native sender,
17 native evidence files and all 27 ZIP members to this run. The original
187,115-byte artifact has SHA-256
`96e74bd2baa05b646d63947967f66c3dcb5e65abe206435f748a5673821c3249`.
[Original ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46177332699/artifacts/15278232101)
