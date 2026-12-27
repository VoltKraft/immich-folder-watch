# Worker obligations at 6860e960

## Effect of the conditional inputs

Keep all assigned credits. **No further license identifier depends on
which of the remaining 29 x64 or 32 experimental ARM64 inputs survived
optimization.** This result applies to the
[conditional worker group](msi-worker-terms.md#worker-caller-decisions-at-6860e960)
in the two original MSIs. It uses the previously selected upstream
terms for those portions. Keep AGPL-3.0-only for project contributions,
including changes in the reduced ARM64 memchr kit.

| Reviewed upstream terms | x64 | Experimental ARM64 |
| --- | ---: | ---: |
| MIT | 20 | 23 |
| Unicode-3.0 | 8 | 8 |
| Unicode-3.0 and MIT | 1 | 1 |
| MIT and the Crypto++ declaration, include on caller evidence | 0 | 1 |

The [check](../../tools/rust-qa/prototype/msi/worker_obligations.py)
verifies the three independent unicode-width tables in each installed
worker against the frozen SPDX file checksum, snippet references,
one-based inclusive ranges and byte digests. Each table already carries
MIT and Unicode-3.0. Even including every input in the first three rows
adds no identifier. The check authenticates each assigned notice member
separately and records the locations of the applicable grants. Keep the
individual copyright, permission and disclaimer texts with the complete
notice archive. In particular retain the rustc-hash credit in the
icu_provider marker source excerpt. A shared SPDX identifier cannot
substitute for a contributor's notice.

## Target-specific chacha20 decision

For x64 retain MIT. A generator specialization for tungstenite is
present. Rustc read AVX2, SSE2 and software backend sources and omitted
the NEON file. The additional declaration remains in the notice archive.

For experimental ARM64 retain MIT **and**
`LicenseRef-CryptoPP-public-domain` for the worker review. Two separate
pairs of direct calls in the installed code support this decision.
The numbers are zero-based offsets within the worker's `.text` section.

| Preceding tungstenite function symbol | Call to rand thread rng at 4097052 | Call to try_to_reseed at 4096828 |
| --- | ---: | ---: |
| FrameHeader set_random_mask | 2247736 | 2248660 |
| Client generate_key | 2251556 | 2252480 |

Tungstenite 0.30.0 uses rand in both paths. In the verified rand 0.10.4
sources the only call to that reseed helper occurs inside the inlined
`ReseedingCore::generate` in `src/rngs/thread.rs`. That method then
calls the inner chacha20 generator unconditionally. The chacha20 0.10.2
receipt selects the rng feature and only the NEON backend. Its source
credits the adaptation. This establishes a strong basis for retaining
the declaration despite the absent standalone chacha20 symbol.
The caller offsets do not establish exact donor byte boundaries.

Keep the [Jack Lloyd and Jeffrey Walton declaration and Wei Dai
compilation distinction](../../rust/audit/notices/ports-followup.md#crypto-in-chacha20)
in `repository/rust/audit/notices/ports-followup.md` alongside the
crate notices. Follow the [donor review](cargo-ports-followup.md)
for jurisdictions limiting public-domain dedications. No fallback
permission has been established here.

Keep both complete worker files at `NOASSERTION`. This calculation
does not settle all other portions, the complete MSI, local recognition
of the dedication or recipient access to corresponding sources.
Windows execution and operator delivery were not tested.

## Repeat the comparison

Use the [Linux prerequisites and worker source cache](msi-worker-terms.md#reproduce-the-literal-checks).
Set `transfers` to a directory containing the four original private ZIPs
named `IFW-6860e960-` followed by `private-qa.zip`, `msi-review.zip`,
`msi-spdx.zip` and `msi-snippets.zip`. Run from the observer repository
root with Python 3.12 and 3.13. The portable tests need no private ZIPs.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
for v in python3.12 python3.13; do
  "$v" -IB -m unittest discover -s "$m" -p test_worker_obligations.py
  "$v" -IB "$m/worker_obligations.py" "$transfers" > "$out/$v.json"
done
cmp "$out/python3.12.json" "$out/python3.13.json"
echo "d9509a39e18e65f500c0eb8dcecde62ecc8de27e612848a001d026d8c2acbfc5  $out/python3.13.json" | sha256sum --strict -c -
```

All four tests passed on both versions. Both reports matched byte for
byte with empty `additionalTermsFromUnresolvedInputs` lists and
`distributionApproved=false`.
