# Edited WiX CLI without the icon or DTF message list

**Private Linux x64 build comparison only.** An operator assessing the
[direct compiler](recipient-direct-e2845a6c.md) can omit the original
Burn icon and the 396 installer messages from both acquisition and
compilation. The [observer](../../tools/rust-qa/prototype/msi/wix_edited_cli.py)
uses the 857 original CLI texts, then applies the same seven file changes
as the [larger selection](wix-edited-texts.md). It retains managed
Core.Burn and Dtf.Resources. It needs no Burn stub, installer message
table, merge components, Windows SDK or Visual Studio. The 19 Microsoft
support DLLs from the Windows .NET SDK, the Linux .NET SDK and the
NuGet packages still need separate authorization.

A separate anonymous fetch on December 21 obtained 856 distinct Git
blobs for the 857 original paths. Offline recovery and editing matched
the selection below. The build comparison used a separately verified
copy of the same original selection. Both Python versions matched all 34 files of the earlier
[LLVM-MinGW alternative](wix-mingw-e2845a6c.md), including the newly
compiled native helper. The helper and corrected configuration still
differ from the original product compiler. Do not substitute this
selection in a historical SDK receipt.

## Reproduce the comparison

Use a fresh private Linux x64 directory, Bash, GNU coreutils, tar, xz,
Info-ZIP, Python 3.12 or 3.13 and the LF observer checkout at `195eb3f4` containing
the complete `tools/rust-qa` tree. Provision the following separately.

1. Complete [public Git acquisition](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
   with `profile=cli`. Set `originals` to the absolute path of
   `cli-originals.zip` and `mit` to the separate .NET `LICENSE.TXT`.
   Use [the crate step](wix-edited-texts.md#operator-preparation)
   to set `crate`. Skip the larger WiX profile.
2. Provision [LLVM-MinGW](windows-notebook-e2845a6c.md#reproduce-the-isolated-compile)
   as `llvm_archive`, the [Linux SDK, six reference packages and
   Windows support directory](wix-recipient-e2845a6c.md#repeat-the-offline-checks-on-linux-x64)
   as `dotnet`, `downloads` and `windows_support`. Use absolute paths.
   Keep the [source and tool notices](wix-reference-terms.md).
3. Disconnect the network. From the observer root run the following
   with no original installer, helper, WiX TAR or full SDK selection
   mounted. Use temporary storage with hard links and execution of
   native Linux tools enabled.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
python3 -IB -m unittest discover -s "$m" -p test_wix_edited_cli.py
echo "7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  $llvm_archive" | sha256sum --strict -c -
mkdir "$out/llvm"
tar -xJf "$llvm_archive" --strip-components=1 -C "$out/llvm"
python3 -IB "$m/wix_selected_texts.py" recover cli "$originals" "$mit" "$out/cli.zip"
python3 -IB "$m/wix_edited_cli.py" prepare "$out/cli.zip" "$crate" "$out/cli-edited.zip"
echo "cd8f863825623cec9741dd72d05e551f9c4077e1467f100d0c7be30a4299fd5a  $out/cli-edited.zip" | sha256sum --strict -c -
python3 -IB "$m/wix_edited_cli.py" compare "$out/cli-edited.zip" "$out/llvm" \
  "$downloads" "$dotnet" "$windows_support" > "$out/edited-cli.json"
echo "dd9cdc22526bf95e889d2e2d89779966ca5634ad4903f9fc8b57d976268691bd  $out/edited-cli.json" | sha256sum --strict -c -
```

Expect three tests, 862 original and 863 edited ZIP entries. Preserve
the full MS-RL, OSMFEULA.txt, SimpleJson and Microsoft MIT notices,
dated changes and all 142 native source files. The [native recipe](wix-mingw-e2845a6c.md#what-was-compiled)
adds a compatibility header and builds 23 translation units. Compared
with its earlier native receipt, only the input ZIP and adapted
path2utl.cpp hashes changed. The new receipt hash is
`fc5b7a5faffea9c87a636173ad42274ffe3370aa818b47ce17721d69419d0f34`.
Expect six Clang warnings and one CS1701 warning. The observer retains
no executable. Record the acquisition route and actual permissions.

## Prepare editable .NET 10 sources

Use this route to test modification without the 19 support DLLs,
NuGet packages or any existing WiX executable. It builds the
[12-file .NET 10 alternative](wix-net10-e2845a6c.md#inputs-and-obligations).
It omits extension management. Preserve the upstream terms, original
inputs and all recipes separately. An authorized recipient can prepare
the tree or check an authorized copy before rebuilding.

On Linux x64 use the LF checkout at `195eb3f48435d1b28003a38d021a00258d9ab2ed` with the root
`LICENSE` and entire `tools/rust-qa` tree. Use step 1 above to set
`originals`, `mit` and `crate`. Skip steps 2 and 3. Disconnect and run
the following in Bash from the checkout root with Python 3.12 or 3.13,
GNU coreutils and a private filesystem supporting hard links.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
python3 -IB -m unittest discover -s "$m" -p test_wix_edited_rebuild.py
python3 -IB "$m/wix_selected_texts.py" recover cli "$originals" "$mit" "$area/cli.zip"
python3 -IB "$m/wix_edited_cli.py" prepare "$area/cli.zip" "$crate" "$area/cli-edited.zip"
python3 -IB "$m/wix_edited_rebuild.py" "$area/cli-edited.zip" "$area/sources"
cd "$area"
echo 'df97df5ad6a0990445af79ca26ca8ef07d0f9514aa4e82bef832484f6eaafbff  sources/SHA256SUMS' | sha256sum --strict -c -
(cd sources && test "$(wc -l < SHA256SUMS)" -eq 856 && sha256sum --strict --quiet -c SHA256SUMS)
```

Expect three tests and the two selection hashes from the direct
trial. Both Python versions reproduced identical trees. Compared with
the [earlier editable sources](wix-edit-e2845a6c.md#prepare-private-texts),
seven files changed. Two unused copies for Linux path diagnostics were
omitted. Keep `changes.json` and `notices/windows-sys-MIT.txt` at the
root alongside the WiX terms, build script, project license and recipe.
The SimpleJson notice is under `managed/notices`. Preserve all 143
native texts, including `compat.h`. The original source manifest
also reproduced unchanged with both interpreters.

In `changes.json` check `sourceRevision` against the original WiX
commit. Match `managedChanges` to the original and final paths and
hashes for Program.cs and GenerateDatabaseCommand.cs. The `generated`
list identifies Attributes.cs, SomeVerInfo.cs and the compatibility
header. Apply `changes` before checking `nativeChanges`. The two
hashes for path2utl.cpp refer to different stages. Check the
[helper headers](wix-runtime-e2845a6c.md#check-the-edited-helper-inputs)
separately. For preparation without an existing checkout see the
[public recipe procedure](wix-project-texts.md).

For the receiving side use a fresh directory with only `sources/`
and the two authorized toolchain archives. Verify the manifest against
the value above before running any supplied script. Set
`source_profile=edited` in Bash. Follow [both offline build blocks](wix-edit-e2845a6c.md#rebuild-without-producer-binaries).
Use Python 3.13, Linux x64 and a disconnected guest. Provision the
Linux SDK and LLVM-MinGW separately and retain their licenses and
notices. The isolated test used 521 extracted .NET files. No producer
checkout, installer, crate, Windows library directory or WiX ZIP was
mounted during compilation.

The two build reports matched the original and modified hashes in the
linked instructions. Only `wix.dll` and `wixnative.exe` changed after
the two edits. The managed command printed `IFW managed edit`. The
native marker was checked as data. Each build emitted six native and
twelve managed warnings. In the earlier six-file trial, a second agent in this Cloud used a separate
namespace and the other prepared copy. It reproduced the same original
compiler, then added `--local-word-size` in `Program.cs`. Omitting
`--edit` stopped the build before output. Declaring the edit changed
only `wix.dll`. The original rejected the flag with WIX0118 and exit
code 1. The modified command printed `Local build uses 64 bit pointers`
and exited successfully. Its inventory SHA-256 was
`39ef2b55304b95227485780e7d0f8c585a712f3797dd7dfc7d8f549c03e98f29`.

For the earlier six-file selection only, the private
`IFW-9e3c0d37-editable.zip` contains its source manifest,
reports, test summaries and separate trial log. SHA-256
`7d6e2c0a19aafe14d6dbb6e8ca52da718032c8966e49f6309a0b56008802654f`.
The source manifest lists names and hashes only. Keep the actual
sources and any recipient confirmations separately.

## Outstanding tests

**No Windows execution, independent recipient, installation or product
binding was tested here.** Keep the [local helper comparisons](wix-mingw-e2845a6c.md#compare-the-four-native-commands)
and the [direct binding exercise](recipient-direct-e2845a6c.md) separate.
They use the earlier selection. An actual Windows trial of the edited
variant would require a separately qualified handoff preserving these
changes and notices. No result here establishes historical source
delivery, resolves earlier use of the omitted materials or authorizes
redistribution.
