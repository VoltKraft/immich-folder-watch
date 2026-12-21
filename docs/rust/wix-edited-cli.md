# Edited WiX CLI without the icon or DTF message list

**Private Linux x64 build comparison only.** An operator assessing the
[direct compiler](recipient-direct-e2845a6c.md) can omit the original
Burn icon and the 396 installer messages from both acquisition and
compilation. The [observer](../../tools/rust-qa/prototype/msi/wix_edited_cli.py)
uses the 857 original CLI texts, then applies the same six file changes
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
Info-ZIP, Python 3.12 or 3.13 and the LF observer checkout at `331c52a1` containing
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
echo "e42d42ac1b4ebc771a8b12497497de3fd684f426a7267ae396850acda5679ce3  $out/cli-edited.zip" | sha256sum --strict -c -
python3 -IB "$m/wix_edited_cli.py" compare "$out/cli-edited.zip" "$out/llvm" \
  "$downloads" "$dotnet" "$windows_support" > "$out/edited-cli.json"
echo "e4baba0b824b6e76d0c134f6f2009ac7a71101999e1e03158ec977f8983dad96  $out/edited-cli.json" | sha256sum --strict -c -
```

Expect three tests, 862 original and 863 edited ZIP entries. Preserve
the full MS-RL, OSMFEULA.txt, SimpleJson and Microsoft MIT notices,
dated changes and all 142 native source files. The [native recipe](wix-mingw-e2845a6c.md#what-was-compiled)
adds a compatibility header and builds 23 translation units. Compared
with its earlier native receipt, only the input ZIP and adapted
path2utl.cpp hashes changed. The new receipt hash is
`63d00d88f4aa088e4d92519ec73eeb0409648121764da5aded183859e1065bdc`.
Expect six Clang warnings and one CS1701 warning. The observer retains
no executable. Record the acquisition route and actual permissions.

## Outstanding tests

**No Windows execution, independent recipient, installation or product
binding was tested here.** Keep the [local helper comparisons](wix-mingw-e2845a6c.md#compare-the-four-native-commands)
and the [direct binding exercise](recipient-direct-e2845a6c.md) separate.
They use the earlier selection. An actual Windows trial of the edited
variant would require a separately qualified handoff preserving these
changes and notices. No result here establishes historical source
delivery, resolves earlier use of the omitted materials or authorizes
redistribution.
