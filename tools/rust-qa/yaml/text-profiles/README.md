# Embedded shipping YAML text profiles

The public `ifw_persistence::config_yaml::decode_with_profile(bytes, profile)` reads a
captured file using one explicitly identified shipping text behavior. The result
has the same digest, inspection and editable-state contract as `decode`.
`LegacyTextProfile::rules()` shares the immutable, lazily decoded tables between
calls. The ordinary build embeds all three tables. It uses no machine culture,
external data file or .NET runtime at application start.

| Variant | Lowercase and whitespace data | Ordinal ignore-case behavior |
| --- | --- | --- |
| `IcuUnicode15_1` | Unicode 15.1.0 | ICU-profile BMP mappings plus the qualified CoreLib supplementary mappings |
| `IcuUnicode17_0` | Unicode 17.0.0 | ICU-profile BMP mappings plus the qualified CoreLib supplementary mappings |
| `ManagedInvariant10_0_12` | Unicode 16.0.0 | Managed invariant .NET 10.0.12 |

The ICU variant names identify the Unicode **data version**. The reference
characterizes invariant lowercase, ordinal ignore-case equivalence classes, and
whitespace trimming independently. It does not qualify the Windows NLS mode or
identify the mode of an unknown source installation. A caller must establish the
source profile; the enum has no platform or process-wide default.

## Reproducing the embedded bytes

Supply the original release files from the Unicode Character Database, then run
the following command from the repository root. The comparison is offline and
requires Python 3.11 or later. Each UCD input, the original Unicode License v3
and the approved managed uppercase TSV have independent SHA-256 pins. The
generator reconstructs every table from the three UCD inputs and checks the
result against the original qualification digests in
`rust/audit/yaml-text-profiles.json`. Use `--write` to regenerate the three
checked-in artifacts after those comparisons pass.

```sh
python3 -B tools/rust-qa/yaml/text-profiles/generate.py \
  --ucd-15.1.0 /path/to/15.1.0/UnicodeData.txt \
  --ucd-16.0.0 /path/to/16.0.0/UnicodeData.txt \
  --ucd-17.0.0 /path/to/17.0.0/UnicodeData.txt
```

[Unicode 15.1.0](https://www.unicode.org/Public/15.1.0/ucd/UnicodeData.txt),
[Unicode 16.0.0](https://www.unicode.org/Public/16.0.0/ucd/UnicodeData.txt),
[Unicode 17.0.0](https://www.unicode.org/Public/17.0.0/ucd/UnicodeData.txt),
[managed CoreLib comparison](../../legacy-invariant/README.md),
[shipping YAML qualification](../../../../docs/rust/rw02-yaml.md).

The derived data are distributed under the Unicode License v3. The original
notice sits beside the generated files and must accompany any distribution
containing them. The source bundle pins and carries it. Binary installers and
their notice inventories still require distribution-specific evidence.
[Original notice](../../../../rust/crates/ifw-persistence/src/config_yaml/profiles/Unicode-LICENSE.txt).
