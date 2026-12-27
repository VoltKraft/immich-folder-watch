# Historical FireGiant UI action

**The test MSI names a different tool version from the embedded DLL.**
Keep both identifiers when looking for historical source and license
records. The [fourth nested action](wix-util-downloads.md#actions-inside-the-historical-test-packages)
is present in the 24 earlier WiX TAR copies. The [first three](wix-action-documents.md)
matched their release debug records. This one remains unresolved.

## What to match

- The Summary Information application field in `ui.msi` is
  `FireGiant - WiX Toolset (3.11.20530.44317)`. The two type 65
  actions use `WixUIWixca` for `ValidatePath` and `PrintEula`.
  Both exports also occur in all three public comparison images.
- The x86 action identifies version `3.11.100.17619` and linker
  14.16. Its PE time field converts to April 20, 2022 at 02:02:06 UTC.
  The 15,968-byte certificate table contains a subject naming FireGiant.
  Neither field establishes authenticity or signing time. No signature
  or certificate chain was verified.
- Match `uica.pdb` with CodeView identifier
  `7f635d6e-bc4d-494a-b008-0c227e8030a8` and age 1. Neither this GUID
  nor the 81,408-byte raw code section hash matches any of the three
  WiX 3.11.0–2 release images. The [fork comparison](wix-candle-sources.md#firegiant-distribution-comparison)
  covers shared graphics and project files. It cannot identify this
  build. Keep the actual source revision, modifications, generated
  resources, DUtil, WcaUtil, Microsoft inputs and redistribution
  terms with the corresponding download. [Current WiX 3 support](https://docs.firegiant.com/wix/wix3/)
  cannot establish historical rights or delivery.
- The 652-byte license control contains placeholder text. The first
  651 bytes match `License.rtf` in the three source trees and members
  7–9 of each release extension cabinet. The final byte is LF in the
  MSI and NUL in the references. This dialog supplies no license grant.
- The only File row lists `Product.wxs` with 1,010 bytes in external
  `cab1.cab`. No such cabinet appeared as a regular file in the three
  source trees. No raw or CRLF-converted candidate matched the legacy
  MsiFileHash. The check covers 4,620 WiX 6, 3,302 fork and 3,277 WiX
  3.11.1 regular files. It cannot exclude nested cabinets or different
  transformations. A File row cannot prove that the payload was sent.

## Repeat privately

Use the LF checkout at `94aac32fe779dda55a542b98e375e3f783d3c210`,
Linux x64, Bash, GNU coreutils, curl, Python 3.12 or 3.13, OpenSSL 3,
msitools `msiinfo` 0.106 and 7-Zip 25.01 with Cab and Compound support
as `7z`. Allow 300 MiB of private space. On an authorized preparation
host reuse the six pinned files from the [release and fork comparisons](wix-candle-sources.md#repeat-on-linux)
in an absolute `area` directory, or obtain them as follows.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
get_ui_input() {
  curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 --max-filesize 50000000 "$2" -o "$area/$1"
}
get_ui_input wix6.tar.gz https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7
get_ui_input firegiant.tar.gz https://codeload.github.com/firegiant/wix3/tar.gz/c4485f107e6a4e85c98c4fc62fbebdc383f22ed7
get_ui_input wix3111rtm.tar.gz https://codeload.github.com/wixtoolset/wix3/tar.gz/eb1da27165e5cbfdff664158d03b41bce01ca0da
for v in wix311rtm wix3111rtm wix3112rtm; do
  get_ui_input "$v.zip" "https://github.com/wixtoolset/wix3/releases/download/$v/wix311-binaries.zip"
done
```

Disconnect and run the [reader](../../tools/rust-qa/prototype/msi/wix_ui_history.py)
from the checkout root. It checks the SHA-256 of each archive before
reading its contents. MD5 only compares historical File table metadata.

```bash
set -euo pipefail
umask 077
export TZ=UTC LC_ALL=C
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_wix_ui_history.py
python3 -IB "$m/wix_ui_history.py" "$area" > "$area/ui.json"
echo "75d73d066d2b49504be3c1716130dde6383af39058bea71718f25e15e84b7a6d  $area/ui.json" | sha256sum --strict -c -
```

Both interpreters produced identical reports and passed three tests.
The first comparison, using the separately fetched MSI with the same
digest, produced the same report. No historical program ran. Never
install these test packages or include them in a recipient kit.
