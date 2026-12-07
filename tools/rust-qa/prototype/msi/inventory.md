# Files and sources in the Windows x64 test installer

The MSI contains the portable programs and a WiX custom-action DLL. Windows
Installer runs that DLL from the MSI's `Binary` table when checking for active
applications. On packages with the Rust event source, the cabinet also contains
`ImmichFolderWatchMessages.dll`. The two DLLs serve different purposes and
come from different source trees.

Run the following command on Linux with Python 3.11 or later, `msiinfo`
(msitools), 7-Zip, this Git checkout and the original native build inputs.
Use the `prototype.msi` and `build.json` exported together by the local
Windows guest. The current portable ZIP includes `portable.spdx.json`.

```sh
python3 -B tools/rust-qa/prototype/msi/inventory.py \
  "$msi" "$build_receipt" "$portable_zip" "$wix_util_nupkg" \
  "$wix_source_tar_gz" "$new_companion_zip" --event-compiler "$message_compiler_json"
```

Supply the original `WixToolset.Util.wixext` 6.0.2 NuGet package and the
upstream source archive with SHA-256
`9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30`.
The original Windows message-resource compiler supplied its own `compiler.json`
beside the DLL. Omit `--event-compiler` for an installer without that DLL
whose portable ZIP already contains its SPDX. Earlier private installers
through `585aef44` have no portable SPDX. Their cabinet and custom-action
bytes can be compared separately. [Pinned WiX source archive](https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7)

The verifier opens the MSI database, resolves the File table through its
components and directories, and reads every original from the embedded cabinet.
It checks the size, SHA-256 and exact member set. It also reads the installer
stream `Binary.Wix4UtilCA_X64`, compares it byte for byte with the image in the
NuGet extension and records the invoked entry points.

The resulting ZIP is a detached companion to that exact MSI. It contains
`installer.spdx.json`, the original portable SPDX, WiX's source archive,
license and binary package terms, and the per-file record `inventory.json`.
For an MSI with the event provider it also includes the original message
source and compiler receipt. The installer SPDX identifies the portable
inventory by its document namespace and checksum. The source SPDX declaration
for WiX follows its pinned repository license. The final linked-library and
distribution review of the custom-action DLL remains open.
[WiX license](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT)
