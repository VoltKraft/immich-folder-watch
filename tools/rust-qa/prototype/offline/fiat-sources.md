# Fiat assembly in the Linux x64 worker

[fiat_sources.py](fiat_sources.py) compares the two direct Fiat assembly
inputs from ring 0.17.14 with the stripped worker. It also checks the
complete set of packaged notices selected by the repository's rules
for ring and libsqlite3-sys 0.40.0. It runs the
[native provenance check](native-provenance.md) first. Use its original
three Linux x64 ZIPs, the independently authenticated hosted link report,
the package revision's local Git objects, Python 3.11 or later and GNU
objdump at `/usr/bin/objdump`. This offline check requires Linux with
`memfd_create` and procfs. It never runs the worker or crate code.

## Check the archived package

[Run 49085528065](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085528065)
at `25221fec` replayed the `db0ade09` package. The digest below belongs
to Actions artifact 16664162069. A later package needs reviewed archive
pins, the corresponding hosted capture and its independent Actions digest.

```sh
set -eu
qa=tools/rust-qa/prototype/offline
revision=db0ade092c6d1b91a3b24a41c5075acbea7eb93c
area=artifacts/rust/prototype/$revision/local-1213
run=artifacts/rust/prototype/25221fec504d627563d0a3a29d1b8dc0cbdf080f/local-1213/checks/hosted-49085528065
digest=98e6b80e16f9d4bb8e79d6c9230cd933f8b5d6e377fd66204dbc1d48bf681e08
python3 -IB -m unittest discover -s "$qa" -p fiat_sources_test.py
python3 -IB "$qa/fiat_sources.py" --revision "$revision" \
  --link-archive "$run/archive.zip" --link-sha256 "$digest" "$area/archives"
```

The [eleven controls](fiat_sources_test.py) include a two-byte disassembly,
missing instructions, substituted registers and bytes, ambiguous entries,
a relocation, changed source ranges, unassigned notices, a changed
SPDX conclusion and both generations of Fiat attribution. For the earlier
`df8cb56f` control use the four shell
variables from [run 49082288425](native-provenance.md#reproduce-the-comparison).

## Fiat author list

The original ring 0.17.14 crate contains `third_party/fiat/LICENSE`.
It refers to an `AUTHORS` file absent from the crate. For a revision
containing the [supplement](../../../../rust/audit/notices/ring-0.17.14-fiat-AUTHORS),
the check requires the regular Git blob from
[ring's Fiat directory](https://github.com/briansmith/ring/blob/2723abbca9e83347d82b056d5b239c6604f786df/third_party/fiat/AUTHORS).
The 648 bytes have SHA-256
`ad74c036a6afaedc418fed65f171c877c2f74a4c70938a03930aa11c98a20508`.
The portable package's notice ZIP must include those exact bytes under
`repository/rust/audit/notices/ring-0.17.14-fiat-AUTHORS` and assign
that member to ring exactly once. Its digest appears in
`packages.ring.notices.wholeFiles`. The crate's own
`packages.ring.fiat.authorFilesInCrate` stays empty.

The check reads the original package revision with Git replacement
objects and lazy fetching disabled. A successful tree lookup with
no such entry requires the historical notice set. A changed blob,
symlink, Git read error or missing required package member fails the
check. Both archived results below predate the supplement.

## Evidence and limits

For each of the two assembly inputs the hosted record must show an
extracted object with a single retained text section and all bytes
identical. The check compares the original source hash and verifies
the references in the assembly prefix table and Curve25519 headers.
A unique entry signature in the worker's ELF `.text` and the recorded
section length select a byte range. GNU objdump decodes this range
from an anonymous file. The check accounts for each byte in order
and compares every instruction through `ret` with the original function
body. It normalizes the observed Intel syntax differences, including
the `_CET_ENDBR` expansion, `setc` synonym, implicit 64-bit memory
operands, zero displacement, unit scale and two negative immediates.
Both packages produced the following results.

| Source under `third_party/fiat/asm/` | Instructions | Bytes | SHA-256 of worker code |
| --- | ---: | ---: | --- |
| `fiat_curve25519_adx_mul.S` | 137 | 691 | `32ace09ec80d00245400175f2dc69fe6d501b812742b3711a3d5eb8ea9852e5b` |
| `fiat_curve25519_adx_square.S` | 105 | 504 | `5ee242ca5fce270a91d64ce7a1208b1236db0cb5a7c64d6bf55e8ceb88afd5e1` |

For each crate the check compares both Cargo manifests with the notice
manifest and SPDX declarations. It recomputes the original source
attribution ranges and compares the selected files byte for byte with
the portable notice archive, including inputs outside the linked code.
Repeated text may share one excerpt. Whole files include the ring build
recipe and the SQLite header.

| Crate | Attributed sources | Ranges | Distinct excerpts | Whole files |
| --- | ---: | ---: | ---: | ---: |
| ring 0.17.14 | 245 | 262 | 95 | 7 |
| libsqlite3-sys 0.40.0 | 5 | 179 | 165 | 2 |

With GNU objdump 2.47.20260726 the SHA-256 digests of the JSON on stdout,
including the final newline and the local objdump digest, were
`dd511cdf2c44619d9a62eacfa6dace581aa09496cc341451459cb1a04bddbcc0`
for `db0ade09` and
`98321eccbe9cfd45813ee6648a661e7f661a7ce66be4ef4d4343225c3e8eb6ae`
for `df8cb56f`.

The report preserves the crate VCS metadata and hashes all ten files
under `third_party/fiat/`. The ring metadata names Git commit
`2723abbca9e83347d82b056d5b239c6604f786df` with `dirty: true`.
The original crate is the source boundary. A clean checkout, upstream
Fiat generator inputs, expanded headers and runtime use remain unverified.
The [Perl regeneration check](assembly-regeneration.md) covers twelve
other assembly inputs. The packaged `third_party/fiat/LICENSE` matches
the original.
The check establishes the coverage of the existing selection rules.
Completeness of upstream acknowledgements and redistribution review
remain open. Both SPDX conclusions stay at `NOASSERTION`.
