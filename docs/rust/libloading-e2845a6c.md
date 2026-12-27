# The two libloading test DLLs at e2845a6c

**Keep both fixtures out of any new source delivery pending clearance.**
The [filtered Windows x64 TAR](windows-filtered-e2845a6c.md) carries
each fixture twice, once in `libloading-0.8.9.crate` and once in
`desktop-vendor.tar`. The base64 filter leaves all four copies intact.
The x64 editor compiler receipt selects `libloading` as a Rust library
with no features. The worker receipt has no such unit. The test DLLs
belong to the dependency's own Windows ordinal tests. The reference
notice ZIP contains the full ISC license and neither DLL. This finding
concerns the **source archive**. No fixture was executed.
The [new private Windows layout](windows-fixtures-e2845a6c.md)
excludes all four DLL copies.

| Under `libloading-0.8.9/tests/` | Bytes | SHA-256 in both copies |
| --- | ---: | --- |
| `nagisa32.dll` | 3,072 | `5c69b2bd9c8a6ad04165c221075fc9fade1dd66ca697399ace528a5a62328e36` |
| `nagisa64.dll` | 2,560 | `e20b95e3036f3289421abd100760874d4f455afd33c3b5b64fec56b191f7d477` |

## Origin and scope of the grant

The [July 2016 commit](https://github.com/nagisa/rust_libloading/commit/2487d27ca855a26257e5e05c99ab651f58660997)
by `nagisa` introduces both DLLs and credits WindowsBunny (`retep998`)
for building them. The [test comments at the packaged revision](https://github.com/nagisa/rust_libloading/blob/f4ec9e702de2d0778bccff8525dc44e4cacac2d1/tests/windows.rs#L6-L24)
confirm this attribution. The Git blob IDs in that commit and the
packaged revision match the local files, `0a6218ade9c051e3ebc34c5ad4a687c44263fb33`
for x86 and `bacaa4b969411958776c0aad5a848114b1b7bf51` for x64.

The [ISC license](https://github.com/nagisa/rust_libloading/blob/f4ec9e702de2d0778bccff8525dc44e4cacac2d1/LICENSE)
also matches both revisions, blob `9137d5607a42844cf2789296ab259304037ee06b`.
It credits Simonas Kazlauskas, 2015, and allows use, copying,
modification and distribution with or without fee provided the
copyright and permission notices appear in all copies. Retain the
complete license including its disclaimer. ISC itself imposes no
source offer. The repository license supports inclusion under ISC.
The build credit does not establish who wrote the original fixture
source or what separate rights the builder supplied. No original DLL
implementation, linker recipe, distinct grant or assignment was
located in the 25 packaged files or the introducing commit.

The PE headers report linker 14.0, an empty ordinary import directory
and no delay imports. The sole named export is `windows` at ordinal 1.
Static inspection shows a function returning the address of the
`bunny` string and a minimal entry point returning success. Both images
also contain the [standard DOS stub message](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#ms-dos-stub-image-only).
No VC runtime import, separate Microsoft redistributable or specific
linked Microsoft CRT object was identified. Neither the stub message
nor the linker version proves the tool edition, entitlement or rights
to a particular code contribution. If Microsoft code is identified,
review the **historical** builder's inputs and terms. The [later
operator review](microsoft-operator-e2845a6c.md#windows-test-files)
cannot establish the rights to these 2016 binaries.

Upstream later [replaced both fixtures](https://github.com/nagisa/rust_libloading/commit/35b6a304e5f6fbda51e08aa294a6270ae3f09a4f)
with a test-time Rust helper and an ordinal definition. That replacement
does not reconstruct the original bytes. For a future filtered
projection, remove the two files from both nested inputs, update the
derived checksums, manifests and reader pins, then verify the source
and product rebuilds. Preserve the original license and record any
test exclusions. If retaining runnable dependency tests, qualify a
source-built replacement separately. Keep [historical access and
source duties](source-duties-e2845a6c.md) open for prior copies. No
projection change, independently reproduced DLL or clearance of those
historical copies is claimed here.

## Repeat the static comparison

Use Bash, Python 3.13, GNU binutils and Git on Linux. Start in the
observer root with the reviewed GUI registry and the private
[filtered TAR](windows-filtered-e2845a6c.md#stage-the-private-input)
at `filtered`. Read entries directly without extracting or loading
either library.

```bash
set -euo pipefail
umask 077
registry=artifacts/rust/gui-registry/5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02/registry
echo "da03ac19aaedfb1b821fef970c82ca291cce92cf0ee58268be81ef6ff894573a  $filtered" | sha256sum --strict -c -
python3.13 -IB - "$filtered" "$registry" <<'PY'
import hashlib, io, json, sys, tarfile, zipfile
from pathlib import Path
reg = Path(sys.argv[2])
name = 'libloading-0.8.9'
src = reg / 'src/reviewed' / name
sha = lambda b: hashlib.sha256(b).hexdigest()
cache = (reg / 'cache/reviewed' / (name + '.crate')).read_bytes()
assert sha(cache) == 'd7c4b02199fee7c5d21a5ae7d8cfa79a6ef5bb2fc834d6e9058e89c825efdc55'
with tarfile.open(sys.argv[1]) as kit:
    read = lambda path: kit.extractfile(path).read()
    assert cache == read('inputs/artifacts/rust/assessment-cache/registry/cache/reviewed/' + name + '.crate')
    with tarfile.open(fileobj=io.BytesIO(cache)) as crate, tarfile.open(fileobj=kit.extractfile('desktop-vendor.tar')) as vendor:
        check = vendor.extractfile(name + '/.cargo-checksum.json').read()
        assert check == (src / '.cargo-checksum.json').read_bytes()
        files = json.loads(check)['files']
        assert len(files) == 25
        for path, digest in files.items():
            raw = crate.extractfile(name + '/' + path).read()
            assert raw == vendor.extractfile(name + '/' + path).read() == (src / path).read_bytes()
            assert sha(raw) == digest
            if path.endswith('.dll'):
                print(path, len(raw), digest)
    with zipfile.ZipFile(io.BytesIO(read('reference/third-party-notices.zip'))) as z:
        assert z.read('crates/' + name + '/LICENSE') == (src / 'LICENSE').read_bytes()
        assert not any(n.lower().endswith('.dll') for n in z.namelist())
    for role in ('desktop', 'worker'):
        units = json.loads(read('reference/' + role + '.json'))['compilerUnits']['units']
        print(role, [u for u in units if u['package'] == 'libloading v0.8.9'])
PY
src="$registry/src/reviewed/libloading-0.8.9"
git hash-object "$src"/tests/nagisa{32,64}.dll "$src/LICENSE"
for file in "$src"/tests/nagisa{32,64}.dll; do
    objdump -p -d "$file"
done
```
