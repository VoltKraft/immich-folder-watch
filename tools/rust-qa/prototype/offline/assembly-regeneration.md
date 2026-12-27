# Regenerate ring's x86-64 ELF assembly sources

[assembly_regeneration.py](assembly_regeneration.py) compares the twelve
Linux x64 assembly files in the original ring 0.17.14 crate with fresh
output from its eleven Perl generators and shared translator. The
[native provenance check](native-provenance.md) runs first. It connects
the original crates, reviewed source notices and the worker's hosted link
capture. The assembly check requires an extracted object with retained
text for each of the twelve files.

## Local check

Use Fedora 45 x64 with Python 3.11 or later, Git, Perl 5.44, util-linux
`unshare`, bubblewrap with `--disable-userns` and unprivileged user
namespaces. The default runtime list is specific to Fedora 45.
On Debian 13 x64 with Perl 5.40, set
`export IFW_ASSEMBLY_RUNTIME=debian-13` before both commands.
Each profile allows only individual files. Keep the synthetic namespace
test enabled and check the recorded runtime hashes on the same host.
Use the same original archives and independent Actions digest as in
the [native provenance instructions](native-provenance.md). The package
revision can differ from the workflow revision.

```sh
set -eu
qa=tools/rust-qa/prototype/offline
revision=df8cb56f1ab5c7d5709d3ae00c2622cc06fcc269
area=artifacts/rust/prototype/$revision/local-1213
run=artifacts/rust/prototype/db0ade092c6d1b91a3b24a41c5075acbea7eb93c/local-1213/checks/hosted-49082288425
digest=5fee7156300786378df88b9b25a7b566d7b581fefa9da837b26b98b14e31073b
IFW_ASSEMBLY_GUARD=1 python3 -IB -m unittest discover -s "$qa" -p assembly_regeneration_test.py
python3 -IB "$qa/assembly_regeneration.py" --revision "$revision" \
  --link-archive "$run/archive.zip" --link-sha256 "$digest" "$area/archives"
```

The [tests](assembly_regeneration_test.py) cover the file allowlist,
path substitutions, a changed crate, missing or unused assembly units,
incorrect attribution and a one-byte difference. The environment
variable enables the two live namespace controls. They check rejection
of the original network namespace and run a synthetic generator in
the private filesystem.

## Isolation and evidence

Before execution the script requires the reviewed archive digest
`a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7`
and the pinned ring build recipe. Each invocation starts a new user and
network namespace with the caller's unprivileged identity. A trusted
check compares the network namespace with the original and refuses
root. Bubblewrap creates new mount, PID, user, IPC and UTS namespaces,
disables nested user namespaces, drops capabilities and clears the
environment. The read-only root contains only the specified individual
runtime files, two source files passed through anonymous file descriptors
and the null device. The generator writes to a fresh 2 MiB tmpfs.
There is no mounted host directory, checkout, home, archive, procfs,
expected output or prior result. Isolation failures stop the comparison.

The script passes the `elf` argument and the destination basename
specified by the recipe. Separate SHA-256 and SHA-512 outputs use the
same script. Each output must match every original byte. Neither
assembler nor compiler runs. The JSON includes the hashes of the
runtime files, generator scripts, translator, assembly files and
corresponding native objects.

Two runs on the control above produced SHA-256
`4ca96a69e282bd3209390a9e7da3d285ae687894a68dafb2cec15a117f3193d5`
for the JSON on stdout including its final newline. All twelve files
matched, totaling 593,773 bytes of assembly source. The hosted link
record for those objects identifies twelve retained text sections
totaling 116,206 bytes. This establishes source reproducibility under
the recorded runtime. Machine-code comparison remains the separate
[linked object check](linked-objects.md). Fiat assembly inputs, compiler
flags, unresolved data sections and license conclusions are outside
this regeneration check.
