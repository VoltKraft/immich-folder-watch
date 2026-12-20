# ring source and object comparison for e2845a6c

The three private source inputs and both [filtered projections](source-duties-e2845a6c.md#stage-the-filtered-inputs-together)
supply the same ring 0.17.14 crate, SHA-256
`a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7`.
The original Perl generators, translators, prefix writer in `build.rs`
and assembly sources accompany all seventeen preassembled COFF files.
Keep the whole crate including these editable inputs, notices and build
logic. No missing generator was identified for the checked objects.

## Which files apply

The [comparison](../../tools/rust-qa/prototype/offline/ring_recipient.py)
checks the [MSI link record](msi-decisions-e2845a6c.md) for both targets
against the crate and recorded credit paths. The Windows worker uses
ring. Neither Windows editor has a ring dependency in its input record.
The build script selects assembly by OS and CPU. The reviewed Windows
selection also applies to the GNU LLVM targets.

| Source family | Regenerated files | Source bytes | Use in this check |
| --- | ---: | ---: | --- |
| x86-64 NASM | 12 | 621,798 | All twelve objects match worker link inputs by original SHA-256 |
| AArch64 win64 | 11 | 393,865 | Experimental worker compiles the corresponding eleven sources |
| x86-64 ELF | 12 | 593,773 | Linux build recipe |
| AArch64 linux64 | 11 | 397,547 | Experimental Linux build recipe |
| x86 win32n | 5 | 43,267 | Crate contents only, outside all four targets |

The check regenerates 51 sources from 26 generators and compares each
byte. It reconstructs the NASM include from seven rename pairs and 155
symbols and passes only that include and each freshly generated source
to the assembler. For all 17 rebuilt objects (497,035 bytes), the sole
allowed differences are the four-byte COFF timestamp, two equal-length
directory prefixes in `.debug$S` and the corresponding 18-byte `.file`
auxiliary record. The original filenames, offsets, remaining symbol and
debug data, code and relocations must all match. The original objects
stay unchanged. Rebuilt file hashes differ before this comparison.
This extends the [earlier section comparison](cargo-math-resolution.md#windows-object-attribution).

## Repeat privately on Debian 13 x64

Use the observer checkout with Bash, Python 3.13, Perl 5.40, dpkg,
util-linux and bubblewrap with the [namespace prerequisites](../../tools/rust-qa/prototype/offline/assembly-regeneration.md#local-check).
First [stage the private source files](source-duties-e2845a6c.md#stage-the-filtered-inputs-together).
Keep `transfer`, `stage` and `offline` from that shell. Set `decisions`
to the absolute path of `IFW-e2845a6c-msi-decisions.zip` and `deb` to
the [reviewed Ubuntu NASM 2.13.03 package](cargo-math-resolution.md#windows-object-attribution).
Keep this legacy comparison tool separate from the product and source
offer. Extract it privately without installing it. The script checks
the assembler digest and runs only the pinned bytes in an isolated
namespace with no network or host directories.

```bash
set -euo pipefail
umask 077
echo "a5890d79ff6df69812d5c9eb80dfd5d2b08211c87c8c2b41addb26f9e593c47e  $deb" | sha256sum --strict -c -
echo "d061e31e801e996e17839865935b28979987acc88db36ae40a474496d6c92ee0  $decisions" | sha256sum --strict -c -
check=$(mktemp -d)
dpkg-deb -x "$deb" "$check/assembler"
export IFW_ASSEMBLY_GUARD=1 IFW_ASSEMBLY_RUNTIME=debian-13
for test in assembly_regeneration_test.py test_ring_recipient.py; do
  python3.13 -IB -m unittest discover -s "$offline" -p "$test"
done
for run in 1 2; do
  python3.13 -IB "$offline/ring_recipient.py" "$transfer" "$stage/sources" \
    "$decisions" "$check/assembler/usr/bin/nasm" > "$check/$run.json"
done
cmp "$check/1.json" "$check/2.json"
sha256sum "$check/1.json"
```

All 14 tests passed with the live namespace controls. The local report
includes runtime hashes. On the checked Debian host its SHA-256 was
`7fb0ebf4a2fb342260bf8ee9a5748d0364eb6ee956788d4fbd2e110c80325a65`.
The [regression controls](../../tools/rust-qa/prototype/offline/test_ring_recipient.py)
reject changed non-path bytes, misplaced debug paths, different worker
objects, an added editor dependency and a substituted assembler.

**Scope still open.** This is a private provenance comparison. It
does not measure final section retention in the Linux programs, rebuild
the application with replacement objects, test Windows or GNOME, or
establish independent recipient access. Preserve the [ring and donor
terms](msi-worker-terms.md#bundled-sqlite-and-ring) and record tool
requirements. The comparison grants no rights to convey the assembler
or other build tools and does not approve any distribution.
