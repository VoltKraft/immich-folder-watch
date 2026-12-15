# Seven Cargo source comparisons at 2d37d918

The [offline reader](../../tools/rust-qa/prototype/offline/cargo_special.py)
checks the [four separate cases](cargo-notice-review-bb98cf11.md#inputs-and-selection)
and [three earlier source comparisons](cargo-source-history-1782c07f.md).
The original crates contain 119 files. Their compiler trees, lock entries,
24 target rows and 68 notice occurrences matched. Each Linux target
accounts for 20 occurrences and each Windows target for 14. The counts
exclude the separate pin-project-lite control. ARM64 remains experimental.

## Package evidence

| Crate | Original and packaged evidence |
| --- | --- |
| atomic-waker 1.1.2 | All four notice ZIPs contain its 1,849-byte LICENSE-THIRD-PARTY naming Alex Crichton and the Tokio Authors. |
| parking 2.2.1 | Both Linux ZIPs contain its 451-byte LICENSE-THIRD-PARTY naming the Rust Project Developers. Its README excerpt matches atomic-waker's at a different offset. |
| itoa 1.0.19 | README.md and src/lib.rs cite libcore at Rust 1.92.0. The source also names the Granlund and Montgomery paper and the multiplier procedure. Both crate license files are present on all targets. |
| zmij 1.0.23 | The README identifies the C++ port at b32688a1. The [supplement](../../rust/audit/notices/zmij-1.0.23-vitaut-MIT) is the only ZIP member naming Victor Zverovich. Neither Dougall Johnson nor Xiang JunBo occurs by name in any of the four ZIPs. |
| os_pipe 1.2.3 | The two Linux ZIPs preserve the 347-byte nix reference at offset 127 in src/unix.rs. No member in any of the four ZIPs matches the complete [nix license file](cargo-source-history-1782c07f.md#pipe-creation-in-os_pipe) by SHA-256. The fallback is conditional on AIX, Apple or Haiku. |
| http-body-util 0.1.5 | Both comments in src/either.rs identify the projection code. The comparison separately checked all 84 original files of pin-project-lite 0.2.18 and both of its license files on all four targets. The original generator version remains unknown. |
| icu_provider 2.4.0 | Cargo.toml.orig inherits the version and license from the workspace. Cargo.toml records 2.4.0 and Unicode-3.0. Each worker receipt shows only the baked feature, while hello_world requires alloc. None of the 35 translation strings occurred as contiguous UTF-8 bytes in any worker. All four ZIPs retain the 630-byte marker.rs excerpt. |

The reader searched every member of each notice ZIP for 17 additional
passages. None occurred verbatim. The positions below are zero-based
byte offsets plus lengths including the last LF. The JSON binds each
range to the hash of the source file under `sources[key].sourceFiles`.

| Source file | Ranges |
| --- | --- |
| itoa README.md | 805 + 127 and 992 + 95 |
| itoa src/lib.rs | 564 + 144, 778 + 99, 16415 + 280 and 16931 + 158 |
| zmij README.md | 834 + 227 |
| zmij src/lib.rs | 489 + 75, 568 + 135 and 707 + 153 for the algorithms, port and links |
| zmij src/lib.rs | 14455 + 82 and 34523 + 53 for Dougall Johnson, 38260 + 45 and 52219 + 39 for Xiang JunBo |
| http-body-util src/either.rs | 507 + 190 and 2482 + 611 |
| icu_provider src/hello_world.rs | 3889 + 73 |

Byte matches cannot determine how much code survived linking, which
terms apply to an adaptation or what needs to accompany distribution.
The 271 open Cargo conclusions remain unchanged.

## Reproduce offline

Use the [original archives](candidate-2d37d918.sha256), the extracted
Windows x64 source TAR and the [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
with SHA-256 `1a902740c291ed52fa769fccb7f20506fe877313d2be825607c28e869a60dcd8`.
Keep the package commit available locally and its Cargo lockfiles in
the checkout. The reader repeats the [ledger comparison](../../tools/rust-qa/prototype/offline/cargo-review-ledger.md)
using seven authenticated ZIPs and the eight compiler receipts. The
original file review covers the installed copies. No target program runs.

```bash
set -euo pipefail
umask 077
revision=2d37d9187c717f32d2100b5fd269165bedfc8515
area=artifacts/rust/prototype/$revision/local-1215
qa=tools/rust-qa/prototype/offline
report="$area/checks/offline-inventory-01/notice-files-01.json"
out=$(mktemp -d "$area/checks/credits-special-XXXXXXXX")
python3 -IB -m unittest discover -s "$qa" -p 'test_cargo*.py'
for run in a b; do
  python3 -IB "$qa/cargo_special.py" "$area/verified.json" "$report" > "$out/$run.json"
done
cmp "$out/a.json" "$out/b.json"
sha256sum "$out/"*.json
```

All 35 Cargo comparison tests passed, including ten
[focused controls](../../tools/rust-qa/prototype/offline/test_cargo_special.py).
Both JSON reports had SHA-256
`0fc6ff2bd5010f11b90f92dcab3341c6e42d491283f44e6d6db3d9db845a1c55`
including the final LF.
