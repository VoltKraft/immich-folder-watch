# Installed Windows programs at 239ac522

The four programs in the private 0.2.2862 cabinets reproduce the
[previous file selections](msi-rust-programs-ac066754.md). The exact
conjunction for each name and architecture matched
[`file_terms(arch)`](../../tools/rust-qa/prototype/msi/check_snippets.py),
including `AGPL-3.0-only` for the combined program. Preserve the
[accompanying notices](msi-rust-notices-239ac522.md) with both programs.

| Target and file | Terms | Installed SHA-256 |
| --- | ---: | --- |
| x64 editor | 28 | `4f00c8c4b456a8bc6c3340c6a1299689ad2e14d3d0db73ce85a0b4fd9970fd76` |
| x64 worker | 20 | `386142b29966f40da79ead825a757a2bc61d2c302dca7c49556ebcc9f4e6f230` |
| Experimental ARM64 editor | 26 | `e81419016b7f2e7b59f7bb02dd6137cbbf65c400aafc3db6f36476de642516fc` |
| Experimental ARM64 worker | 19 | `5f9076ba1466467ec1431b5aa7a1399dbd86d26224707c27e696784b4725bd22` |

## What changed in the links

The `rust/` tree and all four compiler unit lists match `ac066754`.
Each editor's link has 26 new input names, 26 retired names and
29 changed hashes under retained names. Each worker has 24 new names,
24 retired names and 27 changed hashes. The comparison used each new
link map, its authenticated archives, the compiler's replay hash and
the actual portable and cabinet bytes. It repeated the
[editor](msi-editor-decision.md) and [worker](msi-worker-decision.md)
source and feature checks on the selected inputs.

| Target and file | Target libraries | With direct Rust code | Data ranges moved since ac066754 |
| --- | ---: | ---: | ---: |
| x64 editor | 127 | 74 | 19 of 19 |
| x64 worker | 128 | 66 | 6 of 23 |
| Experimental ARM64 editor | 127 | 72 | 19 of 19 |
| Experimental ARM64 worker | 130 | 64 | 20 of 23 |

All 84 ranges retained their titles, lengths and contents. A separate
comparison against the cabinet review matched all four link reports,
installed hashes, one-based inclusive bounds and content hashes.
Each review keeps the earlier offsets for its own comparison revision.

The x64 worker has an additional 32-byte match at offset 21,938 in
the `encoding_rs` table `KSX1001_UNIFIED_HANJA_BYTES`. The two link
maps identify the same Rust object from ring. Its section 72 ends in
30 zeros. Section 73 supplies an eight-byte pointer. The COFF relocation,
target symbol and PE base relocation account for the pointer's first
two bytes changing from `f8 a7` to `d8 a8`. This accounts for the entire
match without attributing another table to the worker. Keep the donor
materials with the sources.

## Native worker objects

The isolated [header omission check](mingw-rights.md) reproduced the
12 x64 and 20 ARM64 compiled ring members from copies of the pinned
inputs. All 257 x64 and 232 ARM64 non-debug sections matched their
`ac066754` counterparts, including payloads, relocations and flags.
The first check expected the C debug layout on ARM64 assembly inputs.
Eleven assembly objects store paths in `.debug_info` where the C objects
use `.debug_str`. Both also use `.debug_line`. For all 32 objects,
replacing only the revision in the two forms of build path and the
corresponding two COFF section checksum fields reproduced every byte.
The checksum values came from the authenticated objects.

The SQLite source, compiler options and both object hashes matched the
[previous isolated SQLite check](msi-rust-programs-ac066754.md#native-members).
This review reused that compilation. It located the six unique code spans
in each current worker. Relative to the
[original positions](../../tools/rust-qa/prototype/msi/worker_terms.py),
the displacements are 88,480 bytes on x64 and 119,464 on ARM64.

## Private replay and scope

Verify the 40-entry program manifest before running `bash verify.sh` in
its private directory. Both static comparisons also passed a second
time. Use `bash verify.sh --repeat-static` to repeat them in sequence.
Repeating the isolated compilations requires fresh scratch copies.

| Private record | SHA-256 |
| --- | --- |
| Cabinet comparison | `c25d9cdee987973b9170b1cc468dccb19466229dfa3f5a604f8689907a9b62da` |
| Program summary | `fe4b7d2fccf57d410ae9a19ca2ebf4b8aba38e9119da649dc25352e003f52ca2` |
| Independent range and link comparison | `ea5647153c3f780df0d6d72dbd11bd7d9b2ac1644ab760f910e1bf0595b1d626` |
| Program manifest | `5296ba9124c1bdb41e325d017bdc4259b51eb33d43bb30cdc293ac698a305fce` |

These observations support the four supplemental file decisions only.
The original companions retain their `NOASSERTION` fields. Check any
supplemental SPDX documents and snippet positions against the matching
cabinet. Installer authoring, source delivery, native Windows x64
acceptance and distribution approval require separate evidence.
