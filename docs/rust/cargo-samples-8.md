# Replacement samples in the private Rust kits

The [projection](../../tools/rust-qa/kit_samples.py) changes two
inputs from the [earlier sample review](cargo-data-17.md).
The selections below apply only to the derived archives in the
[kit inventory](../../tools/rust-qa/kit-sources.json). The original
archives and earlier editors still need the original rights review.
Keep the [supplementary grants](../../rust/audit/notices/samples-8.md),
the primary notices and the [change record](../../rust/audit/notices/reduced-sources.md)
together. The application and project additions retain their own terms.
These checks do not authorize distribution.

| Derived input | Retained third-party terms | Derived archive SHA-256 |
| --- | --- | --- |
| egui-wgpu 0.37.0 | MIT | `a1377083903719a01aabeb8037ab9d74510e6a9d54ba69418edd12c17d246ab4` |
| read-fonts 0.41.0 | MIT AND BSD-3-Clause AND FTL AND LicenseRef-W3C-2023 | `a594ff67c788bb8a16844f5de166a15f48f958e41a94d0599e318ccb87395525` |

## egui-wgpu

The Git revision `7c0b4040` in the archive was unavailable. All seven
files in `src` matched the [release sources](https://github.com/emilk/egui/tree/841a328ba2dd8f6996beb7189ebb7fc00e668a2a/crates/egui-wgpu/src)
byte for byte. The release [MIT text](https://github.com/emilk/egui/blob/841a328ba2dd8f6996beb7189ebb7fc00e668a2a/LICENSE-MIT)
matches [egui-MIT](../../rust/audit/notices/egui-MIT). The crate declares
MIT OR Apache-2.0. The earlier [Shadertoy attribution](cargo-data-17.md#six-remaining-sources)
remains unresolved for the original shader.

The replacement removes both cited WGSL functions and their comments.
Both fragment entry points use a new offset function based on
[Alan Wolfe's Python calculation](https://github.com/Atrix256/IGNLDS/blob/a9f3ab9b5f4edfd0e3e186f1192dca747e7ef3bc/main.py#L33)
and its [MIT grant](https://github.com/Atrix256/IGNLDS/blob/a9f3ab9b5f4edfd0e3e186f1192dca747e7ef3bc/LICENSE).
It computes two fractional parts using fragment centers and applies a
signed offset of at most 0.475 of one 8-bit step to gamma RGB. The
existing enable flag, alpha and conversion to linear RGB are unchanged.

The complete WGSL changes from 7,543 bytes to 7,238 bytes. With Naga
30.0.2 on Linux x64 both modules parsed and validated, including both
fragment paths. The raw SPIR-V differs. After `spirv-opt -O --compact-ids`
with SPIRV-Tools 2025.1 the complete modules matched byte for byte,
SHA-256 `ad07a77c8b3da7cbc670803248ba4befbaf5204abfd633c98a13dd393ca7167d`.
Both raw and optimized binaries passed Vulkan 1.0 validation. This is
one compiler comparison. GPU output, Windows shader compilation and
performance remain untested here.

## read-fonts

All 197 files remain. Twelve differ. Six test modules now exercise
replacement samples. The other edits paraphrase short specification
quotations in comments, including two in the kerning parser. Executable
library code remains unchanged. Unlike the [earlier module removal](cargo-data-17.md#isolated-read-fonts-trial),
the projection retains all 60 tests in those modules.

- `aat`, `feat` and `ltag` use new ranges, lookup values, transitions,
  flags, feature records and variable-length tags. The two related
  AAT lookup tables sharing glyph IDs were changed too.
- `kern` uses generated class matrices with gaps, repeated classes,
  positive, negative and zero adjustments. It checks 144 pairs across
  two subtables. The [HarfRuzz test font](https://github.com/harfbuzz/harfruzz/blob/b3704a4b51ec045a1acf531a3c4600db4aa55446/tests/fonts/in-house/e39391c77a6321c2ac7a2d644de0396470cd4bfe.ttf)
  identifies Jellee Roman, Alfredo Marco Pradil, 2016, with a reserved
  font name and SIL Open Font License in name records 13 and 14.
  The 1,302-byte table matched in full. Its kerning bytes and
  expected pairs are omitted.
- The [Noto Serif font](https://github.com/notofonts/noto-fonts/blob/88da0baa7d1054eca186edb439c97449bfe7b8dd/hinted/ttf/NotoSerif/NotoSerif-Regular.ttf)
  matches all 128 bytes of the `Rturnedsmall` program at glyph 1272. The decoder
  test uses a synthetic branch with three variable pushes of lengths
  35, 41 and 31. It tests decoding and assembly formatting only.
- The Type 1 tests still reference upstream's external PFA and PFB
  fixtures. Neither font is in the kit. Synthetic hex data replaces
  encoded samples. The first 16 bytes for the decryption test now come
  from the external PFA. Two dictionary prefixes, five subroutines,
  nine charstring prefixes and eight SVG prefixes are checked by
  length and FNV-1a 64-bit checksum. This loses the collision-free
  guarantee of literal comparison. Factual font identifiers, metrics
  and parser assertions remain.

### Retained sources

- The [March 2022 import](https://github.com/googlefonts/fontations/blob/a06e47e5dde19447451fc5a0885a3691da40a8c4/font-tables/src/tables/glyf.rs#L397)
  cites a floating 677-line ttf-parser file. The contemporaneous
  [0.15.0 source](https://github.com/harfbuzz/ttf-parser/blob/396e9fcf678cf2b67c94cab27505f4d04ccb6d6c/src/tables/glyf.rs)
  has 677 lines and shares 12 distinct trimmed lines longer than 27
  characters in `resolve_coords_len` with both the import and this
  archive. Versions 0.15.0 through 0.15.2 and 0.16.0 have identical
  source and MIT license bytes. The exact download is unknown.
- The [fontTools kerning](https://github.com/fonttools/fonttools/blob/729b3d2960efd3/Tests/ttLib/tables/_k_e_r_n_test.py)
  and [variation references](https://github.com/fonttools/fonttools/blob/c30a6355ffdf7f09d31e7719975b4b59bac410af/Tests/ttLib/tables/TupleVariation_test.py)
  have the [same MIT text](cargo-data-resolution.md) as the earlier
  variation reference. The [IFT decoder](https://w3c.github.io/IFT/Overview.html#sparse-bit-set-decoding)
  links the 2023 W3C Software and Document License. The edition checked
  carries a 2026 copyright notice. Its license link and the explicit
  2023 URL returned identical pages.
- Preserve the [Adobe glyph list and FreeType generator](cargo-data-followup.md#fonts-and-shaping)
  terms. The 26 distinct FreeType file and revision pairs cited under
  `src` plus the generator yielded 27 headers across seven revisions.
  The shortened revision resolves to [7ab541a2](https://github.com/freetype/freetype/commit/7ab541a28be55256eaa17fd45a285d12143617be).
  The floating `cfftoken.h` reference was checked at [696b5265](https://github.com/freetype/freetype/blob/696b5265ec9a5c8015d5def6ad46b6472446b76a/src/cff/cfftoken.h).
  Preserve both FTL.TXT variants. The six Adobe headers covering five
  files share the additional patent grant and litigation condition.
  The credits retain each date and the shared terms. Keep these
  conditions in the separate distribution compatibility review.

## Replay on Linux x64

Use the original reviewed registry, a matching private desktop debug
build with one set of Rust 1.100.0 dependencies, SPIRV-Tools 2025.1 on
PATH and three upstream test files. From the repository root set
`registry` to the directory containing the two original `.crate` files.
The [test](../../tools/rust-qa/kit_samples_test.py) verifies the archive
and fixture digests before using them. To stage the three fixture files
in a new private directory and replay the checks, run the following.

```sh
set -eu
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
build="$PWD/artifacts/rust/codex-cloud/desktop/debug/build"
fixtures=$(mktemp -d)
base=https://raw.githubusercontent.com/googlefonts/fontations/cd4aaef57887dd1d8a5875e38c406843e66c9cab/font-test-data
for file in src/bebuffer.rs test_data/type1/notoserif-regular.subset.pfa test_data/type1/notoserif-regular.subset.pfb
do
  curl -fsSL --create-dirs "$base/$file" -o "$fixtures/$file"
done
python3 -B tools/rust-qa/kit_samples_test.py "$registry" "$build" "$fixtures"
```

Cloud replay passed. Changed input files were rejected. In temporary
copies, `rustc --test` with `std` and `agl` ran all 60 selected tests on
both trees with the same passing test names. The harness disables
unrelated test modules and supplies only the needed parts of the
upstream test-data crate. An unused command counter warning is expected.
A separate optimized Linux x64 build compared all 18 archive members
with GNU ar. All 16 ELF objects and `lib.rmeta-link` matched byte for
byte. Only `lib.rmeta` changed. The test re-used one private source
path, replacing all files before the second compile. During a concurrent
debug rebuild the older dependency archives could no longer resolve
`bytemuck_derive`. The comparison therefore used a fresh private build
of bytemuck 1.25.2 and font-types 0.12.7 with the desktop features for
both inputs. To compare with one consistent desktop build, unpack
each input in turn to the same empty `members` directory in scratch.
Use the same absolute `build` as above and save each result separately.

```bash
libs=()
for dir in "$build"/*/*/out; do libs+=("-Ldependency=$dir"); done
for dep in bytemuck font-types once_cell; do
  matches=("$build/$dep"/*/out/lib*.rlib)
  test "${#matches[@]}" -eq 1 || exit 1
  libs+=(--extern "${dep//-/_}=${matches[0]}")
done
rustc --edition=2021 --crate-name read_fonts --crate-type=rlib -O \
  -Ccodegen-units=16 --cfg 'feature="std"' --cfg 'feature="agl"' \
  "${libs[@]}" members/src/lib.rs
ar t libread_fonts.rlib | while read -r part; do
  printf '%s ' "$part"
  ar p libread_fonts.rlib "$part" | sha256sum
done
```

This checks library objects only. The full upstream test suite, linked
release binary comparison and native desktop checks were not run here.

## Local checks still required

Use freshly rebuilt x64 packages and verified matching receipts in
isolated profiles with synthetic media. Never use `56a25007`. Check
that each editor contains the 7,238-byte projected shader once and
no original helper. Inspect gradients and flat fills at normal and
high scaling and compare colored text, alpha edges and font rendering.

On Fedora with the private GNOME Wayland and Mesa setup, set `package`
to the extracted Linux directory and `checks` to fresh evidence.
Run the [ordinary, loss, outage, repeated loss, import and IME commands](../../tools/rust-qa/prototype/README.md#restore-the-editor-after-graphics-device-loss)
then the [cold start observer](../../tools/rust-qa/prototype/gnome_first_device.md).

```sh
qa=tools/rust-qa/prototype/gnome_first_device.py
python3 -B "$qa" --exe "$package/immich-folder-watch" --output "$checks/device-retry"
python3 -B "$qa" --exe "$package/immich-folder-watch" --output "$checks/device-limit" --unavailable
```

Require recovery with a responsive new surface and focused draft where
a device remains available. Verify the failure limit when both attempts
are refused. The retry must preserve the watcher, transfer once and Quit cleanly.
Two refused attempts must exit with status 1 and no upload.

For Windows x64 use the [fresh offline desktop setup](../../tools/rust-qa/windows-local/desktop-connection/README.md)
with verified ISO, Python ZIP, candidate package, receipt and fresh
encrypted evidence directory. Start the ordinary editor check with

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --storage encrypted-local --guest-ram-mib 3072
```

Require a readable interactive editor, working keyboard input, a single
watcher and clean shutdown. Complete the [remaining Windows cases](candidate-checks.md#windows-x64)
on the new revision. The older diagnostic editor cannot establish
graphics parity for these source changes.
