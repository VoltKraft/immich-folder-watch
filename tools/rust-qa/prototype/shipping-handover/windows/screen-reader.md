# NVDA in the packaged Windows x64 editor

Use the [disposable Windows desktop](../../../windows-local/desktop-connection/README.md)
with a verified Server 2025 ISO, the pinned embedded Python input, and the
portable x64 product ZIP and receipt from the same repeated build. Keep the
guest offline, the standard account's console unlocked and its keyboard idle.
Do not start a second reader in this guest.

The host and guest both require the [original portable NVDA input](../../../windows-reader/run.py)
at `artifacts/rust/windows-reader/input/nvda_2026.3.1.exe` on the host.
It must have 69,896,584 bytes and SHA-256
`6f80a5b0ca720a7d0d314b5be212f37388bbe81a1107ac3298c1821a1cd3f052`.
The observer stages the verified file on the job DVD. It does not acquire
the installer. NVDA creates a portable copy in the standard test account's
temporary directory. Its private settings disable updates, usage reporting,
remote control and add-ons. An existing reader or a missing supported
speech synthesizer stops the trial. The guest has an emulated HDA
output connected to QEMU's silent backend. This verifies synthesizer
initialization and speech requests. No audio reaches the host and the
test cannot establish how the spoken words sound.

~~~sh
IFW_TEST_PWSH="$PWD/artifacts/rust/qa-powershell/7.7.0/pwsh" \
  python3 -IB tools/rust-qa/prototype/shipping-handover/windows/test_screen_reader.py -v

python3 -IB tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$new_evidence" \
  --trial screen-reader --storage encrypted-local
~~~

## Expected observations

[screen_reader.py](screen_reader.py) starts the packaged editor twice, each
time with an explicit fresh profile and an empty Windows configuration.
Before starting the speech observations the driver checks the foreground
window against the original editor handle and process. If the editor has
not become active, the driver clicks its visible **Connection** or
**Verbindung** button once. It checks the button's name, role, owner and
center before and after positioning the pointer. A covered target, changed
window or missing foreground selection stops the trial. The driver restores
the pointer before the first cue. The result records `selection` as
`initial` or `page-click` for each language. This tests focus inside the
selected editor. It does not certify automatic foreground activation on launch.

The [input driver](screen_reader.ps1) selects Connection, focuses the URL and
presses Tab to reach the protected key field. After each of three synthetic
keystrokes the next action waits for a new masked NVDA utterance. Another
Tab must focus the unchecked reveal box. Each action requires the original
foreground editor, reader and interactive session. A clear synthetic echo,
a duplicate echo, a missing localized label or an unexpected value from
a protected provider fails the trial. A protected provider may omit access
or return empty text. The unsaved draft must trigger the discard prompt.
Check normal Quit, unchanged configuration bytes and the original file ID
in both languages.

Keep the compact result from the supervisor. For each run compare the
localized focus names, roles, password flag, utterance ordinals, original
editor PID, common reader PID and session. The private log parser reads
only NVDA speech output for the announcements. It retains a log digest
and the matched labels and mask counts. The observer must remove the raw log,
reader configuration and both test profiles before reporting success.
Windows can retain the NVDA accessibility proxy DLL after Quit. The program
uses a separate, newly created `C:\ifw-ui\nvda-program` directory.
The self-extractor alone receives its own `unpack` subdirectory as
`TEMP` and `TMP`. A mapped copy of the proxy in the extracted installer
can also outlive the reader. The reader process, editor profiles, logs
and configuration still use the temporary speech profile. Never
reuse it. Confirm removal of the disposable disk and its encryption key
after shutdown before accepting the run. A failure can report an exception type
and line in the combined PowerShell driver. When available, `window/foreground`
identifies the editor state and the foreground owner by category. For example,
`visible/sibling` means a different window of the editor process held focus.
Never export window titles or raw speech logs.

This measures NVDA speech requests with eSpeak or OneCore initialized.
NVDA uses English role names while the product displays English and German.
There is no recording of speaker audio. Coverage is confined to the portable
editor's Connection controls. The installed MSI, other pages, Unicode paste
and system IME need separate observations.
