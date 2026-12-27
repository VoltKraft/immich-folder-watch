#!/usr/bin/env bash
# Offline Linux x64. Inputs are mounted read-only, output is private scratch space.
set -euo pipefail
umask 077
export HOME=/tmp DOTNET_ROOT=/sdk DOTNET_CLI_TELEMETRY_OPTOUT=1 LC_ALL=C.UTF-8 PATH=/sdk:/usr/bin:/bin
sdk=/sdk/sdk/10.0.401
cd /work
python3 -IB - <<'PYTHON'
from pathlib import Path
import sys
sys.path.insert(0, '/recipe')
from wix3_sources import check_directory, SOURCES, COMPARISON
check_directory(Path('/src'), SOURCES)
if Path('/comparison').exists():
    check_directory(Path('/comparison'), COMPARISON)
PYTHON
cp "$sdk"/{System.CodeDom,System.Reflection.MetadataLoadContext}.dll .
cp /src/src/tools/wix/{Data/messages.xml,Xsd/wix.xsd} .
echo '[assembly:System.Reflection.AssemblyVersion("3.0.0.0")]' > version.cs
compiler=(dotnet "$sdk/Roslyn/bincore/csc.dll" -nologo -nostdlib -noconfig -deterministic -optimize)
refs=()
for f in /sdk/packs/Microsoft.NETCore.App.Ref/*/ref/net10.0/*.dll; do refs+=("-r:$f"); done
for gen in MsgGen XsdGen FlattenXml compare; do
  args=()
  if [[ $gen = MsgGen ]]; then
    args+=('-resource:/src/tools/src/MsgGen/Xsd/messages.xsd,Microsoft.Tools.MsgGen.Xsd.messages.xsd')
  fi
  if [[ $gen = compare ]]; then
    args+=(-r:System.Reflection.MetadataLoadContext.dll /recipe/wix3_compare.cs)
  else
    args+=(-r:System.CodeDom.dll /src/tools/src/"$gen"/*.cs /src/src/common/WixDistribution.cs version.cs)
  fi
  "${compiler[@]}" -target:exe -out:"$gen.dll" "${refs[@]}" "${args[@]}"
  echo '{"runtimeOptions":{"tfm":"net10.0","framework":{"name":"Microsoft.NETCore.App","version":"10.0.0"}}}' > "$gen.runtimeconfig.json"
done
ns=Microsoft.Tools.WindowsInstallerXml
dotnet MsgGen.dll -nologo messages.xml messages.cs "$ns.Data.messages.resources"
dotnet XsdGen.dll wix.xsd wix.cs "$ns.Serialize"
sha256sum messages.cs wix.cs
src=/src/src/tools/wix
resources=("-resource:$ns.Data.messages.resources,$ns.Data.messages.resources")
for f in "$src"/Data/{actions,tables}.xml "$src"/Xsd/*.xsd; do
  dir=$(basename "$(dirname "$f")")
  logical="$ns.$dir.$(basename "$f")"
  dotnet FlattenXml.dll -nologo "..$f" "./$logical"
  resources+=("-resource:$logical,$logical")
done
for f in "$src"/*.resx; do
  logical="$ns.$(basename "$f" .resx).resources"
  dotnet compare.dll resx "$f" "$logical"
  resources+=("-resource:$logical,$logical")
done
# The v3.5 assemblies use the CLR 2 resource reader. Keep the serialized payload unchanged.
python3 -IB - <<'PYTHON'
from pathlib import Path
for path in Path.cwd().glob('*.resources'):
    data = path.read_bytes()
    field = b'System.Resources.ResourceReader, mscorlib, Version='
    start = data.index(field) + len(field)
    if start != 64 or data[start:start + 7] != b'4.0.0.0':
        raise ValueError((start, data[:130]))
    path.write_bytes(data[:start] + b'2' + data[start+1:])
PYTHON
framework=()
for ref in mscorlib System System.Xml System.Configuration; do framework+=("-r:/mono/$ref.dll"); done
common=(version.cs /src/src/common/WixDistribution.cs)
mkdir output
dtf=()
for lib in Resources WindowsInstaller; do
  target="output/Microsoft.Deployment.$lib.dll"
  "${compiler[@]}" -target:library -refonly -out:"$target" "${framework[@]}" "${common[@]}" \
    /src/src/DTF/Libraries/"$lib"/*.cs
  dtf+=("-r:$target")
done
shopt -s globstar
"${compiler[@]}" -target:library -unsafe -out:output/wix.dll "${framework[@]}" "${dtf[@]}" \
  -r:/mono/System.Core.dll -r:/mono/System.Data.dll -r:/mono/System.Windows.Forms.dll \
  "${common[@]}" "${resources[@]}" "$src"/**/*.cs wix.cs messages.cs
sha256sum output/*.dll
dotnet compare.dll /work/output /mono > rebuilt.txt
cat rebuilt.txt
echo "38d23f267682ad4db8ef86a2c30e84e48d63a4a1143ec4b646b9dc55620ad3f9  rebuilt.txt" | sha256sum --strict -c -
if [[ -d /comparison ]]; then
  dotnet compare.dll /comparison /mono > original.txt
  cmp original.txt rebuilt.txt
  echo 'Original metadata and resources matched'
fi
