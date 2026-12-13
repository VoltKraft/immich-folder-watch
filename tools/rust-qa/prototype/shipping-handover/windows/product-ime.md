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
try Alt+backquote once. Escape must restore `Album`. Repeat A, press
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

On the next guest repeat the same cancel, commit, save and reopen
sequence. If cancellation fails after Escape, inspect the last focused
sample. Once the editor has stopped and its keyboard layout is restored,
the observer replays the recorded keys in a separate Windows Forms
text box owned by the test process. Compare the per-key fixture values,
composition starts, ends, result messages and candidate window notifications
under `ui.reference.samples`. The counters belong only to the reference.
Check its layout restoration or the recorded reference error separately.
The original editor failure still fails the trial.

Check `profileRemoved` even on failure. The observer allows up to five
seconds of retries for delayed handle release and verifies the directory
is gone. Check the original input layout, language list and capability
restoration independently.

For an offline check, set `IFW_TEST_PWSH` to the local PowerShell
executable and run from the repository root.

```sh
python3 -IB tools/rust-qa/prototype/shipping-handover/windows/test_product_ime.py
```
