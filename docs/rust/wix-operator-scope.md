# Build inputs and operator obligations for MSI 0.2.2518

The [x64 and experimental ARM64 products](candidate-6860e960.md) at
`6860e960` have two narrower decisions. The Event Log DLLs need no
Microsoft library to reproduce their output. The private WiX compiler
build selected none of the prebuilt PE, compound-storage or cabinet
files found by the comparison below. **Keep the original build-host
records and withhold distribution approval.**

## Event Log DLL

Both 1,024-byte DLLs were reconstructed on Linux using the [project
message](../../tools/rust-qa/platform-logs/Messages.mc), a 100-byte
resource file created in memory and the pinned Rust linker. Each
whole image matched the original payload and its installed file
digest. This also accounts for the bytes outside the message text.
The [original build](../../tools/rust-qa/platform-logs/build_message_dll.py)
ran the SDK's message and resource compilers. Its sole link input
was `Messages.res`. No Windows SDK or VC library was passed to the
linker. The synthetic resource file is a sufficient input. The original
intermediate resource file was unavailable for comparison.

The construction uses Microsoft's [resource header](https://learn.microsoft.com/en-us/windows/win32/menurc/resourceheader)
with integer [message table type](https://learn.microsoft.com/en-us/windows/win32/menurc/resource-types)
11, name 1 and language 0x409. The 36-byte [table](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-message_resource_data)
has a single [block](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-message_resource_block)
for ID 1 and one Unicode [entry](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-message_resource_entry).
The project supplied the entire template `%1%0`. The control adds
the line ending, terminator and alignment.

**Decision for these DLLs.** Keep the project's `AGPL-3.0-only`
conclusion. No SDK distributable code was identified in either DLL.
The [Windows SDK terms](https://download.microsoft.com/download/0/F/F/0FF2B061-47DD-4F55-89B6-FD1D8C44F14D/sdk_license.rtf)
§2(a)(ii) apply to distribution of Distributable Code. The
[listed library directories](https://learn.microsoft.com/en-us/legal/windows-sdk/redist)
supply no link input here. Do not assign an SDK library obligation
to the DLL merely because the original operator ran the tools.
SDK use under §1 and the agreement actually supplied to the operator
still need [host evidence](wix-host-rights.md#choose-the-agreement-for-the-hosted-jobs).
Keep the [starter and embedded guard](../../tools/rust-qa/prototype/msi/rebuild-imports.md)
separate. Their original links consumed SDK libraries. Preserve the
[program notice, downstream protection and indemnity checks](wix-host-rights.md#before-any-external-transfer)
where applicable. Neither a source reconstruction nor a third-party
font credit satisfies an operator-specific contractual obligation.

## WiX source acquisition

The pinned source TAR contains **4,620 regular files**, including
13 PE images, 18 compound documents and seven cabinets with 34 distinct
digests across these categories. This includes a Windows update test
fixture, two old Candle compilers, a WiX 3.11 library, Burn fixtures
and four Microsoft merge DLLs. The [Symbolizer project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Converters.Symbolizer/WixToolset.Converters.Symbolizer.csproj)
references the WiX 3 library. The [selected projects](../../tools/rust-qa/prototype/msi/wix_source_probe.py)
omit Symbolizer. Check the [two compiler manifests](wix-util-downloads.md#embedded-compiler-notices)
before relying on any grant for copies of the full TAR. The [maintainers](https://docs.firegiant.com/wix/osmf/faq/#do-we-pay-to-keep-using-wix-v3-v4-or-v5)
state that the maintenance fee started with WiX 6.

The offline comparison records the distinct source archive members
requested by the managed, Burn and native selectors. The [product
build](../../tools/rust-qa/prototype/msi/wix_sdk_build.py) selected
1,029 paths, with no match to those 38. Both original 179-file SDK
inventories exclude all 34 digests. The 193-file diagnostic build selected
five additional paths for three merge DLLs and two validation cubes.
The 32-bit ARM merge DLL was unused in both. The check covers whole
files with the indicated signatures. It does not recursively classify
embedded material or observe every action on the build host.

**Decision for the two current tool builds.** Keep the [independent
compilation finding](wix-operator-history.md#source-builds-through-run-91)
under [WiX 6 §4](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L38-L49).
No WiX 6 vendor SDK fee is identified for compiling that tool from
source. Keep the unfiltered source archive, compiler and caches off
recipient media. The workflow downloaded the entire archive. The
selection check cannot grant redistribution rights for those other
assets. Keep the [modified generator and notices](wix-sdk-build.md#private-database-generator)
with the source record. Under [MS-RL §3](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT#L22-L28)
assess actual distribution of covered files separately, including
any WiX code in the MSI. The receipt alone does not distribute
the compiler. [Previous binary access](wix-operator-history.md#private-decision-record),
operator identity, revenue, entitlement and payment remain unverified.

## Repeat both comparisons

Use the repository root on Linux x64, Bash, Python 3.13 and the
[pinned toolchain](codex-cloud.md#prepare-the-environment).
Set `transfer` to the [verified QA ZIP](candidate-6860e960.md#verify-the-transfer)
and `sources` to the already pinned WiX source TAR, SHA-256
`9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30`.
The commands work offline and run no Windows binaries.

<details>
<summary>Check the selected paths, SDK receipts and exact message DLL bytes</summary>

```bash
set -euo pipefail
umask 077
python3.13 -IB - "$transfer" "$sources" <<'PY'
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json, struct, subprocess, sys, tarfile, tempfile
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
sys.path.insert(0, 'tools/rust-qa/prototype/msi')
import wix_sdk_build as sdk

def digest(data):
    return sha256(data).hexdigest()

transfer, archive = map(Path, sys.argv[1:])
assert digest(archive.read_bytes()) == sdk.WIX_SOURCE
kinds = {b'MZ': 'PE', b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1': 'compound', b'MSCF': 'cabinet'}
prebuilt = {}
counts = Counter()
with tarfile.open(archive) as source:
    files = [f for f in source if f.isfile()]
    assert len(files) == len(set(f.name for f in files)) == 4620
    for member in files:
        data = source.extractfile(member).read()
        for magic, kind in kinds.items():
            if data.startswith(magic):
                if kind == 'PE':
                    pos, = struct.unpack_from('<I', data, 60)
                    assert data[pos:pos+4] == b'PE\0\0'
                prebuilt[member.name] = digest(data)
                counts[kind] += 1
assert counts == dict(PE=13, compound=18, cabinet=7)
assert len(set(prebuilt.values())) == 34

selected = set()
extract = tarfile.TarFile.extractfile
def record(tree, item):
    selected.add(item if isinstance(item, str) else item.name)
    return extract(tree, item)

for binder in (True, False):
    selected.clear()
    with patch.object(tarfile.TarFile, 'extractfile', record), tempfile.TemporaryDirectory() as work:
        sdk.stage(archive, Path(work)/'src', Path(work)/'layout', binder=binder)
        sdk.burn.sources(archive)
        sdk.native.sources(archive)
    extras = selected & prebuilt.keys()
    if binder:
        assert len(selected) == 1029 and not extras
    else:
        expected = {'wix-' + sdk.WIX_REVISION + '/' + p for arch in sdk.ARCHES
                    for p in sdk.copied_inputs(arch).values()}
        expected.add('wix-' + sdk.WIX_REVISION + '/src/wix/wixnative/Win32/mergemod.dll')
        assert len(selected) == 1034 and len(extras) == 5 and extras == expected
    print('product' if binder else 'diagnostic', len(selected), digest(('\n'.join(sorted(selected))+'\n').encode()))

def record_header(kind, number, language, data):
    return struct.pack('<IIHHHHIHHII', len(data), 32, 65535, kind, 65535, number,
                       0, 0, language, 0, 0) + data

revision = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'
pins = {k:v for v,k in (s.split() for s in Path('docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
linker = Path('artifacts/rust/toolchain/lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld').resolve()
assert digest(linker.read_bytes()) == '9fe419ad20d121580a5289b36b4c32a1d4ce13cf6c5d113d71d890a1a43cdeba'
dll = 'ImmichFolderWatchMessages.dll'
with ZipFile(transfer) as outer:
    def product(label):
        name = f'{label}-{revision}.zip'
        raw = outer.read('archives/' + name)
        assert digest(raw) == pins[name]
        return ZipFile(BytesIO(raw))
    for arch in ('x64', 'arm64'):
        suffix = 'x64' if arch == 'x64' else 'arm64-experimental'
        with product('private-rust-msi-' + suffix) as pkg, product('windows-payload-' + arch) as payload:
            info = json.loads(pkg.read('sdk.json'))
            sdk.verify_layout(info, True)
            assert info['sourceSha256'] == sdk.WIX_SOURCE
            assert set(prebuilt.values()).isdisjoint(info['package']['files'].values())
            with ZipFile(BytesIO(pkg.read('companion.zip'))) as c:
                inv = json.loads(c.read('inventory.json'))
                assert inv['msiSha256'] == digest(pkg.read('prototype.msi'))
                mc = c.read('project/Messages.mc')
                receipt = json.loads(c.read('project/message-compiler.json'))
                assert receipt == json.loads(payload.read('message-resource/compiler.json'))
            image = payload.read('message-resource/' + dll)
            assert receipt['revision'] == inv['revision'] == revision
            assert digest(image) == inv['installed'][dll]['sha256'] == receipt['dll']['sha256']
        assert digest(mc) == receipt['source']['sha256'] == '98e6addd39ecf7b92874f11df2950f0b398a43f6ec919a7cc41502ce0a256d5e'
        text = (mc.decode().splitlines()[-2] + '\r\n\0\0').encode('utf-16-le')
        block = struct.pack('<4I2H', 1, 1, 1, 16, 4+len(text), 1) + text
        res = record_header(0, 0, 0, b'') + record_header(11, 1, 0x409, block)
        args = ['-flavor', 'link', '/nologo', '/dll', '/noentry', '/nodefaultlib',
                '/machine:' + arch, '/timestamp:0', '/manifest:no', '/out:' + dll, 'Messages.res']
        assert receipt['commands'][-1] == ['rust-lld.exe', *args]
        with tempfile.TemporaryDirectory() as work:
            (Path(work)/'Messages.res').write_bytes(res)
            subprocess.run([linker, *args], cwd=work, check=True, env={'LC_ALL':'C'})
            assert (Path(work)/dll).read_bytes() == image
        print(arch, len(image), digest(image))
PY
```

</details>

The last column is SHA-256 over sorted TAR paths with trailing LF for
each path, then over each DLL respectively. The run produced these rows.

```text
product 1029 f0742d76dd68fc79caa30189314c4ede08b0d75b01181f14ac40c2c48aff9f88
diagnostic 1034 023ae508b2342fc95152a7207a9094a3dbf4f09cd34b2c4f1743345ca0308515
x64 1024 1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54
arm64 1024 6e9ef97d7e2f595d319e0e607472ef5a3d805e401c6a3dd5523f1e10b349f82e
```

[Windows installation, event registration and repair](candidate-6860e960.md#windows-x64)
were not run. No agreement was accepted, no vendor SDK was retrieved
and no operator account was accessed.
