# Changing the Windows x64 sources at e2845a6c

An independent recipient needs a way to build and change the programs
without access to private CI outputs. The [standalone recipe](../../tools/rust-qa/prototype/offline/windows/recipient_tools.py)
uses the filtered Windows TAR, two cross archives and a Linux host.
It needs no producer checkout, original MSVC programs, prior test logs,
Windows SDK, Visual Studio, WiX, network or existing Cargo cache. The
TAR itself contains reference records for the **product**. Obtain the
[notices and sources](source-duties-e2845a6c.md) separately for each
authorized trial.

**Scope.** These are same-host simulations. A separate recipient still
needs to confirm actual access, independently obtain the tools, repeat
the trials and keep the evidence. No Windows program runs on Linux.
Keep all tests on disposable machines. Never replace an application,
a signed input, an original receipt or a VM test executable with an
edited binary.

## Run both isolated builds

Use a fresh Linux x64 host with the [cross-build prerequisites](windows-recipient-e2845a6c.md#cross-build-from-the-portable-kit),
Bubblewrap with user namespaces and 8 GiB free on a private temporary
filesystem. Use Python 3.13 and the verified Rust 1.100.0 Linux x64
installation. Set `host` and `inputs` to their absolute paths as in that
procedure. Set `filtered` to the verified [filtered TAR](windows-filtered-e2845a6c.md)
from the [Windows trial directory](source-duties-e2845a6c.md#separate-the-three-x64-trials).
Set `recipe` to a private copy of `recipient_tools.py` from the observer.
Authenticate all inputs before running anything. The digest checks on
the two executables supplement the host installation checks.

The following Bash commands use a separate temporary filesystem per
trial and remove the compiled programs when each namespace exits.
Preserve the two reports. A nonzero exit, an unexpected hash or an
incomplete report leaves that trial open.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
echo "22f587a113dde5fa545ba4ed3a0466ce5dd13ed577ca4e0f8f06858bfa388e40  $recipe" | sha256sum --strict -c -
rebuild_windows() {
  bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --setenv HOME /tmp --setenv PATH /host/bin:/usr/bin:/bin --setenv LC_ALL C.UTF-8 \
    --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
    --ro-bind /etc/ld.so.cache /etc/ld.so.cache --symlink usr/bin /bin \
    --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev \
    --tmpfs /tmp --tmpfs /scratch --ro-bind "$host" /host \
    --ro-bind "$inputs/llvm.tar.xz" /inputs/llvm.tar.xz \
    --ro-bind "$inputs/x86_64.tar.xz" /inputs/x86_64.tar.xz \
    --ro-bind "$filtered" /inputs/filtered.tar --ro-bind "$recipe" /recipe.py \
    --chdir /scratch -- python3.13 -IB /recipe.py "$@"
}
rebuild_windows > "$area/tools.txt"
rebuild_windows --applications > "$area/applications.txt"
cat "$area/tools.txt" "$area/applications.txt"
```

## What the tool comparison measures

The 43 test harnesses and the snapshot example correspond to the
[workspace kit](windows-workspace-kit-e2845a6c.md). The endpoint, worker,
upgrade client, two transport tests and probe correspond to the
[VM kit](windows-vm-kit-e2845a6c.md). The original VM worker differs
from the product worker. Keep the two records separate.

For the comparison, take `sha256` and `name` from every program in
the two producer JSON records. Use the profile for a workspace program
and the role for a VM program. Sort the 50 ASCII lines of the form
`<sha256>  <profile-or-role>/<name>`, each ending in LF. Both the
producer records and the rebuild gave SHA-256
`036705f5ccba7c53eeead136ecb31b8f5624f2599a4cdc6b561b93df8b8910d2`.
No producer record was supplied to the compiler. Two fresh builds gave
identical standard output, including the two modified hashes below.
The SHA-256 of `tools.txt` was
`c3a10da490a486a774a5cfbfe465bac53f74c299cda27480d290561f36528c3f`.

The recipe then inserts `IFW recipient rebuild e2845a6c` into two
diagnostics and checks for its presence only after rebuilding.

| Temporary program | Modified SHA-256 |
| --- | --- |
| Snapshot reader | `eb2f1365204ee2f1cdadfd8701d6f380281b0c022c99b3760e2a8297a6e91965` |
| Session endpoint | `df55a9917778ddc5beb417bd715afe4e49ca9d3d7e2871b73ff145baf1bb3afa` |

Repeat the [separate Notebook label change](windows-notebook-e2845a6c.md#change-a-label-from-the-filtered-source-kit)
for the 51st test program. Inspect the [notice supplement](windows-vm-notices-e2845a6c.md)
and [Notebook credits](windows-notebook-e2845a6c.md#stage-the-private-windows-test-zip)
independently. The trial does not recreate the original MSVC links
or establish permission to convey them.

## Check the application pair

The first worker trial from the restored directory failed the original
image comparison. The corrected recipe uses the product's
[staging helper](../../tools/rust-qa/prototype/gnullvm.py) in the
restored project. Cargo hashes paths for dependencies outside each
workspace. Keep both manifests under `/tmp/ifw-<revision>-x64` and set
`IFW_BUILD_REVISION` to the full product hash for the editor.

The recipe checks each [original digest](windows-recipient-e2845a6c.md#rebuild-the-support-files)
before making any edit. It then adds a temporary first-argument check
for `--ifw-recipient-trial` at the start of each entry point. The
edited program would exit with code 37 on that argument. The recipe
requires a changed digest and the new literal in the resulting image.
It restores the source and requires the original digest again.


**Why the test edit uses `std::hint::black_box`.** The first modified
worker had a different digest but the complete flag was missing. The
optimized comparison stored `-recipient-trial--ifw-recipient-` instead.
The recipe now passes the argument through `black_box` and still requires
the entire literal. A small optimized Windows x64 control preserved the
whole string at offset 236,176. This is a static test of an edit.
Only the private trial adds the option.

**Executed on Linux x64.** Both programs matched before and after the
edit. The modified worker produced SHA-256
`0150998b8b145b88579d8f1a96ccd443f18993fe3ab45e5ec00018acecbaffad`
and the modified editor produced
`ccf95a7fd75d5338bc6c6dfdd8473a9a4c3de2d348ef1beebc5c168d6dc593dc`.
The SHA-256 of `applications.txt` was
`839a995691f448282b6864ab80fd1dd9ffd8dacbad37434a2e2d740f0d9b766d`.
The trial took 2m39s for the initial worker and 3m37s for the
initial editor. The existing hyper-util and egui warnings remained.

The build did not test the exit code, Windows installation or a
different operator's environment. Keep the [local acceptance](candidate-e2845a6c.md)
on the original packages. Do not pass this trial flag to the originals.
