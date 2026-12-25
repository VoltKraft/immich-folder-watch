# Burn and CustomActionFail in the 24 historical WiX archives

**Keep the unfiltered TAR out of any further transfer.** The [24 historical
downloads](wix-util-downloads.md) contain the same six test images in
each TAR. One carries strong evidence of Microsoft debug runtime code.
Preserve the original privately for review. Establish actual access and
authorization for each past copy before deciding on any recipient action.
The [current SDK selections](wix-operator-scope.md#wix-source-acquisition)
exclude all six images. Neither current MSI installs them. Use the
[separate text reconstruction](wix-selected-texts.md) for private trials.

The [icon comparison](wix-burn-icon.md) found the unchanged Burn
bitmap in four of the six images. Review its terms separately from
the program code and linked Microsoft libraries.

## Debug runtime decision

The WiX 6.0.2 file `signed_bundle_engine.exe` has SHA-256
`5373b4fb5bf30272baf2dbe612b88d534a018f3a113180cbea281cd6323deaa9`.
Inside the engine, before its cabinet, the [reader](../../tools/rust-qa/prototype/msi/wix_burn_fixtures.py)
found all of the following at zero-based byte offsets.

| Evidence | Offset |
| --- | ---: |
| VCRuntime path ending in `std_type_info.cpp`, starting at `vcruntime` | 2513322 |
| UCRT path ending in `dbgrpt.cpp`, starting at `appcrt` | 2577008 |
| UCRT path ending in `debug_heap.cpp`, starting at UTF-16 `appcrt` | 2590760 |
| UTF-16 `_CrtIsValidHeapPointer` | 2591300 |
| `HEAP CORRUPTION DETECTED` | 2592352 |
| `CRT detected that the application wrote to memory` | 2592410 |
| Debug x86 Burn PDB path suffix including its leading backslash | 2882606 |

Neither ordinary nor delay-load imports name a CRT DLL. The
[historical native settings](https://github.com/wixtoolset/wix/blob/5b48edfd77da6a7f1c499ad30ea95b66f26ee56d/src/Directory.vcxproj.props#L77-L99)
select `MultiThreadedDebug` (`/MTd`) for native Debug builds. The
[stub project](https://github.com/wixtoolset/wix/blob/5b48edfd77da6a7f1c499ad30ea95b66f26ee56d/src/burn/stub/stub.vcxproj)
has no override. Together these support static debug linkage. The
[fixture introduction](https://github.com/wixtoolset/wix/commit/933d4fc340f989239b77bfef4212f80d0a4a65f2)
and the earlier settings do not identify the actual link. Engine and
DUtil sources differed between the two trees. The [signing test](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/test/WixToolsetTest.CoreIntegration/SigningFixture.cs#L103-L106)
also warns about differing test inputs. The PE certificate directory
is empty despite the filename.

Microsoft marks `libucrtd.lib`, `libvcruntimed.lib` and `libcmtd.lib`
[nonredistributable](https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-library-features?view=msvc-170).
Its [debug deployment guidance](https://learn.microsoft.com/en-us/cpp/windows/preparing-a-test-machine-to-run-a-debug-executable?view=msvc-170)
limits installations to one's own machines for testing and debugging.
Obtain the original link map, library versions and applicable grants,
or documented confirmation from the relevant rights holders. Check any
separate permission against the actual dates, actors, purpose and copies.
Escalate unresolved earlier access to the operator's rights reviewer.
Neither release runtime permissions nor a WiX source license alone
covers that question. Exact libraries, authorization and third-party
receipt remain unverified.

## Contents and source evidence

The report separates manifest references from bytes in the cabinets.
It checks each present WiX 3 payload against its manifest size and
checksum. Outer inputs are pinned independently with SHA-256.

- **WiX 4 test engine.** Its 2,473-byte cabinet ends at EOF. It holds
  the manifest and three files. `fakeba.dll` is 20 bytes of plain text,
  followed by two XML records. The three attached package references
  `a0` through `a2` have no corresponding bytes here.
- **Two copies of `burn.exe`.** [Core](https://github.com/wixtoolset/wix/commit/8cf0427984a88b0b3ddfb2061e5be721afffe82e)
  and [Util](https://github.com/wixtoolset/wix/commit/ff659159e041bf6c083e6b7fcb9b726065a9dd73)
  have identical bytes and version 3.14.0.1703. The WiX 3
  [version revision](https://github.com/wixtoolset/wix3/tree/d8eb5449eacab45d01ca6e300be657cf09dedfdc)
  and [later reference](https://github.com/wixtoolset/wix3/tree/1bdb4c3f20740ca90881264b1349c7bbac6bd36a)
  preceding the September 2018 COFF time have identical Git trees for
  `src/burn`, `src/libs`, `src/common` and `tools`. Build identity is open.
- **[3.14.0.4118 engine](https://github.com/wixtoolset/wix/commit/1e21a5de35a9d12218065e999f172ea766ffd3df).**
  One 199,888-byte cabinet ends at the 8,112-byte certificate directory.
  The directory extent was checked without validating signatures.
  The manifest and 33 UX files include four PE images, `mbahost.dll`,
  `BootstrapperCore.dll`, `mbapreq.dll` and `WixBA.dll`. Of the remaining
  files, 28 match the [WiX 3 reference](https://github.com/wixtoolset/wix3/tree/7ab72f4723397ce8bb76d0e28084468f7b27da96)
  exactly or with LF expanded to CRLF, including the license, theme,
  PNG, 24 localizations and configuration. The last is generated XML.
  The 16 attached references and external `NDP462-KB3151800-x86-x64-AllOS-ENU.exe`
  are absent here. Seek original builds and sources for the engine
  and four images. The version marker postdates the COFF time.
- **[CustomV3Theme](https://github.com/wixtoolset/wix/commit/8faa28db427119b3541733290d87783dd699d425).**
  Both cabinets are present. `wixstdba.dll` and `Binary.WixDepCA` in
  `SetupProject1.msi` match the Bal and Dependency extension files
  from WiX 3.11.2.4516 byte for byte. The localization, logo and
  placeholder license match [three resources](https://github.com/wixtoolset/wix3/tree/473562c0c3904216f2b6963c0ad244a8cc41e9ee/src/ext/BalExtension/wixstdba/Resources).
  The RTF asks the author to insert a license. `cab1.cab` contains
  `Product.wxs`. Retain the complete bundle and MSI sources, custom
  theme, background rights, generated data and actual terms separately.

**CustomActionFail.** The test image matches all three WiX 3 TARs
and dates back to [WiX 3.8](https://github.com/wixtoolset/wix3/commit/78e21a063e1fee79b15ad52255b37cda35eb8f81).
Preserve the MSIT 2008 credit. The [maintainer](https://github.com/wixtoolset/wix/pull/588#issuecomment-2651033862)
could not establish the original sources. A Linux metadata comparison
of the [replacement](https://github.com/wixtoolset/wix/commit/db560a43d6f6e6749a212ceca262ad5e6eec85fd)
using Roslyn from .NET SDK 10.0.401 and .NET Framework 4.7.2 references
showed `152A` for both optimization settings. The older entry point
has `00150A2B00062A`. Both return -1. A synthetic C# 3 control matched
the seven bytes but referenced a different runtime.
This separate comparison establishes neither original source nor a grant.

For every covered file trace the actual supplier, complete source,
modifications, licenses, notices and delivery under [MS-RL §3](wix-operator-e2845a6c.md#two-different-source-obligations).
Check each third-party grant and the [operator history](wix-operator-history.md)
separately. A similar build or a current public URL cannot establish
past provision. No historical Windows program was run.

## Repeat the archive checks

Use Linux x64, Bash, Python 3.12 or 3.13, 7-Zip with Cab and Compound
support and 250 MiB private scratch space. Use authorized copies only.
Set `area` to a fresh private directory with the original WiX 6 TAR
as `wix6.tar.gz` and the [3.11.2 binary ZIP](https://github.com/wixtoolset/wix3/releases/download/wix3112rtm/wix311-binaries.zip)
as `wix3112rtm.zip`. Obtain the three public comparison TARs if needed.
Keep them off recipient media.

```bash
set -euo pipefail
umask 077
for rev in 473562c0c3904216f2b6963c0ad244a8cc41e9ee d8eb5449eacab45d01ca6e300be657cf09dedfdc 7ab72f4723397ce8bb76d0e28084468f7b27da96
do
  curl -fsSL --proto '=https' --proto-redir '=https' "https://codeload.github.com/wixtoolset/wix3/tar.gz/$rev" -o "$area/$rev.tar.gz"
done
```

Disconnect the network. From the observer root run the following.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
export TMPDIR=$(mktemp -d)
python3 -IB -m unittest discover -s "$m" -p test_wix_burn_fixtures.py
python3 -IB "$m/wix_burn_fixtures.py" "$area" > "$area/burn.json"
echo "4e0fbaa8114da316f55814ff38d502aca358e156fcf40f8872cea19a16bc38a9  $area/burn.json" | sha256sum --strict -c -
```

Expect seven tests and the exact report digest. The source and resource
checks do not compile or sign the historical subjects.
