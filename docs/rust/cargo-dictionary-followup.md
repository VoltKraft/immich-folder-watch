# Imported data and source credits

This review continues the [data questions](cargo-data-review.md#eighteen-decisions-remain-open)
for the original [07e3a7ef inputs](cargo-notice-review-07e3a7ef.md).
Keep the [separate credits](../../rust/audit/notices/dictionary-followup.md)
with the original notices.

| Archive | Source selection | Primary text | Archive SHA-256 |
| --- | --- | --- | --- |
| `icu_provider v2.4.0` | Unicode-3.0 AND MIT AND CC-BY-SA-4.0 | `LICENSE` | `413099315636c588ee8f011190b329b971a09a8fae9d157e01dcae8379468514` |

## ICU4X provider

The [archived provider](https://github.com/unicode-org/icu4x/tree/031d9e89f6a3fd26a14491e090729d46094328fd/provider/core)
retains the [Unicode grant](cargo-data-review.md#icu4x-software-and-data).
Two separate sources need credit.

- The [January 2022 introduction](https://github.com/unicode-org/icu4x/commit/55f95e12c3f5bdc05784ee9d2adafc029c697e8f)
  already names rustc-hash and reproduces the Rust Project Developers'
  2015 dual grant. The full header matches `src/marker.rs` after removing
  indentation. Select MIT. The [November 2020 implementation](https://github.com/rust-lang/rustc-hash/blob/990acf363bc1349b5bd71fda43896f437d90b8c5/src/lib.rs)
  and [MIT text](https://github.com/rust-lang/rustc-hash/blob/990acf363bc1349b5bd71fda43896f437d90b8c5/LICENSE-MIT)
  match the [1.1.0 archive](https://static.crates.io/crates/rustc-hash/rustc-hash-1.1.0.crate)
  byte for byte. Their respective SHA-256 values are
  `ddecafb5db609d0d8eebd19e4d98dc865e7e9282a4183421f9bd765c01a231c0`
  and `23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`.
  The adapting author did not identify a unique Git checkout. The grant
  in both the original adaptation and the shipped code is explicit.
- The [July 2021 test data](https://github.com/unicode-org/icu4x/blob/09d5aef92cd37de4e51c53e0b1eb03abb1ce8543/provider/core/src/hello_world.rs)
  already cited Wiktionary. In the later crate compare the entries with
  an empty variant in `HelloWorldProvider::DATA` to the rendered text in
  [revision 71677305](https://en.wiktionary.org/w/index.php?title=Hello_World&oldid=71677305#Translations).
  Fifteen translated values match, including Persian after stripping
  the final U+200E. The English title also matches. The six regional
  English emoji examples, Austrian and two Serbian entries do not come
  from that comparison. The table also includes case and test variants.
  The cited page has changed again, including the Bengali translation.
  This comparison establishes a reusable source for the matches without
  claiming the 2021 author used the later revision.

Preserve author attribution by page and history URL, the modifications,
the license link and the separate ShareAlike scope for the reused data
under [Wikimedia's reuse terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/en#7._Licensing_of_Content).
Apply this conservatively without depending on a short-phrase exception.
The selection concerns the source archive. Check retention, aggregation
and the terms for any adaptation separately before distribution. It
does not assign a Creative Commons license to the Rust implementation.

## quick-xml and the historical HTML names

See the [XML-only trial and independent table comparison](quick-xml-resolution.md)
for a prospective source kit.

| Cargo key | Combined source decision | Primary grant | Original archive SHA-256 |
| --- | --- | --- | --- |
| `quick-xml v0.41.0` | MIT AND LicenseRef-WHATWG-HTML-2009 | `LICENSE-MIT.md` | `e660451e55124f798a69a5af3f49ccfbefbd41910eefd25caf2393e1f3473ec1` |

Keep the MIT text and the historical HTML notice together. This identifies
a grant for the data in the source archive. The short grant covers use,
reproduction and derivative works. It does not expressly mention redistribution
or sublicensing. Keep distribution and AGPL compatibility open if shipping
the table, including in an offline source kit. Verify the actual feature graph
separately before relying on host-only use without `escape-html`.

### Identifying the import

The [2020 import](https://github.com/tafia/quick-xml/blob/1961d8e36e120cd439a4c91156b704072014da87/src/escapei.rs#L124-L1573)
and `src/escape.rs` in the crate cite the W3C character chart.
Joining the original byte literals as hexadecimal digits gives the same
values for all 2,031 names as the crate. The
[1 November 2020 snapshot](https://web.archive.org/web/20201101025128id_/https://dev.w3.org/html5/html-author/charref)
is four days after the import. Its 1,448 groups match in order, including
every alias. Removing the last hex digit for values with three or five
significant hex digits reproduces the crate exactly. This explains all
418 changed groups covering 440 names, including `Amacr` (U+0100 to U+0010).
`OverBar` already mapped to U+00AF in the historical table.

The [adjacent W3C guide](https://web.archive.org/web/20201101035342id_/https://dev.w3.org/html5/html-author/)
says “Copyright licence pending”. The redirect to today's HTML data,
the later [upstream correction](https://github.com/tafia/quick-xml/commit/6bd540dca5250ae318dc3e051130f4b3b6469c95)
and the newer entity files cannot establish the historical terms.
The [August 2009 W3C draft](https://www.w3.org/TR/2009/WD-html5-20090825/)
specifically points readers to the WHATWG edition for reuse.

The independent [WHATWG table in source order](https://raw.githubusercontent.com/whatwg/html/db4073e8c076e573c65497f3e0038158cee2139b/entities-unicode.inc)
matches every name and value in the archived chart in order. All 2,031
pairs also occur in the [document itself](https://raw.githubusercontent.com/whatwg/html/db4073e8c076e573c65497f3e0038158cee2139b/index)
under its [explicit grant](https://github.com/whatwg/html/blob/db4073e8c076e573c65497f3e0038158cee2139b/index#L96-L99).
The Rust arms contain names and numeric assignments only. No W3C-specific
layout, descriptions or code are needed to reproduce them. Use this
contemporaneous grant for those data without assuming that the W3C site
as a whole or earlier revisions carry today's WHATWG terms.

### Repeating the comparison

Save the three linked raw responses as `chart`, `entities-unicode.inc`
and `index` next to the crate's `src/escape.rs`. Use these SHA-256 values
in that order and run the Python check from that directory.

```text
ebd3d526012bc5c57f090972ff4d333dfdaa9e681d70fa33cef5cd9e917fe72c  chart
0618e19e6b876c394991db567e5cfaf715256b4c999426eb4cc5f1b3bc1e6bd5  entities-unicode.inc
b85ed49acdc5411bb2698ac97aa41b87c0a67a3eb4969754e6e8186f02b7424d  index
```

```python
from pathlib import Path
import re

def read(name):
    return Path(name).read_text(encoding="utf-8")

def spec(name):
    pattern = r'<code title="">(\w+);</code> </td> <td> U\+([A-F0-9]+)'
    return [(n, int(v, 16)) for n, v in re.findall(pattern, read(name))]

pattern = r'<tr title="U\+([0-9A-F]{5}) .*?<td class="named"><code>(.*?)</code>'
chart = [(re.findall(r'&amp;(\w+);', a), int(v, 16))
         for v, a in re.findall(pattern, read("chart"))]
flat = [(n, v) for names, v in chart for n in names]
assert len(chart) == 1448 and len(dict(flat)) == len(flat) == 2031
assert flat == spec("entities-unicode.inc")
assert sorted(flat) == sorted(spec("index"))
body = read("escape.rs").split("pub const fn resolve_html5_entity")[1].split("};")[0]
pattern = r'((?:b"\w+"(?:\s*\|\s*)?)+)\s*=>\s*\{?\s*"\\u\{(\w+)\}"'
rust = [(re.findall(r'b"(\w+)"', a), int(v, 16))
        for a, v in re.findall(pattern, body)]
assert rust == [(a, v >> 4 if 0xff < v <= 0xfff or v > 0xffff else v)
                for a, v in chart]
```
