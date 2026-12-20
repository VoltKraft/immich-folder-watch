# Composite notices in the two 6860e960 MSIs

The [installer review](msi-rights-6860e960.md) and its
[document partition](msi-notice-terms.md#complete-documents-in-the-llvm-mingw-archives)
identify 13 composite notices on x64 and 12 on experimental ARM64. The 12 shared
documents match byte for byte. The 54 and 50 respective decisions cover every
byte, including separators. Offsets start at zero and line numbers at one.
The earlier 40 member choices include `cfg_aliases/NOTICES.md` already.

The comparison binds each portable archive to the corresponding MSI inventory,
checks the manifest, compares Cargo members against nine shared source packages
in the x64 kit (including the libm projection), and matches repository files
against Git at the candidate revision. Eleven additional upstream comparisons
support the following decisions for **unaltered copies accompanying the works**.

## What to retain

* `type-map` selects MIT. Its README names `http::Extensions` and credits
  `actix-http::Extensions` for code and tests. Keep Jacob Brown's 2022 grant
  (MIT lines 1–28), the rustc-hash match (29–54) and the Actix grant
  (55–79). The last grant and Apache lines 205–405 match actix-http 3.0.4
  after normalizing CRLF, splitting at separators and trimming outer whitespace.
  The middle MIT block and first Apache block (1–204) match **both
  full rustc-hash 1.1.0 terms** under the same normalization, including
  the blank Apache template. Both installed type-map files are byte
  identical to the [commit that added them](https://github.com/kardeiz/type-map/commit/3142958e23d7022c618d1fea101c844756e5429f).
  Its manifest names version 1 and the [maintainer identifies 1.1.0](https://github.com/kardeiz/type-map/issues/4#issuecomment-1029558159).
  Keep these blocks with the 2015 Rust Project Developers credit, the
  first 466 bytes of that version's `src/lib.rs`. The matching
  `source-notices/5d392ff1ac69a18c9beb41720ecbfd56f7792a1ec4321428e73757d4283f5a61.txt`
  and both full rustc-hash notices are present in each archive.
  This resolves what to retain without inventing a holder for a
  template or claiming type-map 0.5.1 still depends on version 1.
  Also keep both credited http 0.2.8 texts present under http 1.5.0.
  Comparing http requires removing its 2017 credit and restoring
  template fields. A shared permission body alone cannot identify
  the author or prove incorporation of a particular donor version.
* Keep both Crichton and Tokio credits with the MIT and Apache texts for
  atomic-waker. For cfg_aliases keep the MIT notice and accompanying Tectonic
  header, matching the first two upstream lines. Select MIT for all three
  Granit layers and keep all inherited and current notices as expressly required.
* dpi's MIT extract matches libm lines 1–22 and 228–256 exactly. Keep the
  full libm text as well, including contributor terms, Apache alternative,
  musl, CORE-MATH and source credits. The library MIT selection alone cannot
  resolve each individual math source.
* Keep ring's index with the ISC grant, file-specific notices and both
  once_cell alternatives. Its BoringSSL document matches the upstream copy.
  Preserve the Apache terms and both Go and Chromium BSD notices including
  non-endorsement conditions.
* The [MinGW instructions](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/COPYING.MinGW-w64/COPYING.MinGW-w64.txt#L10-L21)
  expressly allow bundling the complete runtime notice, which matches upstream.
  Retain all twelve sections, including the Cephes commentary and Wine notice.
  Neither proves code inclusion or grants independent Cephes code rights.
  See [linked runtime objects](mingw-rights.md). Clang and libunwind also
  match upstream. Retain Apache with LLVM exceptions, third-party guidance,
  historical Illinois terms and the libunwind MIT alternative.
* On x64 keep the [division notice](windows-rust-std.md#accompanying-division-notice)
  with its project introduction, Kutch Apache notice and **both** BSD-2-Clause
  texts for the 2013 source and 2014 article.

Package selections concern the underlying works. These findings do not grant
independent adaptation rights for templates, indexes or commentary. The
archive conclusion stays `NOASSERTION`. No distribution or Windows execution
was performed by this comparison.

## Repeat the comparison

Use Linux, Bash, Git with the candidate commit, Python 3.13, curl, unzip and
GNU coreutils. From the repository root, set `archives` to the verified
[private transfer](candidate-6860e960.md#verify-the-transfer) ZIP or its
extracted archives directory and `evidence` to the
[MSI review](candidate-artifacts.md#wix-database-at-6860e960) ZIP.
Only the public comparisons require network access. The script checks
their hashes before parsing them.

```bash
set -euo pipefail
tmp=$(mktemp -d)
m=tools/rust-qa/prototype/msi
unzip -p "$evidence" reports/composition.json > "$tmp/composition.json"
url=https://raw.githubusercontent.com
mw="$url/mingw-w64/mingw-w64/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875"
curl -fsSL "$mw/COPYING.MinGW-w64/COPYING.MinGW-w64.txt" -o "$tmp/runtime-guidance"
curl -fsSL "$mw/COPYING.MinGW-w64-runtime/COPYING.MinGW-w64-runtime.txt" -o "$tmp/runtime"
for lib in clang libunwind; do
  curl -fsSL "$url/llvm/llvm-project/llvmorg-23.1.8/$lib/LICENSE.TXT" -o "$tmp/$lib"
done
curl -fsSL "$url/google/boringssl/33d1049b1f730d2725bb09b2256fd5fe4c46b17e/LICENSE" -o "$tmp/boring"
curl -fsSL "$url/tectonic-typesetting/tectonic/f2439b936470ad27bdf92882064bc4702ee01899/cfg_support/src/lib.rs" -o "$tmp/tectonic"
tm="$url/kardeiz/type-map/3142958e23d7022c618d1fea101c844756e5429f"
curl -fsSL "$tm/Cargo.toml" -o "$tmp/type-map-manifest"
for name in MIT APACHE; do
  curl -fsSL "$tm/LICENSE-$name" -o "$tmp/type-map-$name"
done
for crate in actix-http-3.0.4 http-0.2.8; do
  curl -fsSL "https://static.crates.io/crates/${crate%-*}/$crate.crate" -o "$tmp/$crate.crate"
done
python3.13 -IB -m unittest discover -s "$m" -p test_composite_rights.py
for run in 1 2; do
  python3.13 -IB "$m/composite_rights.py" "$archives" "$tmp" "$tmp" > "$tmp/$run.json"
done
cmp "$tmp/1.json" "$tmp/2.json"
echo "519dfba2ba52b9b82e6e996fa42b47bf690caa1b822c18cdea4600f5da28dfa1  $tmp/1.json" | sha256sum --strict -c -
```
