# Inherited notices in MSI 0.2.2518

The [scope check](../../tools/rust-qa/prototype/msi/notice_scope.py) covers
the unchanged copies in the [original products](candidate-6860e960.md).
The decisions below concern reproduction alongside the works. Reuse
of a template for an unrelated work is outside this review. Keep the
[separate decisions on software, credits and excerpts](msi-notice-terms.md).
The same text matches both x64 and experimental ARM64.

## The ring index and its attachments

Use `Apache-2.0 AND ISC` for the original index accompanying ring
0.17.14. The [publisher manifest](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/Cargo.toml#L7-L31)
applies this combination to the package and explicitly includes
the index and its four referenced files. All five are identical to the
publisher's copies. Apache sections 1, 2 and 4 cover documentation source and
its reproduction with the work. Retain the complete Apache terms.
The [ISC grant](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/LICENSE-other-bits)
requires Brian Smith's copyright and permission notice in all copies.
The index distinguishes new code, BoringSSL and once_cell. Keep both
once_cell grants and the [support notices](msi-composites.md#what-to-retain)
with the index. This treatment leaves file-specific grants intact.

The [sixth license](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/Cargo.toml#L151)
is explicitly included in the manifest but absent from the four links.
Both packages retain it. Keep the Apache-2.0 statement with the
[Fiat authors](rw02-combined-notices.md#fiat-authors-for-ring-01714).
Their separate installed file matches the publisher's full text.
The upstream comparison is per file because the original crate
records a dirty checkout.

## LLVM commentary and license transition

Apply `Apache-2.0 WITH LLVM-exception` to LLVM's current project
guidance and keep the two complete license files. The [project license](https://github.com/llvm/llvm-project/blob/8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3/LICENSE.TXT#L1-L235)
includes documentation source in section 1 and permits reproduction
and distribution under sections 2 and 4. The first 235 lines of the
root, Clang and libunwind texts match exactly, including the two
ways of locating third-party terms in the source. Keep that guidance
as supplied. Preserve the [Apache template and any applicable notices](msi-notice-terms.md#complete-standalone-apache-notices)
and respect the [non-endorsement rule](https://github.com/llvm/llvm-project/blob/8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3/llvm/docs/DeveloperPolicy.md#L1254-L1266).

- The two [exceptions](https://github.com/llvm/llvm-project/blob/8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3/llvm/docs/DeveloperPolicy.md#L1222-L1236)
  match lines 208–222 of both files and lines 629–643 of the Rust
  runtime collection after removing only the Markdown indentation
  in the policy. The complete Clang text also matches the end of the
  pxfm notice at byte offset 31,057. The compilation exception applies
  to embedded object code. The notice copies are text files.
- At the [January 2019 transition](https://github.com/llvm/llvm-project/commit/469bdefd448b76c5adcdd67256e9a44fabf7e027)
  both license files acquired the shared guidance. Only the missing
  `h` in the legacy policy URL differs between each transition copy and
  its installed counterpart. Lines 239 onward preserve the prior
  [Clang NCSA text](https://github.com/llvm/llvm-project/blob/f51a96358b759b6df216b98f8dea25835fe0b775/clang/LICENSE.TXT#L4-L43)
  (1,757 bytes) and [libunwind dual offer](https://github.com/llvm/llvm-project/blob/f51a96358b759b6df216b98f8dea25835fe0b775/libunwind/LICENSE.TXT#L4-L76)
  (3,323 bytes). Preserve both legacy notices including disclaimers.
  Both grants cover accompanying documentation. The Clang legacy
  appendix after line 43 was superseded. The new guidance describes
  where third-party terms are recorded.
- Do not infer universal relicensing of pre-transition contributions.
  The [policy](https://github.com/llvm/llvm-project/blob/8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3/llvm/docs/DeveloperPolicy.md#L1324-L1333)
  identifies remaining legacy contributions. Retain both libunwind
  references to `CREDITS.TXT`. A same-directory file at the selected
  revision was unavailable. The [compiler-rt list](windows-rust-std.md#trace-the-compiler-rt-credits)
  cannot supply libunwind author identities.

## DirectX Shader Compiler

Use NCSA for the inherited documentation in [the compiler notice](../../rust/audit/notices/data-resolution.md#directx-shader-compiler).
Preserve the separate Microsoft credit, the Illinois credit, conditions,
warranty disclaimer and non-endorsement clause. Lines 934–1004 match
both [compiler revisions](cargo-data-resolution.md) byte for byte.
Their first 3,281 bytes match all of LLVM's 3.7.0 and 3.8.0 licenses.
Retain the additional 97-byte miniz row in the 3,378-byte copy.
It gives source locations and does not embed those source files.
Replacing the text with the stock LLVM version would lose that row.

These decisions support intact redistribution of the reviewed notices
with the corresponding works. They supply no general right to adapt
third-party templates and no exhaustive grant for the entire archive.
Keep `NOASSERTION` for both ZIPs. No native program was run or distributed.

## Repeat the comparison

Use Linux with Bash, curl, GNU coreutils and Python 3.13. In the
repository root set `archives` to the [verified private transfer](candidate-6860e960.md#verify-the-transfer)
ZIP. Only public source retrieval requires the network. The observer
pins all 20 reference files and verifies both original product receipts.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
d=$(mktemp -d)
url=https://raw.githubusercontent.com/llvm/llvm-project
for row in before:f51a96358b759b6df216b98f8dea25835fe0b775 after:469bdefd448b76c5adcdd67256e9a44fabf7e027 selected:8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3; do
  for component in clang libunwind; do
    curl -fsSL "$url/${row#*:}/$component/LICENSE.TXT" -o "$d/${row%:*}-$component"
  done
done
curl -fsSL "$url/${row#*:}/LICENSE.TXT" -o "$d/root"
curl -fsSL "$url/${row#*:}/llvm/docs/DeveloperPolicy.md" -o "$d/policy"
for tag in llvmorg-3.7.0 llvmorg-3.8.0; do
  curl -fsSL "$url/$tag/llvm/LICENSE.TXT" -o "$d/$tag"
done
url=https://raw.githubusercontent.com/microsoft/DirectXShaderCompiler
for rev in d5d478470d3020a438d3cb810b8d3fe0992e6709 18c9e114f9c314f93e68fbc72ce207d4ed2e65ae; do
  curl -fsSL "$url/$rev/LICENSE.TXT" -o "$d/$rev"
done
url=https://raw.githubusercontent.com/briansmith/ring/2723abbca9e83347d82b056d5b239c6604f786df
for f in Cargo.toml LICENSE LICENSE-BoringSSL LICENSE-other-bits src/polyfill/once_cell/LICENSE-MIT src/polyfill/once_cell/LICENSE-APACHE third_party/fiat/LICENSE; do
  curl -fsSL "$url/$f" -o "$d/${f//\//_}"
done
curl -fsSL https://raw.githubusercontent.com/mit-plv/fiat-crypto/6ccc6638716d4632304baf1adbb5c47c3a12ea6f/AUTHORS -o "$d/fiat"
python3.13 -IB -m unittest discover -s "$m" -p test_notice_scope.py
python3.13 -IB "$m/notice_scope.py" "$archives" "$d" > "$d/notice.json"
echo "fc9ac51a1894c69ad3256a96a6105399618f65195d0e0d42e51991a34825218a  $d/notice.json" | sha256sum --strict -c -
```

All four tests passed and the report reproduced byte for byte.
