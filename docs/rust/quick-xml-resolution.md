# Optional HTML data in quick-xml 0.41.0

**[Regular source kits](source-kit-trial.md) now use XML only.** Keep the
[historical source decision](cargo-dictionary-followup.md#quick-xml-and-the-historical-html-names)
and the existing notices for packages built from the original archive.
The 2009 grant leaves redistribution of the optional HTML data unresolved.
This review does not change the pinned registry or authorize distribution.

## Build and kit exposure

At `ceb60330` both Linux desktop graphs use `wayland-scanner 0.31.11` as
a procedural macro. Its sole `quick-xml` edge selects `default`, which
expands to no features. The `escape-html` function is excluded. Neither
Windows desktop graph contains this crate. The worker lock has no entry.
These are dependency observations. The two Linux input TARs and the
Windows x64 source TAR for `07e3a7ef` **all contain the full crate**.
Their copies matched the registry SHA-256
`e660451e55124f798a69a5af3f49ccfbefbd41910eefd25caf2393e1f3473ec1`.

Repeat from the repository root in Bash using
[the prepared Cloud toolchain](codex-cloud.md#run-checks), Python 3.11+
and the historical 382-crate GUI registry at `6180fb19`. Use a disposable directory.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
export CARGO_HOME="$area/home" TMPDIR="$area"
registry="$PWD/artifacts/rust/gui-registry/6180fb196854c578a398941baffb13c57983db14814a7fc34d4a87c7d0fab2ac/registry"
qa=tools/rust-qa/prototype/offline
for target in {x86_64,aarch64}-{unknown-linux-gnu,pc-windows-msvc}; do
  cargo tree --locked --offline --manifest-path rust/desktop/Cargo.toml \
    --config 'source.crates-io.replace-with="reviewed"' \
    --config "source.reviewed.directory=\"$registry/src/reviewed\"" \
    --target "$target" -e normal,build -f '{p} [{f}]' --prefix depth > "$area/$target"
  echo "$target"
  awk '/wayland-scanner|quick-xml/' "$area/$target"
done
python3 -IB -m unittest discover -s "$qa" -p test_source_kit_trial.py \
  -k test_xml_default_and_rejected_html -v
```

The [private trial](../../tools/rust-qa/prototype/offline/source_kit_trial.py)
removes the entire HTML function, keeps the five XML entities and rejects
attempts to enable `escape-html` at compile time. The isolated Linux x64
test passed with synthetic XML, including decimal and hex references,
rejection of `&nbsp;` and the expected HTML build failure. Require a pass
without skips. For an actual reduced kit check that the original archive
and all other copies of its HTML table are absent, pin the replacement
tree separately, retain the MIT grant and recheck every offline rebuild.
A directory overlay with the original archive still present leaves the
distribution question open.

To repeat the historical inventory after
[verifying the private inputs](candidate-07e3a7ef-parity.md#prepare-the-private-inputs),
expect the digest above three times.

```bash
old=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
for kit in "$old"/rust-linux-inputs-*/candidate/originals.tar "$old/windows-x64-sources/windows-x64-sources.tar"; do
  tar -xOf "$kit" --wildcards '*/quick-xml-0.41.0.crate' | sha256sum
done
```

## Reconstructing the table for comparison

The [current WHATWG repository license](https://github.com/whatwg/html/blob/da2035843288f2058aadf19d7b9bba80e7bc2502/LICENSE)
and [publication policy](https://whatwg.org/ipr-policy#71-copyright-license-for-whatwg-publications)
apply BSD-3-Clause to material incorporated into source code.
The [2018 copyright change](https://github.com/whatwg/html/commit/8d3562c78c1041e797ffdf57abb480b952508881)
and [2021 policy update](https://github.com/whatwg/sg/issues/155)
do not expressly relicense the 2009 snapshot. The
[current JSON](https://html.spec.whatwg.org/entities.json) checked at
SHA-256 `d741d877ac77c4194c4ad526b5b4a19aef8dfe411ab840a466891cdbb9f362e6`
contains all 2,031 historical names. Ten assignments differ even before
the historical truncation bug. Compare the archived name/value pairs
with the JSON `codepoints` array under each `&name;` key.

An alternative [W3C combined set](https://web.archive.org/web/20090829124651id_/http://www.w3.org/2003/entities/2007/w3centities-f.ent)
contains the old numeric references for those ten names. Its header cites
[W3C-19980720](https://www.w3.org/Consortium/Legal/copyright-software-19980720)
but also preserves an ISO copying provision for conforming SGML systems
and applications. The probe does not use this file.

Instead, the [comparison](../../tools/rust-qa/prototype/offline/quick_xml.py)
reads David Carlisle's W3C Unicode 8.0 index, supplied with the
[2002 W3C software license](https://www.w3.org/copyright/software-license-2002/).
It selects single-character HTML and MathML references, restores ten numeric
assignments and two alias positions and reproduces the crate's hex truncation
and line wrapping. [W3C's change history](https://www.w3.org/TR/2023/REC-xml-entity-names-20230307/#changes20080721)
explains several reassignments and the earlier exclusion of `bsolhsub`
and `suphsol`. The compatibility adjustments come from comparing the
historical and later tables. The probe prints counts and a digest only.

```bash
curl -fsSL https://www.w3.org/2003/entities/2007xml/unicode.xml -o "$area/unicode.xml"
python3 -IB "$qa/quick_xml.py" "$area/unicode.xml" "$registry/cache/reviewed/quick-xml-0.41.0.crate"
python3 -IB -m unittest discover -s "$qa" -p test_quick_xml.py -v
```

The index SHA-256 was
`bcd6782c078f4f3521300c7d1f7a26ebd766011a62adf45c1111634c2291ac10`.
The full 1,448 match arms for 2,031 names matched all 56,543 bytes,
SHA-256 `6aaa720f798e781ef203edf15086a39d41c32b20ef9c1ae72c0707ba017407c0`.
Three synthetic controls passed. This proves reproducibility only. No
regenerated data ships from this probe. A separate distribution of W3C
derivatives would require the full license, existing notices and a dated
description of modifications. No new grant for the historical archive,
native package test or complete offline rebuild follows from this comparison.
