# WebAssembly files in the e2845a6c Windows source inputs

The four files belong to `wit-bindgen 0.57.1` in the desktop lock.
Both the registry crate and `desktop-vendor.tar` include them in the
[filtered Windows source set](source-duties-e2845a6c.md#stage-the-filtered-inputs-together).
The crate SHA-256 is `1ebf944e87a7c253233ad6766e082e3cd714b5d03812acc24c318f549614536e`.
The applicable [getrandom 0.3.4](https://docs.rs/crate/getrandom/0.3.4/source/Cargo.toml)
edge to `wasip2` requires wasm32, WASI and environment p2. That package
depends on `wit-bindgen`. The wit-bindgen build script returns before linking the
archive outside the wasm family.

Neither package appears in the actual Windows compiler units or the
[MSI program input records](msi-decisions-e2845a6c.md) for either target.

| Program | Compiler units | Program inputs |
| --- | ---: | ---: |
| x64 editor | 162 | 142 |
| x64 worker | 168 | 148 |
| Experimental ARM64 editor | 162 | 142 |
| Experimental ARM64 worker | 171 | 150 |

The [additional Windows layout](windows-fixtures-e2845a6c.md)
removes both copies of each file. The original source archive still
needs a separate transfer decision.
These files provide no identified dependency of the Windows programs.

## Source and notices

- The crate declares `Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT`.
  Preserve all three supplied texts. The README identifies the LLVM
  exception option. Retain the package and attribution records.
- `src/rt/libwit_bindgen_cabi.a` (858 bytes) contains exactly the two
  supplied WebAssembly objects, `wit_bindgen_cabi_realloc.o` (251 bytes)
  and `wit_bindgen_cabi_wasip3.o` (260 bytes). Both C inputs and the
  generated Rust shim are present. Substituting the script name and
  `cabi_realloc_wit_bindgen_0_57_1` into the upstream
  [generator](https://github.com/bytecodealliance/wit-bindgen/blob/2e00369a643c0c8048b8636401e36b0cbf2dfb05/ci/rebuild-libwit-bindgen-cabi.sh)
  reproduces all three source files exactly. Keep that script and
  [version reader](https://github.com/bytecodealliance/wit-bindgen/blob/2e00369a643c0c8048b8636401e36b0cbf2dfb05/ci/print-current-version.sh)
  with the upstream root manifest if retaining the regeneration recipe.
  They are outside the crate. [Upstream CI](https://github.com/bytecodealliance/wit-bindgen/blob/2e00369a643c0c8048b8636401e36b0cbf2dfb05/.github/actions/install-wasi-sdk/action.yml)
  uses WASI SDK 30.0. The script calls Clang with `-O -c -mcpu=mvp -fPIC`,
  strips the producers section with wasm-tools and archives with llvm-ar.
- `wasi-cli@0.2.0.wasm` (25,587 bytes) matches the upstream example at
  the crate commit. Only two examples under `cfg(docsrs)` reference it.
  The component has 13 top-level type/export pairs and two custom sections,
  package documentation and producer `wit-component 0.200.0`. There is
  no embedded core module. The [WASI CLI v0.2.0 tree](https://github.com/WebAssembly/wasi-cli/tree/6ae82617096e83e6606047736e84ac397b788631/wit)
  supplies 29 editable WIT files including the dependencies. Use this
  snapshot instead of resolving the historical moving dependency URLs.
- The CLI snapshot contains no standalone license. Preserve the
  [WASI v0.2.0 specification notice](https://github.com/WebAssembly/WASI/blob/v0.2.0/LICENSE.md)
  and review the [CLI notice](https://github.com/WebAssembly/wasi-cli/blob/main/LICENSE.md)
  separately. Under [W3C CLA §§2.1–2.2](https://www.w3.org/community/about/agreements/cla/)
  derivative works must at least attribute the specification by name
  and version. Include **WebAssembly System Interface (WASI) 0.2.0**,
  CLI, Clocks, Filesystem, I/O, Random and Sockets 0.2.0, with the
  contributors' notice. Confirm coverage of the historical inputs before
  supplying the example. The Rust package declaration alone cannot
  establish that scope.

## Repeat the static checks

From the observer checkout with Bash, Python 3.13 and GNU binutils,
use the verified private QA ZIP as `transfer`, the verified MSI decisions
ZIP as `decisions` and the staged source directory as `sources`. Supply absolute paths. Keep
the output private. No Windows, WebAssembly or downloaded script runs.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
cd "$area"
name=wit-bindgen-0.57.1
tar -xOf "$sources/filtered.tar" "inputs/artifacts/rust/assessment-cache/registry/cache/reviewed/$name.crate" > input.crate
echo '1ebf944e87a7c253233ad6766e082e3cd714b5d03812acc24c318f549614536e  input.crate' | sha256sum --strict -c -
tar -xzf input.crate
for f in src/rt/{libwit_bindgen_cabi.a,wit_bindgen_cabi_realloc.o,wit_bindgen_cabi_wasip3.o} wasi-cli@0.2.0.wasm; do
  tar -xOf "$sources/filtered.tar" desktop-vendor.tar | tar -xOf - "$name/$f" | cmp - "$name/$f"
done
rt="$name/src/rt"
ar t "$rt/libwit_bindgen_cabi.a"
for obj in "$rt"/*.o; do ar p "$rt/libwit_bindgen_cabi.a" "${obj##*/}" | cmp - "$obj"; done
python3.13 -IB - "$transfer" "$decisions" <<'PY'
from zipfile import ZipFile
import json, sys
with ZipFile(sys.argv[1]) as qa, ZipFile(sys.argv[2]) as evidence:
    review = json.loads(evidence.read('link/review.json'))
    rev = review['revision']
    assert rev == 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
    for arch in ('x64', 'arm64'):
        records = review['targets'][arch]['programs']
        with qa.open(f'archives/windows-compiler-{arch}-{rev}.zip') as src, ZipFile(src) as z:
            for file, suffix in [('desktop/compiler.json', ''), ('worker/build.json', '-worker')]:
                units = json.loads(z.read('prototype-' + file))['compilerUnits']['units']
                inputs = records['immich-folder-watch' + suffix + '.exe']['inputs']
                packages = [u['package'] for u in units] + list(inputs)
                assert not {'wit-bindgen', 'wasip2'} & {p.split()[0] for p in packages}
                print(arch, file, len(units), len(inputs))
PY
```

For source acquisition use the following public, read-only snapshot
in a separate preparation area.

```bash
base=https://raw.githubusercontent.com/bytecodealliance/wit-bindgen/2e00369a643c0c8048b8636401e36b0cbf2dfb05
curl -fsSL "$base/ci/rebuild-libwit-bindgen-cabi.sh" -o generator.txt
echo 'bea1512fa68f928cc63d574af4562b02b54e65beab6ba6776944ccf95c60a688  generator.txt' | sha256sum --strict -c -
curl -fsSL "$base/ci/print-current-version.sh" -o version.txt
echo '98577ac55fe7839dbf5bf183b132ad1fbea53bfc114fcd4129f8a026e27af99e  version.txt' | sha256sum --strict -c -
curl -fsSL https://codeload.github.com/WebAssembly/wasi-cli/tar.gz/refs/tags/v0.2.0 -o cli.tar.gz
echo 'c35931d345381ffaf051329235083f8cec63b9421f120d49fc82d30d8870cb0e  cli.tar.gz' | sha256sum --strict -c -
tar -tzf cli.tar.gz | grep -c '\.wit$'
```

The snapshot and generator sources were inspected. **Not run** were
the WASI toolchain, object rebuild and exact WIT re-encoding. An
alternative is a separately reviewed source projection omitting this
unused target chain, followed by new offline resolution and rebuild
checks. The candidate archives remain unchanged.
