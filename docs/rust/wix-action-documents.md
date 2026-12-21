# Historical action sources in the WiX debug records

**Three x86 action images matched their release debug databases.**
Each of the 24 earlier companions contained all three images and the
separate FireGiant UI action inside test packages. The [four-action
comparison](wix-util-downloads.md#actions-inside-the-historical-test-packages)
identifies the exact containers and streams. This check covers 72 of
96 action occurrences. It does not cover the two outer WiX 6 actions
or change the current MSI conclusions.

The [reader](../../tools/rust-qa/prototype/msi/wix_action_documents.py)
matches the three action hashes to the previous report. It checks the
x86 machine, CodeView identifier and age and all five PE section headers
against each PDB. The two Firewall DLLs from the GitHub release packages
matched those from the NuGet comparison even though the outer NuGet
package hashes differed. Use the correct archive pins for each check.

| Source tree | Action and common files | DUtil | WcaUtil | SHA-256 records | Legacy MD5 records |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Firewall 4.0.1](https://github.com/wixtoolset/wix/tree/6e6eb47812742cfb61a1c3328ba662ec2886a4e2/src) | 7 | 15 | 5 | 13 | 14 |
| [Firewall 4.0.6](https://github.com/wixtoolset/wix/tree/73c897383236ddbbbc6ba257634013c1269ceec2/src) | 7 | 63 | 8 | 78 | 0 |
| [Util 3.11.1](https://github.com/wixtoolset/wix3/tree/eb1da27165e5cbfdff664158d03b41bce01ca0da/src) | 20 | 15 | 7 | 0 | 42 |

All 147 rows matched after conversion to CRLF. Counts are per action.
The reader maps the compiler's WiX source root and, for Firewall, the
six versioned DUtil and WcaUtil package header paths to their source
directories. Equal records for the same path count once. Preserve
each TAR's original path spelling, line endings and SHA-256. MD5 here
only compares old compiler metadata. All archives are pinned by SHA-256.

The seven Firewall entries include the two C++ inputs in each project,
three local headers, the export definition and the shared `caDecor.h`.
The 20 Util entries include all 17 project C++ inputs, `precomp.h`,
the export definition and `src/common/precomp.cpp`. The 14 legacy
records in 4.0.1 are eleven library C++ files and three library headers.
Every mapped file credits the .NET Foundation and contributors and
names MS-RL. Keep all notices and the complete license for each
[applicable distribution](wix-operator-e2845a6c.md#two-different-source-obligations).

## Microsoft and WiX library evidence

| Action | dutil.lib | wcautil.lib | libcmt.lib | libvcruntime.lib | libucrt.lib |
| --- | ---: | ---: | ---: | ---: | ---: |
| Firewall 4.0.1 | 8 | 3 | 39 | 28 | 170 |
| Firewall 4.0.6 | 8 | 3 | 40 | 28 | 170 |
| Util 3.11.1 | 14 | 7 | 34 | 20 | 151 |

These counts describe module records by library name. They do not
identify exact Microsoft archive bytes, prove that all modules
contributed code or establish redistribution rights. Check the
[actual Microsoft grants](microsoft-operator-e2845a6c.md#which-conditions-to-verify)
for each producer and downstream use. Review headers and third-party
contributions independently of the project license.

The comparison excludes generated resources, precompiled headers,
Source Link JSON, system headers, runtime sources and build scripts.
Confirm the complete editable sources, library versions, resource
inputs, generator and build instructions separately. The [FireGiant
UI comparison](wix-candle-sources.md#firegiant-distribution-comparison)
remains partial. Use the [exact debug identifier](wix-ui-history.md)
to check any future source and symbol records. No corresponding debug database is claimed for that
image. No historical program was executed or rebuilt. Actual source
delivery and authority for past transfers remain open.

## Repeat privately on Linux

Use Bash, curl, GNU coreutils, Python 3.12 or 3.13 and 7-Zip 25.01
with Cab support. Allow 1 GiB of RAM and at least 500 MiB of space in
addition to the [earlier comparison](wix-util-downloads.md#repeat-the-nested-comparison).
Keep `area` set to its private absolute directory. Retain `actions.json`,
both Firewall source TARs, `wix3111rtm.zip` and `wix3111rtm.tar.gz`.
Only the report is needed from the WiX 6 TAR comparison. On a separate
preparation host with authorized access, obtain the three additional
release archives. Reuse an already verified `wix3111rtm-dbg.zip`
from the [Candle review](wix-candle-sources.md#repeat-the-archive-checks)
if available.

```bash
set -euo pipefail
umask 077
for v in 4.0.1 4.0.6; do
  curl -qfsSL --proto '=https' --proto-redir '=https' --max-filesize 180000000 \
    "https://github.com/wixtoolset/wix/releases/download/v$v/artifacts.zip" -o "$area/$v-artifacts.zip"
done
if test ! -f "$area/wix3111rtm-dbg.zip"; then
  curl -qfsSL --proto '=https' --proto-redir '=https' --max-filesize 50000000 \
    https://github.com/wixtoolset/wix3/releases/download/wix3111rtm/wix311-debug.zip \
    -o "$area/wix3111rtm-dbg.zip"
fi
```

Disconnect and run from the observer root. Keep the report private.
Do not place any release archives or debug files on recipient media.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_wix_action_documents.py
python3 -IB "$m/wix_action_documents.py" "$area" > "$area/action-documents.json"
echo "3b0840459e753247a62c74c84db82773b14cf0f513dcf8fbc37daf278cc17894  $area/action-documents.json" | sha256sum --strict -c -
```

Expect six synthetic tests and the pinned report. Python 3.12 and
3.13 reproduced the same result with the original historical report.
The flags for UI verification, source delivery and distribution approval
must remain false.
