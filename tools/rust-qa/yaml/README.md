# Native YAML compatibility assessment

The Rust candidate imports this workspace's library for typed configuration
reading. The standalone assessment compares its parser and writer with the
shipping C# loader and writer using synthetic fixtures and fresh artifact
directories. The product API and its three qualified Unicode profiles are
described in the [text profile guide](text-profiles/README.md).

With Python 3.11+, the pinned native Rust compiler and .NET SDK available:

```text
python3 tools/rust-qa/yaml/run.py x86_64-unknown-linux-gnu --output artifacts/rust/yaml-assessment/runs/linux-x64
```

Run the matching `aarch64-unknown-linux-gnu`, `x86_64-pc-windows-msvc` or
`aarch64-pc-windows-msvc` target on its actual native host. The output must not
exist. Optional `--cargo-home` selects the private acquisition cache, `--dotnet`
selects the SDK executable, and `--offline` requires cached inputs and disables
NuGet advisory retrieval. Each Rust build uses a new empty Cargo home, the
filtered directory source, and `--frozen`, even after online acquisition.

The inventory worker's `restore.py` uses that same private YAML cache
at `artifacts/rust/yaml-assessment/private-cache`. The GUI acquisition
can contain separate copies of the same crate. Keep these out of the
worker's search path, which requires exactly one match. For an earlier
isolated cache use `--offline --cargo-home <private-cargo-home>`.

Keep the output private. The project license accompanies the source
snapshot as `first-party-sources/LICENSE` and is recorded in the source
hashes. The separate Windows x64 compiler kit retains `compiler/LICENSE`.
Check [earlier copies](../../../docs/rust/delayed-assessments.md#yaml-sources)
separately. Neither receipt authorizes a transfer.

**Keep the exact output directory separate.** The sibling `private-cache` may
contain the original upstream base64 archive with its excluded promotional logo;
it must not be published or uploaded. `private-work` contains disposable builds.
The assessment output contains `filtered-sources.tar`, which removes the image
and exact README promotion, retains code/notices, and records every source hash
and both changes explicitly. No original `.crate` archives are exported.

`inputs.json` pins 30 previously reviewed original archives, 68 supplied notices,
the four selected feature graphs and the filtered source identity. Regeneration
requires a separate source/license review; the generator does not grant approval:

```text
python3 tools/rust-qa/yaml/prepare.py --reviewed-inventory <reviewed-source-inventory.json> --cargo-home <private-cargo-home> --output artifacts/rust/yaml-assessment/<fresh-source-review>
```

The Rust codec preserves observed C# defaults, null handling, duplicate/alias and
legacy number behavior. New explicit parser/serializer resource limits are tested
separately from the reference semantics. Case normalization uses observations
generated from the actual native C# runtime; no universal Unicode map is assumed.
Outputs include source-bound reports, rejected cases, positive/negative budget
tests, and real C# readback of unchanged and modified Rust YAML.

The shipping writer generates ordinary profiles with 100 and 300 ordered
sources and per-folder settings. The comparison reads both UTF-8 files and
a UTF-32LE copy of the 300-folder file. It checks the complete editing and
runtime objects and adds one folder before the second Rust write. The C#
reader verifies both returned documents.

The assessment admits up to 256 KiB of decoded UTF-8 text or serialized
output. Its separate file limit permits four bytes per UTF-8 byte plus a
four-byte BOM, so an ASCII-heavy UTF-32 file can carry the same text.
The parser allows 16,384 nodes, 32,768 events and 128 KiB of scalar text.
Depth, alias expansion and retained anchor data have their own limits.
The native report records the configured limits along with its observations.

See [the YAML assessment record](../../../docs/rust/rw02-yaml.md) for exact inputs,
license disposition, actual results, policy choices and remaining qualification.

The [Linux startup language reader](startup/README.md) uses the same bounded
decoder and typed parser for a read-only preference on the normal XDG path.
Its native comparison uses the original signed 3.0.4 assemblies.
