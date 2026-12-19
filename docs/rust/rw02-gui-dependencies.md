# RW-02 GUI input review

On 2026-11-20 the published crate contents and upstream release sources were
compared for the preferred egui/eframe prototype. The proposed native profile
uses eframe 0.37.0 with defaults disabled, `accesskit`, `clipboard` and
`wgpu_no_default_features`. Linux adds `x11` and `wayland`. The wgpu 30.0.0
profile selects `std`, `parking_lot` and `wgsl` with DX12 on Windows and Vulkan
on Linux. A renderer or software fallback becomes supported after a native
run records its adapter, startup, device-loss and error behavior.
[eframe features](https://github.com/emilk/egui/blob/841a328ba2dd8f6996beb7189ebb7fc00e668a2a/crates/eframe/Cargo.toml)

## Published code and notices

| Input | Published archive SHA-256 |
| --- | --- |
| eframe 0.37.0 | `9c5642501a65ca657d05f00c643a5c14ff2346cb3818032bfe23d58e1f8e5f84` |
| egui 0.37.0 | `bec9144f49b7a28b5f395d3147e325b4fe3e77ba686eac11d1bdf0a7da3f375f` |
| epaint 0.37.0 | `97bac86ae3dde93fc3951e790951caea739ff39a6c89d909cdaf1d9278dbb1bd` |
| egui-winit 0.37.0 | `e4e449f4c4a2a60c7ccb4ba7fa4078417bfe1f9ddc03b5e05ce75748e33a70de` |
| egui-wgpu 0.37.0 | `0309cbe1febed48af5b974e4bcc424b35e9664863a4d402697147b57a488c864` |
| wgpu 30.0.0 | `6d8f4bd44d92da5270f03409dba9f952dab24f128e05d6a554926101d1bf9114` |
| ashpd 0.14.0 (portal assessment) | `8ba377f1fb1e3972907220f1f8e7c0a45164580905c981d872c1fb90d921cbcc` |

All five egui-family archives omit their license files. The runtime sources and
assets match release commit `841a328ba2dd8f6996beb7189ebb7fc00e668a2a`.
Eframe records published revision `3c6eb8261c3293ad9c7ea1ed58487e038860ebef`.
The other four reference `7c0b40402271e8d40cda69f87cf3c2617c2e4382`, which
GitHub could not resolve during review. Comparing the archives against the
release identified README packaging changes in egui and a comment in epaint's
original manifest. Preserve the MIT file with SHA-256
`95ca92f5f8ea5231f1580b3a2a799e8260af3114b900e1def5355a7f44bcf60c`
and the Apache file with SHA-256
`8173d5c29b4f956d532781d2b86e4e30f83e6b7878dce18c919451d6ba707c90`.
Both upstream revisions have identical notice bytes.
[MIT](https://github.com/emilk/egui/blob/841a328ba2dd8f6996beb7189ebb7fc00e668a2a/LICENSE-MIT)
and [Apache](https://github.com/emilk/egui/blob/841a328ba2dd8f6996beb7189ebb7fc00e668a2a/LICENSE-APACHE).

## Locked assessment and additional rights holders

The maintained GUI locks 372 registry archives and reconstructs three external
source trees. Each Linux normal/build graph selects 230 registry and three
reconstructed packages. Each Windows graph selects 130 registry and the same
three reconstructed packages. The graphs also contain the two repository
packages. Their union contains 253 external packages, including 52 packages
with a build script or procedural macro. The revised registry archive inventory
lists 456 notice files. It adds five original Plasma REUSE texts,
linebender_resource_handle's AUTHORS and winit's documentation artwork
attribution to the earlier 449 entries. All five font payloads enter through explicit build paths.
The four reports found no bundled font files in the selected crate sources and
no excluded egui font or inspection package or feature. The earlier prototype
at `6c953e3` used 374 registry archives and two explicit fonts.
The [graph auditor](../../tools/rust-qa/audit-graph.py) hashes each selected
original archive against the lock and records target feature sets, native
objects, shaders and individual notice hashes. The native build also checks
every unpacked source against the authenticated archive and the full inventory
against the [reviewed target digest](../../rust/audit/gui-profile.json).
The four reports also verify each reconstructed tree and the exact target
feature sets independently established by the isolated text-engine comparison.
All four target inventories were regenerated locally from verified unpacked
sources. On Linux, wayland-client 0.31.15 generates both its interfaces and
client code from its core `wayland.xml`, SHA-256
`cc860987e54f8d85c940e97fa1270c69b6e4ad31fbcf5a7f00107ce1157f5e07`.
Together with the 100 extension XMLs, the inventory covers 101 protocols.
The two upstream scanner test XMLs belong to its test suite. Plasma's
historical `fullscreen-shell.xml` lacks an inline notice.
The original KDE import explicitly names Weston 1.5. Its 9,898 bytes match
the XML in the official release tarball, SHA-256
`2ccd919a865e8d5cc107842a387989746d78ec6c1ff07e163ffd6aa78e3807b5`.
Applying KDE's six subsequent spelling corrections reproduces the complete
9,902-byte packaged input, SHA-256
`ed7ded0629f9f05adb9326a378258255d623522b85ec4d47c787742da7fd5c7c`.
[Original KDE import](https://github.com/KDE/plasma-wayland-protocols/commit/03d462bbbac0c292beed03d3a5682bb90c893633),
[first correction](https://github.com/KDE/plasma-wayland-protocols/commit/f0238fc5bb038f0e15377c1ccd4a8863c1b3cf14),
[second correction](https://github.com/KDE/plasma-wayland-protocols/commit/588d62b4c60ff0599793c20a07be5142da3a04ee)
and [final correction](https://github.com/KDE/plasma-wayland-protocols/commit/ad543cf41905dcca8335a84d2770d76be8e0de5d).

Jason Ekstrand submitted the original protocol in April 2014 and acknowledged
the notice added to the evolved upstream protocol in 2018. For the historical
input, preserve the [complete Weston 1.5.0 grant](../../rust/audit/notices/weston-1.5.0-COPYING)
from the checksum-pinned release. Its main text matches HPND-sell-variant,
including the supporting-documentation notice and advertising-name restriction.
The separately identified libbacklight subsection applies to that component.
[Original submission](https://lists.freedesktop.org/archives/wayland-devel/2014-April/014027.html),
[author acknowledgement](https://lists.freedesktop.org/archives/wayland-devel/2018-June/038757.html)
and [SPDX license text](https://spdx.org/licenses/HPND-sell-variant.html).

Sixteen selected crates in the original graph omit standalone notices. The
[supplemental catalog](../../rust/audit/gui-inputs.json) pins their original
upstream bytes, Noto Sans and Mono, and the shared OFL notice. The
[text source inventory](../../rust/audit/gui-text-inputs.json) pins the other
three fonts, the text-engine sources and their full notices. The
following source obligations also apply to data embedded in nominally
permissive Rust packages.

| Component | Source findings and retained evidence |
| --- | --- |
| egui family 0.37.0 | Seven archives omit license files, including ecolor and emath. The retained release MIT and Apache files cover the matching sources. |
| AccessKit | The selected six archives omit standalone notices. Keep MIT and Apache files, the Apache-only grant for accesskit_winit, Chromium's BSD notice, and the per-file attributions in the corresponding sources. [Upstream notices](https://github.com/AccessKit/accesskit/tree/f3026222559c7f5f46d8f25cb7404de68eb149f0) |
| clipboard-win 5.4.3 and profiling 1.0.18 | The catalog supplies the original BSL-1.0 and MIT files for these two missing grants. |
| Vello 0.2.0 | Pixel encoding and blending include tiny-skia adaptations in vello_common and vello_cpu. Preserve tiny-skia's three-clause BSD notice, in addition to Vello's source notices. [tiny-skia](https://github.com/linebender/tiny-skia/blob/68b198a7210a6bbf752b43d6bc4db62445730313/LICENSE) |
| HarfRust 0.12.0 and unicode-general-category 1.1.0 | Preserve Unicode data headers and the [Unicode data license](../../tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt), SHA-256 `e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96`. |
| unicode-bidi 0.3.18 | Preserve the original source headers, AUTHORS, COPYRIGHT, both MIT and Apache grants, the Unicode 16 UCD readme and the Unicode data license. The original generator reproduces the compiled bidirectional class and paired-bracket table from the pinned UCD bytes. [Unicode 16.0 data](https://www.unicode.org/Public/16.0.0/ucd/) |
| spirv 0.4.0+sdk-1.4.341.0 | The archive omits the rspirv Apache notice. Its generated grammar also carries Khronos' MIT terms. Both upstream notices are retained. The reviewed grammar hash is `508e6677e27b0b58eac8395aa49a90ac1766a8d392c247a0aba7b03f4fdd85b9`. [Grammar](https://github.com/KhronosGroup/SPIRV-Headers/blob/04f10f650d514df88b76d25e83db360142c7b174/include/spirv/unified1/spirv.core.grammar.json) |
| Wayland protocol bindings | Seventeen Plasma XMLs and the misc copy of `server-decoration.xml` carry LGPL-2.1-or-later. The other tagged Plasma XMLs declare MIT-CMU, BSD-3-Clause or MIT. Preserve each assignment with the complete XML, its corresponding original REUSE text and the original `COPYING.LIB`. The REUSE directory also includes CC0-1.0. |
| Adobe Glyph List | read-fonts 0.41.0 cites Adobe's list for the nonbreaking space and soft hyphen glyph names in `src/ps/encoding.rs`. The packaged `data/glyphlist.txt` contains Adobe's copyright, binary redistribution condition, endorsement restriction and disclaimer. The notice archive retains the complete original header. [Upstream data cited in the source](https://github.com/adobe-type-tools/agl-aglfn/blob/4036a9ca80a62f64f9de4f7321a9a045ad0ecfd6/glyphlist.txt) |

For Linux static linking, distribute the corresponding application and library
sources, generator inputs, notices and reproducible relink instructions. Before
candidate acceptance, rebuild a modified library from that source and relink the
application using exactly the distributed inputs. The installed-package
inventory also needs the loaded system libraries, target-specific import objects
and shader compiler. The current reports cover development inputs.
[LGPL 2.1 section 6](https://www.gnu.org/licenses/old-licenses/lgpl-2.1.en.html#section6).

## Fonts

The following unmodified Noto assets were checked against their embedded
attributions and character maps. The TrueType files come from
`notofonts/noto-fonts@ffebf8c1ee449e544955a7e813c54f9b73848eac` under
`hinted/ttf/<family>/<file>`. The CJK file comes from
`notofonts/noto-cjk@f8d157532fbfaeda587e826d4cd5b21a49186f7c` under
`Sans/OTF/Japanese/`. Preserve copyright records and OFL-1.1 with every
distributed font. [OFL bundling terms](https://openfontlicense.org/ofl-faq/).

| File | Font version | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| NotoSans-Regular.ttf | 2.008 | 569208 | `b85c38ecea8a7cfb39c24e395a4007474fa5a4fc864f6ee33309eb4948d232d5` |
| NotoSansMono-Regular.ttf | 2.007 | 512836 | `d9e2b23d19f8230be7146f409a52b1d23117e635e28f2e2892cf91b7382f325b` |
| NotoSansSymbols2-Regular.ttf | 2.003 | 656852 | `630846d528dbe4c4981370a4d0a9475a1fd1491a129bb411f8e157cdb5de13c6` |
| NotoSansArabic-Regular.ttf | 2.009 | 240456 | `ceea25b464a656dc3b26849bab9356740401af62aedf1bfa8b7f0d9b75925b1b` |
| NotoSansCJKjp-Regular.otf | 2.004 | 16467736 | `68a3fc98800b2a27b371f2fb79991daf3633bd89309d4ffaa6946fd587f375b5` |

The [Noto notice](https://github.com/notofonts/noto-fonts/blob/ffebf8c1ee449e544955a7e813c54f9b73848eac/LICENSE)
hash is `0dab92d0544f7b233403f14b84a663bdbfa746982eda629e7f4f9ffe1b036feb`.
The [CJK notice](https://github.com/notofonts/noto-cjk/blob/f8d157532fbfaeda587e826d4cd5b21a49186f7c/Sans/LICENSE)
hash is `6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2`.
Sans and Mono remain the first choices in their respective families. Both
families then use Symbols2, Arabic and CJK JP in that order. Retain the
per-file copyright and trademark records in the text source inventory with
the matching complete notices. The text builder reuses the original reviewed
font files without subsetting, converting or searching installed fonts.

## Bidirectional layout and native editor

Unmodified egui 0.37.0 drew the connected Arabic sample but selected the wrong
logical character after dragging over it. European digits exposed a second
failure in the visual order of a mixed-direction filename. The maintained GUI
uses the reviewed Rust changes from the upstream comparison between
`fc9d66dda742d722eedaa8684d23f86369cf8e5f` and
`e0bc7924dac211c5ff727d55922662ce371ec819`. The two original crate archives
still supply the base sources. The build applies the selected changes to 17
egui/epaint Rust files and provides the exact unicode-bidi 0.3.18 path input
with only `hardcoded-data` and `std`. The reviewed unicode-bidi source matches
its published archive at every retained source file. The compiler uses the
reviewed local manifest. Cargo verifies the normal/build graph on every
native host. [Upstream change](https://github.com/emilk/egui/pull/8828) and
[original visual and editing controls](rw02-font-coverage.md).

On a native Windows or Linux host, select the checked Rust toolchain and run
`python3 tools/rust-qa/build-gui-probe.py TARGET` from the repository root.
This fetches the pinned public originals and both locked Cargo graphs,
verifies fonts, notices, compiler inputs and graph, runs Clippy, and builds
the actual GUI. Run the same command with `--offline` to repeat using those
inputs. Reconstructing the three source directories from the cached originals
reproduced all 137 egui files, 59 epaint files and 17 unicode-bidi files,
including the generated Unicode table. Independent negative controls rejected
a changed Rust file, an added Rust file, an extra package root, a shortened
font and an empty source review. The original lock and feature comparison
for the independent service and portal fixtures use the verified manifests
from `6c953e3`. The first online setup requires that Git revision locally.
The sources and fonts go under ignored assessment directories. Windows needs
the native MSVC environment selected by the [native build guide](../development.md#rust-feasibility-workspace).

On Linux, `python3 tools/rust-qa/gui/profile_text.py` runs the maintained
executable in a private X11 desktop with Mesa. The fixture requires the GTK 3
and AT-SPI introspection libraries and XTEST. It pastes into the normal
filename editor through the native clipboard, clicks, presses left and right,
drags, presses Delete, and checks the resulting text and character extents
through AT-SPI. A separate window readback compares glyph pixel masks. On
Linux x64, Japanese, Arabic and mixed Arabic/European digits passed this
sequence. The window produced eight distinct masks for the Latin control,
two CJK characters, a symbol, three Arabic letters and the unmapped control.
The [four-host acceptance record](acceptance.md) tracks native evidence outside
this Linux x64 run, including IME and accessibility checks. The observed
binary has SHA-256 `80898c73bf97c9d6622ef837cd5361810b041e5d007a1fe742d32ad7921c1002`.
The [Linux x64 receipt](../../tools/rust-qa/gui/evidence/text-profile-linux-x64.sha256)
binds the native results, both build records, the source graph, observation
drivers and the application's orderly shutdown.

## Windows startup language and compiler inputs

The Windows primary reads the shipping YAML configuration before creating
its first editor or tray menu. Both receive the same language. An absent
file, an invalid document or an automatic preference selects the account's
startup UI language. The read uses the existing bounded settings codec.
The Windows adapter asks the Shell for LocalAppData. If that call fails,
it checks the corresponding process environment variable, following
[.NET 10.0.12's special-folder resolution](https://github.com/dotnet/runtime/blob/v10.0.12/src/libraries/System.Private.CoreLib/src/System/Environment.Win32.cs#L355-L361).
The [local Windows trial](../../tools/rust-qa/gui/windows-language/README.md)
compares UI Automation and the original Explorer menu with the shipping
known-folder and localization code under the disposable account.

The [Windows compiler](../../tools/rust-qa/gui/windows_build.py) reconstructs
the reviewed 385-package directory in a private Cargo home. Release, Clippy
and the native test executables use that offline directory. The release
receipt binds the original Cargo stream, registry receipt and first-party
settings sources to the PE. Both Windows graphs retain every previous
package and feature row. The x64 graph grows from 135 to 155 packages,
the ARM64 graph from 135 to 154. Every additional external feature set
matches the original combined Windows review. The filtering of the
upstream base64 promotional asset also applies to the Windows compiler.
The four [complete report digests](../../rust/audit/gui-profile.json) include
the shared reader at `d74d4f9`. Both Linux graphs changed only in that
first-party source record.

The local Windows Server 2025 x64 VM ran all five ordinary GUI test
executables at `2e938b1`. All 32 tests passed, including the native
regional ISO language lookup and known-folder fallback. The compiler
stream contained 184 units. The separate native settings suite passed
15 tests and the signed-reference Fedora comparison passed all four
editor and tray starts. [x64 GUI compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46153867682/artifacts/15266534239) ·
[x64 settings archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46153867756/artifacts/15266677048).

The filename, display and IME observers derive the required compiler
sources from the checked-out GUI manifest. For the Windows settings
reader they also replay the original Cargo stream and verify the registry
receipt. At `2e938b1`, the Windows ARM64 GUI includes 41 first-party
source entries and 178 compiler units. The older Windows build at
`f0f1b61` has 30 source entries. The MSI activation comparison selects
the two private launcher patches by the digest of the original launcher.
[Original ARM64 GUI and worker](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46153867740/artifacts/15266869384).

## Offline compiler inputs for the ordinary Linux GUI

The normal Linux [build entry point](../../tools/rust-qa/build-gui-probe.py)
prepares the pinned Cargo archives. Its [isolated compiler](../../tools/rust-qa/gui/build.py)
reconstructs the 385 registry packages in the GUI and settings-reader lock.
The inventory SHA-256 with the reviewed Flatpak AT-SPI adapter is
`6a169a3b2c15a259d24ee23f10fc4625876808ae121e2edd15469ab1e96d0478`.
The stock 385-package control uses
`1fde2469c1e00f08882bb863eca1110eb1c45fe78fe55e4b7767fcd3db0388e3`.
Both use the same published crates and Cargo.lock. The Linux x64 and
ARM64 dependency reports differ from their stock controls in one entry.
For `accesskit_unix` 0.24.1 they additionally record the effective compiler
tree and both file changes. The two Windows reports remain byte-identical
to their stock controls. [Original archive, patch and notices](../../tools/rust-qa/gui/flatpak-accessibility/README.md#cargo-directory-source-for-the-normal-compiler).
The earlier GUI at `1862b75` used 372 registry packages with inventory
`0a4cc8dc3db5daee67b22898a0b4b3ca09a15fd157691e3d19eb72c134f885fe`.
The cache is under `artifacts/rust/gui-registry/<digest>/`. A new compiler
invocation authenticates the archives, file lists and individual source
bytes before mounting the directory at `/vendor`. Clippy, release builds
and native tests use this read-only mount in an offline namespace.
Each compiler inventory has a separate Cargo target directory so replaying
the stock control cannot supply cached crate objects to the corrected GUI.
Invocations sharing an output directory take one build lock. The compiler
prepares the ELF, its receipt, stream, graph and registry inventory in
one generation and switches the `gui-current` link atomically. The full
wrapper publishes its unit-test log with the matching compiler evidence
under the target's `gui-native` directory. A multi-file reader can call
`pin_build` or `pin_native` once and use the returned directory throughout.
The old public filenames continue to resolve to the current files.
[Publication and reader functions](../../tools/rust-qa/gui/publication.py).
The separately reconstructed text crates and installed fonts keep their
existing inputs. [Directory reconstruction](../../tools/rust-qa/gui/startup/vendor.py).

For a release build, the [compiler check](../../tools/rust-qa/gui/compiler_inputs.py)
matches every compiled package and feature set to the native graph and
checks the manifest used by each build unit. The executable must come
from the ordinary GUI's `src/main.rs`. The per-target output under
`artifacts/rust/gui-native/` retains `compiler.jsonl`,
`registry-sources.json`, `graph.json` and their SHA-256 values in
`build.json`. The same check verifies the integrated settings reader's
[staged compiler output](../../tools/rust-qa/gui/startup/README.md).

On Fedora two concurrent full wrapper invocations each passed all 40 tests
and produced the same ELF. All 807 readbacks during the overlap resolved
to complete generations. The prior release and test evidence remained
byte-identical after both writers exited. The original check is under
`artifacts/rust/gui-run/atomic-publication-c352d35/verified.json`, SHA-256
`ee17187836783e792a82f524f2ac9438c8913d558a25869ba0490fd3d3971884`.

At `fd14d4c` each native Ubuntu ZIP contained all five public evidence
files. Their bytes matched both the `gui-current` view and the named
generation in the original archive. Each unit log recorded 40 passes.
On x64 the compiler recorded 310 units and on ARM64 it recorded 309.
Both installed Orca tests and both four-case startup checks passed.
The original ZIP SHA-256 values were
`f1a3d0563c3eec225dca6496e1a5d3440b5556abb5438405ae6f1e5627dffa58`
on x64 and `67519370d8bbbde7c4c0100c3afaf5038a8180666cdd9f0ae114a3e26ebb273b`
on ARM64. [Ubuntu x64 original](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46143350252/artifacts/15263410638) ·
[Ubuntu ARM64 original](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46143350252/artifacts/15262294061).

The Fedora x64 offline build at `1862b75` recorded 289 compiler units across 235
packages in graph `6c99492b82997e4e20b66e559a9de9bbea8c22d910bf00fe26484413f00df700`.
Clippy and all 40 native tests passed. The release executable had SHA-256
`a4e098475577ccc1244f441ea9b728a9afeb15f93f1d0e2acfe4854b55e645e1`.
On private X11 and Mutter Wayland desktops it passed the four lifecycle
cases on each display. The respective `results.json` digests were
`2997002748a926d60010001cdc19f0f17ca8a339a3bd035caa2fe11895af3108`
and `13a7b2321429ae7665f90fb0d3507a89b82ddaca568302af2be60b189ffebb8d`.

Both native Ubuntu architectures repeated this 372-package build at
`6e16a58`. The original compiler stream on each host contained 289 units.
All 40 native tests and both Plasma menu trials passed on each host. The
installed Flatpak quit and its private user installation was empty after
cleanup. The archived executables, compiler-driver hashes, inventories
and test logs matched their receipts.
[Ubuntu x64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46137503766/artifacts/15260154507) ·
[Ubuntu ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46137503766/artifacts/15260711717).

## Windows notification-area bindings

The ordinary GUI and the retained-window comparison now use the same
first-party receiver as the standalone Windows Shell assessment. The GUI
selects the already locked Microsoft `windows` 0.62.2 crate directly on
Windows. The only additional feature in either Windows GUI graph is
`Win32_UI_Shell`. Both retain 135 packages. The two Linux graphs retain
their 235 packages and their existing feature sets. The combined development
profile already selects these Shell APIs. [GUI manifest](../../tools/rust-qa/gui/Cargo.toml)
· [Standalone service review](rw02-windows-services.md#dependency-review-and-local-evidence).

The GUI also declares the existing `Win32_System_Threading` feature
directly to observe the registered Shell process through a synchronization
handle. AccessKit already selects it on both Windows targets. Reproducing
all four complete reports yielded the same four digests. The original
generated Threading module has SHA-256
`a4caf28ab454d5c886b02cb1caacec628f2d0ef55df507fca545145be2900893`.
The retained-window comparison reconstructed its eframe source archive
with SHA-256 `ce55769b1e721136161c6bf19fdd46665ccb6b00cca5f0b3290c23f1f8a06b7f`.
Its three tray source files and icon matched the canonical GUI byte-for-byte.
The retained and canonical normal/build features matched on all four targets.
Fifteen comparison tests passed, as did formatting and cross-Clippy for both
retained Windows targets.

The retained build also archives Cargo's complete release compiler message
stream in `compiler.jsonl`. Its build receipt records the digest and the
number of artifacts, distinct package feature sets and packages. The check
matches each package source to the retained lock, checks the six local
manifest locations and compares the compiled features with the native
normal/build dependency tree. The activation checks verify the log digest
before using the binary. [Retained build](../../tools/rust-qa/windows-warm-window/build.py)
· [Cargo compiler messages](https://doc.rust-lang.org/cargo/reference/external-tools.html#json-messages).

A native Fedora x64 release build of the retained source with the GUI and
tray from `93ecc35` produced 289 compiler artifacts, 240 distinct feature
sets and 235 packages. The compiler stream SHA-256 was
`1f48bfc05d2b18c40b7266895ffff8450bcf38396890f1c86e465c3e52ae9edb`.
The linked ELF SHA-256 was
`21b9bf68e78096b690e823e1176a7c1e0638416e6689299e069e2dc1b66c944c`.
The Windows builds capture their own compiler output on each architecture.

Independent review found that the GUI library and binary share package and
feature values. The verifier now requires a single Cargo binary target built
from the local `src/main.rs`. Its declared executable and output file must
identify the image passed to the observers. A replay of the full native
Fedora compiler stream at `8bb3248` bound the linked image with SHA-256
`865907276e5f9dcf15aa8f86269dca777ed7631cde2d4044d125b975a7f97d60`.
Removing just the binary message left the library and all package features
present and correctly failed the new check. Both canonical and retained GUI
sources also passed Clippy with the two Windows target libraries.

The original crate SHA-256 is
`527fadee13e0c05939a6a05d5bd6eec6cd2e3dbd648b9f8e447c6518133d8580`.
The generated Shell module is 3,585,884 bytes with SHA-256
`2f8f0191baf83d942c67090e12e34746c1dda8426f072f7f2ec498fe8ce25eb0`.
It declares the system Shell functions used for registration, modification,
rectangle lookup and removal. The GUI preserves Microsoft's original
MIT and Apache-2.0 license texts and selects the MIT option. All four
target reports were reproduced from the original archives and checked
against their unpacked sources. [Published source](https://static.crates.io/crates/windows/windows-0.62.2.crate)
· [Target digests](../../rust/audit/gui-profile.json).

## Windows x64 WARP renderer inputs at 3b488ca

The native Rust 1.100.0 MSVC build selected CPU painting on a supported
WARP surface. Its patched `egui-wgpu 0.37.0` retained the `capture` and
`winit` features. Cargo reported 156 compiler units and 138 package
identities. The measured `cpu.exe` had SHA-256
`6085e3f96e2e74cd890cbfdb5a9717aebb00b1353b41991f37eb36b92b71785f`.
[Original Windows x64 build and timings](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45908644127/artifacts/15161087080).

| Dependency change | Role in this build |
| --- | --- |
| `hdrshot-egui-backend 0.2.0` | Target rasterizer used by the patched presenter, compiled as `egui_software_backend` with `default` and `std`. |
| `strength_reduce 0.2.4` | Target arithmetic library used by the rasterizer, compiled with no Cargo features. |
| `constify 0.0.1` | Build-host procedural macro used to compile the rasterizer. Cargo produced a macro DLL. |
| `syn 2.0.119` | Existing build-host dependency of `constify`. The macro adds `extra-traits` to the selected features. |

The three added crates declare `MIT OR Apache-2.0`. The archived
`source.zip` contains their original crate bytes, twelve rasterizer and
inherited attribution files, the original egui-wgpu crate, the modified
sources and manifests, the lockfile and the project license. The WARP
patch has SHA-256 `2f70dad4bf081a6eaced6dc849f7ad23843db972f39964a596f8b11c9192dc12`.
[Original grants, provenance and individual hashes](../../tools/rust-qa/windows-cpu-paint/upstream.json)
· [Patched source hashes](../../tools/rust-qa/windows-cpu-paint/renderer-inputs.json).

The compiler stream and eight members of `cpu-libraries.zip` identify the
two target libraries and the host macro outputs. Together with the
executable and source archive they establish which private build ran.
A standalone relink and installed-package delivery remain unverified for
this executable. The combined development SPDX documents describe their own
executables. [Combined SPDX subjects](rw02-combined-sbom.md).

## Ordinary Windows x64 painter

At `f997ee8` MSVC linked the ordinary x64 editor from 182 compiler units. The executable has SHA-256 `d72dd266af384e783d20d70bdfb3086efc5c985f9f824f152e32593f3948ae52`. The five native test harnesses used 187 units. The native and offline compiler source archives were byte-identical (SHA-256 `ec44337fb37a6d3aa7ed4f37b2beace1324bd368f28ef764257d39c5926e3157`). [Original editor and sources](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263594/artifacts/15271069768) · [Original test harnesses](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263594/artifacts/15272060474).

The ordinary Windows x64 editor builds the automatic WARP presenter from the
four library source trees measured at `483f053`. Their complete file inventories
match that native build. The x64 compiler stages the current editor, lifecycle
and YAML startup reader alongside these libraries and resolves its own lockfile
offline. The shared GUI manifest still supplies the 154-package Windows ARM64,
251-package Linux x64 and 250-package Linux ARM64 graphs.
[Original x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45979619561/artifacts/15191997288)
· [Source and graph pins](../../rust/audit/gui-windows-x64-painter.json).

The x64 normal/build graph grows from 155 packages and 362 distinct
parent–dependency pairs to 158 packages and 370 pairs. The eight additions
connect `egui-wgpu` to `hdrshot-egui-backend`, the rasterizer to `ahash`,
`egui`, `strength_reduce` and `constify`, and the host macro `constify` to
`proc-macro2`, `quote` and `syn`. The rasterizer enables `default` and `std`.
The arithmetic library and host macro use empty feature sets. Of the existing
packages, only `syn` gains a feature, `extra-traits`. The x64 lock SHA-256 at `f997ee8` was
`7ece53fb198dcf1452c0cfdb8162f44394f60a5af1f8224a7723969e2260ea5f`.
[Compiler and offline verifier](../../tools/rust-qa/gui/windows_painter_audit.py).

The source archive preserves the four original crate archives, the twelve
rasterizer and inherited attribution files listed above, the egui MIT and
Apache-2.0 texts and the project license for the presenter changes. The
project retains the permissive grants for the imported code and the original
attributions for adapted routines. For an extracted ordinary compiler
directory containing `graph.json`, `cpu-graph.json` and `cpu-source.zip`,
replay the dependency graph and original files offline with
`python3 tools/rust-qa/gui/windows_painter_audit.py DIRECTORY`. The actual
native build receipt binds the compiler stream and PE to these inputs.
The full combined profile, its notices and its existing SPDX documents
describe a separately linked executable. A combined release that incorporates
the new x64 sources still needs its own graph, notices, SPDX and relink evidence.
[Attribution inventory](../../tools/rust-qa/windows-cpu-paint/upstream.json)
· [Combined profile](rw02-combined-profile.md).

### Retaining the ordinary x64 window

The x64 compiler also reconstructs eframe 0.37.0 and winit 0.30.13 from their
published crates. The two qualified patches let the application suppress
painting of its hidden root and show the original HWND on reopen. The
application wakes the native event loop for activation and device loss. Its
DX12 device descriptor selects the `MemoryUsage` allocator policy. WARP
still selects the CPU/GDI presenter through the observed adapter type.
[Window and allocator behavior](rw02-windows-window.md) ·
[Application source projection](../../tools/rust-qa/gui/windows-retained/window.patch).

Starting with the GUI sources at `64fb3cf`, the offline x64 build retains
the 158 packages, 370 dependency pairs and all previously audited features.
The compiled lock SHA-256 is
`9bc7aad8b6a56a2be9746e7a95bfb8e347204f98439497581c762034b572c804`.
The compiler archive includes all 36 eframe files, 217 winit files, the
original archives and patches, the eframe MIT and Apache-2.0 notices and the
winit Apache-2.0 license. It includes the ordinary Rust inputs and the exact
source files compiled after the application patch. The guest can reconstruct
those files and verify both libraries' Cargo source paths and crate roots in
the native compiler stream. The authenticated receipt records
`painter.windowLifetime = "retained"`. The hosted x64 WGPU comparison keeps
its own source and compiler receipts. [Library reconstruction](../../tools/rust-qa/gui/windows_retained.py)
· [Local WPF resource comparison](../../tools/rust-qa/windows-local/performance.md).

### Close requested after the x64 renderer reports device loss

At `3bed9b7`, the ordinary x64 handler records a `CloseRequested` event
for the retained root even when its device has already reported loss. It
then exits the event loop. The normal close command also clears any
pending foreground request. The supervisor sees `HiddenByUser` and waits for
activation. Device loss alone or a close addressed to a different window
leaves the visible editor eligible for recovery.

The projected binary's unit test
`native_window::tests::device_loss_preserves_only_a_close_requested_for_the_retained_root`
exercises the handler's decision with winit events and the actual desktop
lifecycle. Two offline reconstructions produced the same `cpu-source.zip`,
SHA-256 `c2da96b0aef9d7f1deb746484bea60b70014f1542fdc6a960927e9a5ea12f80b`.
The archive contains the projected handler and its test alongside the
canonical source and the patch needed to reproduce them. Rust 1.100.0
cross-Clippy accepted every target of this staged crate for
`x86_64-pc-windows-msvc` with warnings denied. On Fedora x64 the same
projected sources passed all 29 unit tests in the editor binary, including
five cases in the close-request regression. The Windows test entry point is
the ordinary x64 GUI test executable for the local guest.
[Ordinary x64 source projection at 3bed9b7](https://github.com/VoltKraft/immich-folder-watch/blob/3bed9b757101ea5223b08bbd085999f02ad82e00/tools/rust-qa/gui/windows-retained/window.patch).

### Identifying the root across renderer generations

The ordinary editor records the winit `WindowId` from each new eframe
`CreationContext`. Dropping that editor clears its wake record and the ID.
This also identifies the window on Wayland and in the ordinary Windows
ARM64 editor, where the application releases the window on close. After
confirmed device loss, all platforms use the same handler to apply a
delivered close for the current root before exiting. The supervisor can
then distinguish a hidden editor from a visible editor awaiting recovery.
[Creation and teardown](../../tools/rust-qa/gui/src/main.rs) ·
[Window event and unit test](../../tools/rust-qa/gui/src/native_window.rs).

At `5228e8c`, the Fedora x64 release tests passed all 47 GUI checks, including five
event cases in `device_loss_preserves_only_a_close_requested_for_the_current_root`.
All four ordinary Cargo graph reports matched their existing target pins.
Rust 1.100.0 cross-Clippy accepted all crate targets with warnings denied
on Windows ARM64 and x64, including the ordinary x64 painter projection.
Two offline reconstructions of the ordinary Windows x64 source archive
produced SHA-256 `cd27f85502e03608eb381b746f008a1905c12ce2b776aa0770374caf4fa6325c`.
The two historical headless controls reconstructed all 30 instrumented files
in each run from their pinned Git sources. The current headless source tree
contains 30 files with SHA-256
`af3faf801bc9123edf151769de8383a8b61ee86752a20c20ef2c4d29b595e68f`.
[Headless source controls](../../tools/rust-qa/windows-cpu-paint/headless/README.md).

### Native device loss during a delivered root close

Set `IFW_QA_ISOLATED=1` and `IFW_QA_GRAPHICS=close-loss` in the disposable
editor process. Close its visible window through the window manager.
On the first renderer generation, the handler logs
`GRAPHICS_CLOSE_REQUEST generation=1 root=<id>` for the delivered root
event and destroys its own wgpu device. The callback logs
`GRAPHICS_LOST generation=1 reason=Destroyed` and acknowledges its actual
reason to the waiting handler. After the regular close command has run,
`GRAPHICS_CLOSE_APPLIED generation=1 root=<id> intent=HiddenByUser` reports
the lifecycle state for the same window. The observer follows the original
process through window release, a quiet hidden interval and explicit Open.
Leaving the first generation also drops an unused acknowledgement receiver.
[Device and callback](../../tools/rust-qa/gui/src/graphics.rs) ·
[Root and close decision](../../tools/rust-qa/gui/src/native_window.rs).

At `c15b0aa`, two offline reconstructions produced the ordinary Windows x64 compiler
source archive with SHA-256
`b9d8ee0766b1e4391bde723d598fe02db7f2a23f52338f053265fc12429bba9a`.

### Delivering native destruction before the hidden supervisor sleeps

The ordinary editor can release its last Rust window reference while the
native window still exists. In winit 0.30.13, Windows posts a destroy
message to the owner thread. Wayland wakes its event loop to remove the
window and queues the protocol requests during that iteration.

If the renderer is lost and the running application has already recorded
the window as hidden, its owner tears down eframe and keeps dispatching
native events for that root ID on Windows and Wayland. A matching
`WindowEvent::Destroyed` wakes the loop once more. The following
`NewEvents` marks completion after the Wayland backend has flushed its
outgoing requests. A two-second deadline ends the wait and reports an error
if the backend fails to complete the dispatch. A destruction event arriving
after that timeout cannot turn it into a success. The supervisor can then
wait for an actual Open. The native observer checks that the original
mapped surface or HWND disappears before sending the activation.
[Owner-thread dispatch and regression](../../tools/rust-qa/gui/src/native_window.rs).

Two offline reconstructions of this ordinary x64 compiler source archive
produced SHA-256
`9d10b4d68adb06c954242bddf395df49d9ae8e330d8659c963c17ddf58173863`.

## Native interfaces and outstanding checks

At `8b071ab`, each native host rebuilt the integrated GUI. The archived
source and feature reports reproduced the four checked-in digests, covering
235 packages per Linux target and 135 per Windows target. The ordinary
Linux desktop window passed three editing cases and eight pixel controls on
each architecture. The integrated result hashes were
`6f1bb3eb38a3a6ddaeaf39257bdbc130e149258a280c58286cbacbe790957cff` on x64
and `7c53c16336c078873e4a57f9cd9f4d8543c11d6d942c954dc41970095138ac6f` on
ARM64. Each receipt includes the exact binary hash. Windows x64 passed the
CJK pointer selection, deletion and caret test in the comparative subject.
Both Windows hosts stopped before completing all mixed-direction cases.
[Native graph, build and editor evidence](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44835826452).

- Hidden eframe windows can receive `App::logic` callbacks on a repaint wakeup.
  The app must drain bounded events there independently of visible frame input.
  Verify that hidden startup, tray failure and restoration work with the real
  window manager and that a dormant process sleeps.
  [Lifecycle API](https://github.com/emilk/egui/blob/841a328ba2dd8f6996beb7189ebb7fc00e668a2a/crates/eframe/src/epi.rs)
- ashpd 0.14.0 offers selective portal features. Its Wayland identifier export
  uses a thread performing blocking roundtrips and unwraps the channel send.
  A caller timeout alone cannot stop that thread. Test identifier lifetime,
  compositor stall and orderly shutdown before selecting the implementation.
  [Parent export](https://github.com/bilelmoussaoui/ashpd/blob/6dce3c409cfc60f7198ca4efae0002de38213c61/client/src/window_identifier/wayland.rs)
- Record actual X11/Wayland, Vulkan, accessibility and D-Bus libraries and the
  Windows SDK, D3D and shader compiler used. Pin or exclude extra DXC binaries.
  [DX12 compiler selection](https://github.com/gfx-rs/wgpu/blob/8bf3e5ff4ab45e2c150e0d6c70d01d25f5b126c1/wgpu-hal/src/dx12/instance.rs)
- Audit the locked transitive normal/build dependency and asset graph, sources
  and notices for each native target. Exclude the default font package,
  unreviewed system font lookup, emoji bundles and the inspection server.
  Retain the Rust distribution's `COPYRIGHT.html` and
  `COPYRIGHT-library.html` for component-level review.
  [Rust 1.100.0 copyright](https://github.com/rust-lang/rust/blob/1.100.0/COPYRIGHT)

The source review informs RW-02. The [acceptance record](acceptance.md) tracks
resolved build inputs, actual GUI tests and the stack decision.

## Desktop dependency reports for the ordinal filename comparison

The desktop audit at `534aedd` uses the YAML reader's original source tree
plus its prototype setting accessors and a getter for the existing ordinal
table. The Windows x64 report covers 155 packages and Linux x64 covers 251.
The ARM64 metadata reports cover 154 and 250 respectively. These counts come
from frozen dependency resolution on the Linux build host.

Each full report was regenerated with the reviewed registry and
`audit-graph.py --verify-unpacked --startup-vendor`. Replacing the reader
revision and source digest in its package row with the original values from
`faf3255` reproduced all four previous complete report hashes. This checks
the feature sets, package rows, source and license inventory, shaders and
fonts against the previously accepted evidence. The current digests are in
the [GUI profile](../../rust/audit/gui-profile.json). Historical checkouts
retain their matching report hashes.

At `42b85db5`, the YAML source model gained a method to copy a watched
folder's settings with a different album name. Eight of its nine source
files matched `36104865` byte for byte. Offline reports for both Windows
and Linux architectures reproduced all four previous hashes when the
YAML package row was restored to its former revision and source digest.
The combined graph also reproduced the reviewed profile SHA-256
`7b9943a57a70b59e222d62e51f2b030703040c1612d9ebfd7a7846888195dc19`.
See `artifacts/rust/prototype/42b85db/ordinary-gui-audit/verified.json` and
`artifacts/rust/combined-profile/runs/42b85db-typed-album-yaml-01/result.json`.
