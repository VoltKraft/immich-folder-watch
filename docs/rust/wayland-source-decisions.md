# Wayland source license decisions at 07e3a7ef

Six locked archives support source decisions. Both Linux editors use
these inputs. They are absent from both Linux workers and the Windows
package worksheet. Count six distinct keys across twelve Linux entries.
All six packaged Cargo conclusions remain `NOASSERTION`. The [installed
notice and source delivery checks](#before-distribution) remain open.

## Archive decisions

Each link points to the exact original registry archive. The
[verifier](../../tools/rust-qa/prototype/offline/wayland_decisions.py)
pins each SHA-256 independently and checks it against the desktop lockfile,
both Linux source kits, both portable packages and the authenticated file
review. Each `AND` records simultaneous obligations for separate portions
of the source archive. It does not impose every listed grant on every
file, or decide the final executable's license.

| Original archive | Source expression | XMLs | Scanner paths |
| --- | --- | ---: | ---: |
| [wayland-client 0.31.15](https://static.crates.io/crates/wayland-client/wayland-client-0.31.15.crate) | MIT | 1 | 1 |
| [wayland-protocols 0.32.13](https://static.crates.io/crates/wayland-protocols/wayland-protocols-0.32.13.crate) | MIT AND HPND-sell-variant | 54 | 53 |
| [wayland-protocols-experimental 20250721.0.1](https://static.crates.io/crates/wayland-protocols-experimental/wayland-protocols-experimental-20250721.0.1.crate) | MIT | 2 | 2 |
| [wayland-protocols-misc 0.3.12](https://static.crates.io/crates/wayland-protocols-misc/wayland-protocols-misc-0.3.12.crate) | MIT AND LGPL-2.1-or-later | 4 | 4 |
| [wayland-protocols-plasma 0.3.12](https://static.crates.io/crates/wayland-protocols-plasma/wayland-protocols-plasma-0.3.12.crate) | MIT AND BSD-3-Clause AND CC0-1.0 AND HPND-sell-variant AND LGPL-2.1-or-later AND MIT-CMU | 30 | 30 |
| [wayland-protocols-wlr 0.3.12](https://static.crates.io/crates/wayland-protocols-wlr/wayland-protocols-wlr-0.3.12.crate) | MIT AND HPND-sell-variant | 10 | 10 |

Both manifests in every archive choose MIT. Retain the six original
`LICENSE.txt` copies crediting Elinor Berger and the base protocol
`protocols/COPYING`. Preserve the original upstream files, including
the supporting metadata, in the corresponding sources. The decisions
use the manifest declaration for files without a more specific grant.

- **Inline XMLs.** The 59 [MIT](https://spdx.org/licenses/MIT.html)
  and eleven [HPND-sell-variant](https://spdx.org/licenses/HPND-sell-variant.html)
  bodies match the reviewed permission and disclaimer texts after
  whitespace and case normalization. Retain every original attribution
  and full grant. The [staging XML and experimental backup](cargo-wayland-inputs-49418a6f.md#core-and-experimental-xml)
  remain source inputs. The backup has the same copyright block as the
  active XML. Its unused module and the staging XML add no scanner paths.
- **Tagged XMLs.** The 30 tagged files include 18 LGPL, ten MIT-CMU,
  one BSD-3-Clause and one MIT. Keep the two distinct
  [server decoration XMLs](cargo-wayland-inputs-49418a6f.md#two-server-decoration-inputs)
  and their single full LGPL text from Plasma. Preserve both the source
  XMLs and their license destinations. Keep all five original
  `plasma-wayland-protocols/LICENSES/` texts and `COPYING.LIB`.
- **Historical fullscreen shell.** Its exact bytes match the
  [reviewed Weston import with six spelling corrections](rw02-gui-dependencies.md#locked-assessment-and-additional-rights-holders).
  The [Weston grant](../../rust/audit/notices/weston-1.5.0-COPYING)
  preceding the libbacklight-specific section matches HPND-sell-variant.
  This accounts for the last XML and twelfth HPND assignment.
- **Other files.** Five Plasma CMake inputs carry BSD-3-Clause.
  The CI file and the C test carry CC0-1.0. All seven original ranges
  matched five distinct packaged excerpts. Retain the BSD conditions,
  disclaimer and non-endorsement clause. For HPND and [MIT-CMU](https://spdx.org/licenses/MIT-CMU.html),
  include the credits and permissions in supporting documentation and
  respect the restrictions on names in advertising and publicity.

## Offline verification

Use Python 3.11 or newer and Git on Linux. Start in the observer checkout
with the [original private archives](candidate-07e3a7ef-parity.md#prepare-the-private-inputs)
and `verified.json`. Use the [file review](cargo-notice-review-07e3a7ef.md#offline-replay)
to create the pinned worksheet if needed. The test suite also works
without private archives.

```bash
set -euo pipefail
umask 077
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
area=artifacts/rust/prototype/$revision/cloud-1219
qa=tools/rust-qa/prototype/offline
digest=e41a2570764769a5ccb1aae9ad689ebd9e427fd954d8987b1401f6479e024eef
sheet=$area/checks/notice-files.json
out=$(mktemp -d "$area/checks/wayland-XXXXXXXX")
python3 -IB "$qa/wayland_decisions_test.py"
python3 -IB "$qa/wayland_decisions.py" --revision "$revision" --worksheet "$sheet" \
  --sha256 "$digest" "$area/verified.json" > "$out/wayland.json"
echo "e1cb774a04500a689d55df259e90788e62cf78dd3faae0df5290e39c12c49d6c  $out/wayland.json" | sha256sum --strict -c -
```

All nine tests passed. Repeated comparisons produced the same report
on Python 3.12 and 3.13. The checks matched 196 original files per kit,
101 XMLs and their individual SPDX owners, 100 scanner paths, 100
copyright elements and 121 distinct packaged notices. Both desktop
receipts enabled the client bindings. Only the base protocols enabled
staging and unstable features. The [descriptor comparison](wayland-license-07e3a7ef.md#what-reached-the-executables)
is separate evidence of actual code generation and retention.

## Before distribution

Keep the Wayland backend and treat the generated material as covered by
its original terms. Both editors contain KWin blur descriptors. Follow
[LGPL 2.1 §6(a) and §6(d)](https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html#section6)
alongside [AGPL §6](https://www.gnu.org/licenses/agpl-3.0.html#section6).
Preserve recipient modification and debugging rights. Supply the complete
application and library sources, generator, build scripts, patches and
relink instructions for each distributed binary. Give recipients equivalent
access from the same download location at no additional cost. Check
redistribution rights for any included build tools separately.

**Pending for a fresh build.** Verify the [updated notice](cargo-notice-review-07e3a7ef.md#replay-the-notice-generator)
after installation in an isolated GNOME x64 account. With the new private
Flatpak installed for that account, set `portable` to the verified matching
portable directory. With Flatpak, Bash and unzip installed, run the following.

```bash
set -euo pipefail
app=io.github.voltkraft.immich-folder-watch
location=$(flatpak info --user --show-location "$app")
archive=$location/files/share/licenses/$app/third-party-notices.zip
cmp "$portable/third-party-notices.zip" "$archive"
licenses=$(dirname "$archive")
unzip -p "$archive" NOTICE.txt | cmp - "$licenses/NOTICE.txt"
unzip -p "$archive" 'crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/LICENSES/LGPL-2.1-or-later.txt' | cmp - "$licenses/LGPL-2.1-or-later.txt"
unzip -p "$archive" 'repository/tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools' | cmp - "$licenses/GPL-3.0.txt"
unzip -p "$archive" NOTICE.txt | grep -F 'KWin blur'
unzip -p "$archive" 'crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/LICENSES/LGPL-2.1-or-later.txt' | grep -F 'GNU LESSER GENERAL PUBLIC LICENSE'
```

Require identical files and both matching lines. Inspect the unpacked
guide and any in-app copyright display for prominent credit and an
accessible reference to the full terms. A match in a nested ZIP alone
does not verify visibility. The historical guide lacks that notice.

The [e2845a6c trial](linux-recipient-e2845a6c.md) reproduced the
original package and relinked the changed protocol on a clean runner.
Keep its native host procedure separate from the earlier Ubuntu kit below.

**Pending for recipient materials.** On a separate clean Linux x64 host,
follow the [offline rebuild and relink procedure](../../tools/rust-qa/prototype/offline/README.md)
using the actual proposed source kit. Require matching original digests,
then the changed blur marker in the rebuilt editor only, with an identical
worker. Run the modified editor in an isolated profile. Record the source
location and access terms. The earlier hosted relink tested a different
delivery path. ARM64 remains experimental with build-only acceptance.
No distribution or native acceptance was performed in this review.
