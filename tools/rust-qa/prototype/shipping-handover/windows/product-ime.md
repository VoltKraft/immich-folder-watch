# Japanese input in the packaged Windows x64 editor

Use the [local Desktop Experience supervisor](../../../windows-local/desktop-connection/README.md)
on a fresh disposable guest after the [storage and media checks](../../../windows-local/README.md).
Use the x64 portable ZIP, its matching compiler receipt and an empty output location.
Keep the guest offline and use its standard account on the console. The older
[Japanese filename trial](../../../../../docs/rust/rw02-windows-ime.md#local-windows-server-2025-x64)
identifies the Server 2025 x64 Languages and Optional Features DVD and CAB hashes.
Retain the verified CAB in
`artifacts/rust/windows-ime/offline-ja/LanguagesAndOptionalFeatures/`.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --storage encrypted-local --trial product-ime
```

The supervisor checks the CAB before and after staging. The SYSTEM helper
checks the sole CAB on the read-only job disc and records the initial state
of Japanese Basic Typing in the protected provisioning directory. If absent,
it installs this capability using only the verified optical source and
`-LimitAccess`. The user cannot choose a servicing command or write the
capability receipt. Restore runs independently of the editor. Verify
`capabilityReady` and `capabilityRestored` in the serial result, including
the original state, installed package identity and both restart flags.

The standard account uses the real editor with an empty private upload
folder and a loopback-only HTTP peer. It stops monitoring and focuses
**Immich album**. The observer uses the existing native keyboard bridge
with Escape added to its allowed gestures. It checks the owning process,
foreground window, UI Automation focus and Japanese keyboard layout.
After IME On, the A key sent through Windows `SendInput` must produce
`Albumあ` before Enter.
If the field contains only an additional Latin a, remove that letter and
try Alt+backquote once. [Cancellation](#cancellation-after-the-last-visible-composition)
must restore `Album`. Repeat A, press
Enter, and check `Albumあ` again. Restore the original input layout,
save and quit. Restore the original language list and input methods.
Reopen the same profile in a new editor process and compare the album
with the worker's saved settings. Require two clean exits, an updated
revision, an empty media folder and successful private profile cleanup.

Keep the six UI Automation values and keyboard gestures in the receipt.
They demonstrate visible, cancellable composition and a persisted edit.
Check `ui.preeditSample.value` for `Albumあ` and `ui.cancelSample.value`
for `Album`. Both the guest and the host compare these samples with the
expected edits. Each sample records the last focused read in that phase.
The optional selection detail distinguishes a caret, selected kana,
another selection and an unavailable selection. Unrecognized field
contents appear as `other`. The selection alone cannot establish
composition or commitment.
The separate assessment executable's internal IME event trace is outside
this product observation. A missing composition, incomplete restoration,
restart request or timeout leaves acceptance open. Retain the failure
and use a new disposable guest for the next run.

## Cancellation after the last visible composition

The `db0ade09` control on Server 2025 showed `Albumあ` and timed out
waiting for `Album` after Escape. The UI Automation result records the
visible values, without a trace of native IME events. On Windows,
[WM_IME_ENDCOMPOSITION](https://learn.microsoft.com/en-us/windows/win32/intl/wm-ime-endcomposition)
can reach the winit 0.30.13 backend without a commit or an explicit
empty preedit. [Ime::Disabled](https://docs.rs/winit/latest/winit/event/enum.Ime.html#variant.Disabled)
requires clearing any remaining composition. egui-winit 0.37 ignores
that event. The [desktop event adapter](../../../../../rust/desktop/src/graphics.rs)
forwards an empty preedit in this case for the current root window.
The `c4612411` package included that adapter change. The same cancellation
timed out again at the six-second wait, with the original layout and
language list restored. The previous observer populated `profileRemoved`
only after a successful visit. Its false value on failure leaves cleanup
unconfirmed.

After the same timeout at `8eb2be54`, a private Windows Forms text box
recorded one composition start and one candidate list opening for A.
Escape closed that list. The reference recorded no composition end or
result message. The editor still showed selected kana. This comparison
ended after one Escape, leaving cancellation unconfirmed.

On a new guest the observer runs the private reference before launching
the editor. Inspect the counters and fixture values in `ui.reference.samples`
and check the reference layout restoration. A second Escape in the
editor requires the same Japanese layout and keys through the first
Escape, with all three transitions in the native reference.

| Reference key | Required cumulative observations for two Escapes |
| --- | --- |
| A | One composition start and one candidate list opening |
| First Escape | One list closure, composition still active |
| Second Escape | One composition end, no result message, original text intact |

The editor still gets six seconds to show `Album` after the first Escape.
If the reference proved both steps and the focused editor still shows
`Albumあ`, retain that read in `ui.firstEscapeSample` and press Escape
once more. The editor itself must show `Album` before A and Enter can
be tested. The guest and host verify the reference and the editor
independently. The reference counters describe only the text box.

Check `profileRemoved` even on failure. The observer allows up to five
seconds of retries for delayed handle release and verifies the directory
is gone. Check the original input layout, language list and capability
restoration independently.

## Saved connection checks on the two visits

The local Windows guest at `0ef64328` recorded the candidate list
closing on the first Escape, the composition ending without a result
on the second, and `Albumあ` after saving and reopening. The loopback
peer refused 16 requests. The earlier report only counts them. Keep
that run failed.

On the next guest compare `permissionProbes` with the exact ordered
eight non-GET probes per saved connection check. A complete sequence
must be present. The observer checks the synthetic key, empty multipart
upload, exact JSON, invalid IDs and bodyless delete. The search returns
an empty page. Requests that would change data receive a client error
and can never create an album or store bytes on this peer. Require
`unexpectedRequests` to be zero. Do not infer the original Windows
request bodies from the Linux comparison.

For an offline check, set `IFW_TEST_PWSH` to the local PowerShell
executable and run from the repository root.

```sh
python3 -IB tools/rust-qa/prototype/shipping-handover/windows/test_product_ime.py
```
