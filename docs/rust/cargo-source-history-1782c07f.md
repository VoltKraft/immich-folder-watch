# Adapted code in the 1782c07f source kit

The [source comparison](cargo-notice-review-982ec3a9.md#remaining-single-range-cases)
identified two adaptations for which the exact upstream checkout was
unclear. Compare the original crate files against the
[four package archives](candidate-1782c07f.sha256) and the
[file inventory](../status.md#package-checks-at-1782c07f).
Offsets below start at zero and lengths are in bytes. These comparisons
leave SPDX conclusions and distribution approval open.

## Pipe creation in os_pipe

The [dependency update](https://github.com/oconnor663/os_pipe.rs/commit/df6fa5b265ad129ab3665e97b9bf2581380a5c82)
changed nix from 0.14.0 to 0.15.0. The [adaptation commit](https://github.com/oconnor663/os_pipe.rs/commit/68c8bf54cacf25951ff0996b0e3ae650f5d53e62)
removed the dependency and described the simplified fallback on macOS.
The 347-byte source comment moved from offset 155 in that revision
to 127 in `os_pipe 1.2.3/src/unix.rs`. Both copies have SHA-256
`8f940c616d61ab23771b549f3a70c4875e278ca626a418f83597498193f1c218`.

The [registry archive](https://static.crates.io/crates/nix/nix-0.15.0.crate)
has SHA-256 `3b2e0b4f3320ed72aaedb9a5ac838690a8047c7b275da22711fddff4f8a14229`.
Its [pipe implementation](https://github.com/nix-rust/nix/blob/414cc86c0af09fd44454b93b6dc738316b16c43c/src/unistd.rs#L1029-L1079)
at offset 35826, length 1629, has SHA-256
`617e309618af3c015cdf5ec83c7d0d19038bc2622c65fb5e7f5534ccba05ce38`.
The 0.14.0 file contains the same bytes there. One 55-byte line
matches at offsets 36920 in nix, 1110 in the adaptation and 1047
in the packaged source. Those matches cannot distinguish the two
upstream versions.

Both Linux notice sets retain the comment. The
[original license file](https://github.com/nix-rust/nix/blob/414cc86c0af09fd44454b93b6dc738316b16c43c/LICENSE)
credits Carl Lerche and the nix-rust Authors. It has 1,097 bytes and
SHA-256 `66e3ee1fa7f909ad3c612d556f2a0cdabcd809ad6e66f3b0605015ac64841b70`
in both registry versions. None of the four notice ZIPs contains that
file. In the packaged `src/unix.rs`, the fallback at lines 23–43
is conditional on AIX, Apple or Haiku. Linux uses the other branch.
Keep the source archive comparison separate from target linkage.

## Projection code in http-body-util

The [first edited expansion](https://github.com/hyperium/http-body/blob/0f2a421dd7b27114c10be71e724637701b86c336/http-body-util/src/either.rs#L25-L84)
dates to June 5, 2022. The [merged manifest](https://github.com/hyperium/http-body/blob/6d7dd177dcbea2ffd1067f9f344beda7af5c78f2/http-body-util/Cargo.toml)
specifies pin-project-lite 0.2. The [registry history](https://github.com/rust-lang/crates.io-index/blob/e7515cba526e9a5cbef4d5659c57bf23cdcab661/pi/n-/pin-project-lite#L13-L32)
places 0.2.9 before that date and 0.2.10 after it. The 0.2.17 entry
in the later lockfile cannot identify the original generator.

The [0.2.8 source](https://github.com/taiki-e/pin-project-lite/blob/f405b4b063ec2a2cdc9e456aa737882ee4915ddd/src/lib.rs#L1101-L1112)
and [0.2.9 source](https://github.com/taiki-e/pin-project-lite/blob/1ccf058c2ba13fd7eee2154951ac64a84590d886/src/lib.rs#L1116-L1127)
have identical macro sections at lines 701–709 versus 756–764,
1101–1112 versus 1116–1127 and 1215–1220 versus 1232–1237.
Their lengths are 773, 454 and 278 bytes. There is no unique version
identification from the edited expansion.

The original registry archives for 0.2.0 through 0.2.9 have the same
two license files as the packaged 0.2.18 on all four targets. Their
SHA-256 values are `0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594`
for `LICENSE-APACHE` and `23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`
for `LICENSE-MIT`. The two comments in
[`http-body-util 0.1.5/src/either.rs`](https://github.com/hyperium/http-body/blob/07838bd97b714b95bd783cd695ebf211b67545c4/http-body-util/src/either.rs)
at 507 + 190 and 2482 + 611 do not occur verbatim in the four
notice ZIPs. Retain the distinction between the license files and
the comments identifying the adaptation.

## Example data in icu_provider

The original `icu_provider 2.4.0` archive has SHA-256
`413099315636c588ee8f011190b329b971a09a8fae9d157e01dcae8379468514`.
It includes [an example with a Wiktionary credit](https://github.com/unicode-org/icu4x/blob/031d9e89f6a3fd26a14491e090729d46094328fd/provider/core/src/hello_world.rs#L133-L177).
The 73 bytes at offset 3889 have SHA-256
`f6870f28f3a8367094994eba1cf3ac34cd04880e6ed15f54192616cfbf597897`.
The original source gives no page revision. Preserve this distinction
for any distribution of the source kit.

[The module requires alloc](https://github.com/unicode-org/icu4x/blob/031d9e89f6a3fd26a14491e090729d46094328fd/provider/core/src/lib.rs#L103-L104).
The compiler receipts show only `baked` on all four workers.
No editor compiles this crate. None of the 35 literal translations
appears as contiguous UTF-8 bytes in any of the four workers.
All four notice inventories contain the Unicode license and the
630-byte adaptation in `marker.rs`. The license file has SHA-256
`f367c1b8e1aa262435251e442901da4607b4650e0e63a026f5044473ecfb90f2`.

## History of zbus-lockstep

Both Linux editor builds use `zbus-lockstep 0.5.2` for the host
and target and its macro crate for the host. The crate archive
has SHA-256 `6998de05217a084b7578728a9443d04ea4cd80f2a0839b8d78770b76ccd45863`.
The [acknowledgement of Tait Hoyem and zbus-xml-match](https://github.com/luukvanderduim/zbus-lockstep/blob/9bda5264dfe1dc7eaa7738f839ff977315c31b84/zbus-lockstep/README.md#L96-L98)
at offset 3471, length 128, has SHA-256
`4d14bbd93697a0ce05dc70fe45e4e9e7a6b53ef1d7550c8c902a056648655873`.
Neither Linux notice archive through `01d41985` includes that credit.
The separate entries for the same author concern the AT-SPI crates.
The [updated inventory check](../../tools/rust-qa/prototype/offline/notice-inventory.md#check-the-zbus-lockstep-readme-acknowledgement)
requires both README ranges on Linux for the next inventory.

The [original tree](https://github.com/TTWNO/zbus-xml-match/tree/a9503a385078a533e74b6940fd8f2825b32b91c3)
has no license file or explicit grant in the manifest or README.
The longest contiguous whole-line match from its 1,625-byte
`src/lib.rs` to the three current Rust files is a 36-byte interface
assignment. The [initial fork](https://github.com/luukvanderduim/zbus-lockstep/commit/e38d01a8892037057d461b48719b347a1a76906c)
credits both authors and includes two copies of the MIT text. A
[later change](https://github.com/luukvanderduim/zbus-lockstep/commit/48211d7f2c8e33cce33b8c30a1b60bd47996148e)
declares MIT alone. Both Linux notices retain the same MIT file
with SHA-256 `23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`.
The [later contribution by the original author](https://github.com/luukvanderduim/zbus-lockstep/pull/8)
does not settle the earlier source history.

The [macro emits a test-only validator](https://github.com/luukvanderduim/zbus-lockstep/blob/9bda5264dfe1dc7eaa7738f839ff977315c31b84/zbus-lockstep-macros/src/lib.rs#L255-L276).
Neither Linux editor contains a contiguous copy of the interface
line or either project name. That check cannot establish which
machine instructions survived linking. Keep the upstream credit and
the historical grant open for review.

The [Linux x64 link replay at bc7b7918](../status.md#linux-target-archive-readback-at-bc7b7918)
matched the editor's target unit for `zbus-lockstep 0.5.2` to
`libzbus_lockstep-ba2fa4e888e37a61.rlib`. LLD did not read this archive.
The host build and expansion of macros are separate questions. The
archive observation cannot rule out inlining or code generated in
another compilation unit. Retain the acknowledgement and review the
grant independently.
