# Editing and rebuilding the experimental WiX compiler

**An offline Linux x64 build from the edited texts reproduced the
12-file compiler.** The second build changed two source files.
Only `wix.dll` and `wixnative.exe` differed. The managed CLI printed
the requested marker. The Windows executable was checked as data.

The [earlier trial](wix-net10-e2845a6c.md) starts from `cli.zip`.
Its checks intentionally reject different inputs and outputs.
Applying those transformations again to an already adapted source
tree would be incorrect. The new [preparation step](../../tools/rust-qa/prototype/msi/wix_edit_sources.py)
retains the adapted files. The [standalone builder](../../tools/rust-qa/prototype/msi/wix_edit_build.py)
works without a checkout, WiX archive, previous binary, native receipt,
NuGet packages or network. It still needs both toolchains.

## Prepare private texts

Finish the [direct .NET 10 Linux trial](wix-net10-e2845a6c.md#repeat-from-original-inputs).
Keep `area` set to its absolute directory. Return to the same LF
observer checkout. The command below adds two scripts to the
41 project files. Verify those 41 against the original lists first.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
(cd "$m" && sha256sum --strict -c -) <<'SUMS'
cd4ca42ac4715ec1fe70cd4d787fe968f43a972fb5068a16b23416dce71ca706  wix_edit_build.py
2eeab06f61cc490dbb8a925ac05d143e78d96a3ba474a65bc55af54677364886  wix_edit_sources.py
SUMS
cp "$m"/wix_edit_{build,sources}.py "$area/project/$m/"
cd "$area"
python3.13 -IB "project/$m/wix_edit_sources.py" managed.zip native sources
```

Expect manifest SHA-256
`242f8d7ffbc49e8048455aaf4bfba4c28028f5c8e3d6b14123710f61ca4547b3`.
The 856 entries comprise the 710 managed selection texts including
notices, 143 native files, `build.py`, `recipe.json` and `build.LICENSE`.
The two WiX license files common to both selections are retained once
at the root. The native manifest covers 75 C++ files, 66 headers and
two project files, including unmodified inputs. Its SHA-256 before
adding the `native/` prefix is
`1126bacca2bd42524715b7e1b188b83b0b3018f69088cc55fb42db57a244f485`.

## Rebuild without producer binaries

Use a new private Linux x64 directory. The only inputs here are the
verified `sources/` tree, the [LLVM-MinGW archive](wix-upstream-e2845a6c.md#prepare-on-linux-x64)
as `llvm.tar.xz` and the [Linux .NET SDK](wix-net10-e2845a6c.md#repeat-from-original-inputs)
as `dotnet.tar.gz` from authorized sources. Use Bash, GNU tar, sed,
diffutils, coreutils, xz, gzip, Python 3.13, Bubblewrap with user
namespaces, a merged `/usr` layout as on Debian 13, at least 2 GiB
free and a private temporary home. Disconnect before building.
Use new extraction directories and keep all outputs separate.

```bash
set -euo pipefail
umask 077
echo '7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  llvm.tar.xz' | sha256sum --strict -c -
echo '51c8b999af9e8dd9998c9edc5944e19a90788862068acd38694e098889054ce8c23d4f0c5cccfa16bf187d044562359e5ee69a9f8ad0bbe913ba90311fbce25b  dotnet.tar.gz' | sha512sum --strict -c -
mkdir llvm dotnet
tar -xJf llvm.tar.xz --strip-components=1 -C llvm
tar -xzf dotnet.tar.gz -C dotnet \
  ./dotnet ./LICENSE.txt ./ThirdPartyNotices.txt ./host/fxr/10.0.12/ \
  ./shared/Microsoft.NETCore.App/10.0.12/ ./sdk/10.0.401/Roslyn/bincore/ \
  ./packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/
```

Compare the first build to the original, then exercise two local
edits in a copy. The native command changes a diagnostic string.
The managed command adds a local flag that exits before normal setup.
For the original tree leave `source_profile` unset. Only for the
[separately prepared variant](wix-edited-cli.md#prepare-editable-net-10-sources)
set `source_profile=edited`. Both trees have 856 entries.
Review the changes before running the new managed program.

```bash
set -euo pipefail
umask 077
case "${source_profile:-original}" in
  original) manifest=242f8d7ffbc49e8048455aaf4bfba4c28028f5c8e3d6b14123710f61ca4547b3 ;;
  edited) manifest=a21d96b8cdddd2e84b00139780fb707fffd192f729e0284e04b7ef7b11665d03 ;;
  *) exit 2 ;;
esac
echo "$manifest  sources/SHA256SUMS" | sha256sum --strict -c -
(cd sources && sha256sum --quiet --strict -c SHA256SUMS)
mkdir original changed
cp -r sources modified
cs=managed/wix/wix/Program.cs
cpp=native/wixnative/wixnative.cpp
sed -i '/^            if (!RuntimeInformation.IsOSPlatform/i\            if (args.Length == 1 \&\& args[0] == "--ifw-source-check") { Console.WriteLine("IFW managed edit"); return 0; }' "modified/$cs"
sed -i 's/"Must specify a command"/"IFW native edit"/' "modified/$cpp"
isolate=(bwrap --unshare-all --clearenv --die-with-parent --new-session
  --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache --symlink usr/bin /bin
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev
  --tmpfs /tmp --tmpfs /home --ro-bind "$PWD/dotnet" /dotnet --setenv HOME /tmp
  --setenv PATH /usr/bin:/bin --setenv LANG C.UTF-8 --setenv DOTNET_ROOT /dotnet
  --setenv DOTNET_PROCESSOR_COUNT 2 --setenv DOTNET_CLI_TELEMETRY_OPTOUT 1 --chdir /tmp)
rebuild_wix() {
  "${isolate[@]}" --ro-bind "$PWD/$1" /src --ro-bind "$PWD/llvm" /llvm --bind "$PWD/$2" /out \
    -- python3.13 -IB /src/build.py /llvm /dotnet /out/cli "${@:3}" >"$2.json" 2>"$2.log"
}
rebuild_wix sources original
rebuild_wix modified changed --edit "$cs" --edit "$cpp"
sha256sum --strict -c - <<'SUMS'
a4f17fee83d6175b36584462bc63738ae7b3d0cc2824e072254252bb3d08249f  original.json
b01218ab21cc44e8b09c5e824290ff91697c0885e983eadf617a932d7ee78ab4  changed.json
SUMS
python3.13 -IB - <<'PY'
from pathlib import Path
import hashlib, json
def read(name):
    files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(name, 'cli').iterdir()}
    assert files == json.loads(Path(name + '.json').read_bytes())['cliFiles']
    return files
a, b = read('original'), read('changed')
assert {k for k in a if a[k] != b[k]} == {'wix.dll', 'wixnative.exe'}
for name, expected, absent in [('original', b'Must specify a command', b'IFW native edit'),
                               ('changed', b'IFW native edit', b'Must specify a command')]:
    raw = Path(name, 'cli/wixnative.exe').read_bytes()
    assert raw.count(expected) == 1 and absent not in raw
print('Both layouts and native strings verified')
PY
"${isolate[@]}" --ro-bind "$PWD/changed/cli" /cli \
  -- /dotnet/dotnet /cli/wix.dll --ifw-source-check > response.txt
printf 'IFW managed edit\n' | cmp - response.txt
```

The original inventory hash starts with `09d81090`, the modified
one with `c7316da4`. Each report includes all twelve SHA-256 values
and the paths and hashes of any declared changes. Keep the logs.
Six native and twelve managed warnings remain per build. The native
marker comparison checks embedded strings only. Expect exactly
`IFW managed edit` on the final managed call.

The recipe builds 23 native units and ten managed projects in order.
It uses the original Windows path handling. Only the original tree
retains two separate Linux diagnostic copies. Neither build compiles
those copies. Use `--edit` once per changed C#, C++ or header path. This
control compares an existing set of files. It does not test adding a
project, changing the build logic or using every optional input.
Keep the original manifest and independently verify it before changing
sources. A local manifest cannot authenticate itself.

## Separate recipient trial

On December 21, 2026, another agent in this Cloud verified all
856 manifest entries and both toolchain archives. It used a local
copy of the source tree in separate offline namespaces. The original
report matched the digest above. The agent then added its own
`--recipient-runtime` flag to `Program.cs`. The build refused the
undeclared edit before producing output. With the edit listed,
only `wix.dll` changed. The new inventory digest was
`74018296427a4bff476cac17444eff46c341c8aef1843d22daf6b1329ade6073`.

The original command returned WIX0118 and exit code 1 for that
flag. The modified command printed `Recipient runtime .NET 10.0.12 (X64)`
and exited successfully. Both displayed version `6.0.2-ifw-test+b3f34039`
and warned about the unsupported Linux host. This trial checked local
modification. The earlier [anonymous retrieval](wix-net10-e2845a6c.md#anonymous-rehearsal)
covered the 41 original files, excluding these two new scripts.

## Scope of the source evidence

- Keep `LICENSE.TXT` for WiX, the SimpleJson notice, upstream
  attributions and `OSMFEULA.txt` for reference. The project build
  script has its own AGPL-3.0-only text in `build.LICENSE`. Retain
  exact inputs, changes and the recipe for each build. Review the
  [third-party runtime sources](wix-runtime-e2845a6c.md) separately.
  Neither toolchain nor its full notices are part of `sources/`.
- The [original product](wix-operator-e2845a6c.md#two-different-source-obligations)
  used a different compiler. This exercise covers the 12-file
  alternative only. Keep the actual generator changes and product
  build and installation scripts with their own sources. It does
  not establish [access during past transfers](source-duties-e2845a6c.md#who-could-obtain-a-copy),
  operator entitlements or permission to distribute the prepared tree.
- **Not performed** were an external recipient's acquisition,
  product modification, rebuild and reinstallation. Use the
  [recipient checklist](wix-upstream-e2845a6c.md#evidence-still-needed)
  and [local Windows controls](wix-net10-e2845a6c.md#windows-x64-still-required)
  with the original verified inputs. Keep these modified compiler
  binaries outside all package builds and native acceptance runs.
