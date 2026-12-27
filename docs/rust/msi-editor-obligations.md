# Editor license coverage at 6860e960

The [comparison](../../tools/rust-qa/prototype/msi/editor_obligations.py)
rechecks both [original MSI payloads](candidate-6860e960.sha256).
Of the 53 x64 and 55 experimental ARM64 target libraries without directly
mapped Rust instructions, **52 and 54** respectively can add no new
license identifier under the reviewed source choices. The remaining
library, pxfm, contributes identifiable data in both images. Keep both
whole-file conclusions at `NOASSERTION`. The comparison covers indirect
inputs only. It leaves individual copyrights, notices and modification
duties in force even where multiple sources use the same permission.

## What supports the comparison

- Read back all 19 [editor snippets](msi-snippets-6860e960.md) in each
  image. CRC32 and Unicode 16 category tables establish MIT, Apache-2.0
  and Unicode-3.0. The paired review establishes AGPL-3.0-only for the
  combined programs, including project additions. Keep the
  [cursor definition](msi-editor-terms.md#cursors-color-and-flag-formatting)
  terms including W3C-20150513.
- Recheck each indirect input against the target compiler receipt,
  source selection and installed notice digests. Limit the Creative
  Commons terms for bitflags, presser and rustc-hash 1.1.0 to their
  policies and thiserror's rcc BSD terms to its integration test.
  Retain both grants for both hashbrown versions. Even counting the
  source-only Peniko illustrations and dpi math port in the comparison
  adds no identifier. Keep every contributor's notice.
- The x64 LEA at `.text` offset 8133876 and ARM64 ADRP and ADD at
  7249208 resolve from the respective `color::Flags` debug formatter
  to file offsets 29130480 and 27482632. All 142 Rust string pointers,
  lengths and values match the [palette](cargo-data-followup.md#color).
  Repeating color's lookup returns the matching index for each name.
  Neither whole RGBA nor salt array appears verbatim. Even if those
  arrays or this lookup survived in another form, the same source
  choice and W3C data already require **MIT AND LicenseRef-W3C-2023**.
  Supply the [palette changes](../../rust/audit/notices/data-followup.md#palette)
  and [complete terms](../../rust/audit/notices/data-supplement.md#licenseref-w3c-2023).

## pxfm power tables

The [mapped ranges](msi-editor-terms.md#pxfm-in-the-editor-data-section)
match all 100,384 bytes from 15 x64 objects and 60,072 bytes from 16
ARM64 objects. Search every byte alignment inside each range for the
893 distinct little-endian 64-bit words of `powf_tables.rs`.
Only positive zero and one occur on x64. No word occurs on ARM64.
These ranges therefore lack the distinctive literal words from the
[LLVM comparison](cargo-math-8.md#pxfm-includes-material-matching-two-upstream-projects).
This leaves transformed data, other sections and code instantiated
by consumers unresolved. Preserve the [complete pxfm credits](pxfm-review.md)
including LLVM, CORE-MATH and the precautionary SLEEF grant. Trace those
other contributions before narrowing the editor expression.

## Reproduce

Use Bash and Python 3.13 on Linux from the repository root with the
reviewed GUI Cargo tree and three original transfer ZIPs in `inputs`.
Run only the readers against the private copies. No Windows execution,
installed-path check or repair was performed.

```bash
set -euo pipefail
umask 077
inputs=/path/to/private/transfers
out=$(mktemp -d)
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p 'test_editor*.py'
python3.13 -IB "$m/editor_obligations.py" \
  "$inputs"/IFW-6860e960-{private-qa,msi-review,msi-snippets}.zip > "$out/editor.json"
sha256sum "$out/editor.json"
python3.13 -IB - "$m" "$inputs" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from editor_obligations import power_words
print(power_words(*(Path(sys.argv[2]) / ('IFW-6860e960-' + n + '.zip') for n in ('private-qa','msi-review'))))
PY
```

Two runs agreed on SHA-256
`c15d46d43565fbb97ca3c419c114abd10c69004ba4fabe8bef23abf01f085487`.
The separate power check returns `0000000000000000` and
`000000000000f03f` on x64 and an empty ARM64 list.
