# Reconstruct the WiX sources for e2845a6c

**Both source ZIPs and the LLVM-MinGW helper reproduced without the
producer archives.** A separate Linux namespace had only loopback,
system programs, selected project files and the inputs below. It had
no Git history, earlier ZIPs, NuGet packages, .NET SDK or Windows tools.
This was a local simulation. An external recipient and Windows execution
remain **untested**.

The [recipe](../../tools/rust-qa/prototype/msi/wix_upstream.py)
replays the [1,029 original paths](wix-operator-e2845a6c.md#what-the-text-selection-establishes).
It checks the excluded resource against 396 regenerated DTF entries,
keeps its text and records both excluded hashes. It reproduces the
modified database generator, expanded properties and seven redirects.
It restores the configuration credit and combines the original SimpleJson
copyright header with the MIT grant and disclaimer. The
[reference data](../../tools/rust-qa/prototype/msi/wix-cli-reference.json)
contains the historical file hashes and binding expectations. These are
comparison values. Authenticating the product still requires the
[original MSI receipts](wix-operator-e2845a6c.md). In particular,
the original 179-file SDK and the diagnostic 193-file SDK have **not**
been rebuilt here. The [product SDK trial](wix-sdk-offline-e2845a6c.md)
separately checks the 161 paths outside the native build. It requires
additional inputs, including separately authorized support packages.

For a recipient without the complete TAR, use [public Git objects](wix-selected-texts.md#acquire-selected-originals-directly-from-git).
The following procedure requires private operator access to the raw archive.

## Prepare on Linux x64

Use a verified LF checkout of the review revision, Bash, GNU coreutils,
tar, xz, curl, Python 3.13 and 2 GiB of private working space. Use an
empty directory outside the checkout. Verify the manifest against
the review revision before using its paths. The 38 files include the
project license and the optional offline package reader.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
mkdir "$area/project"
echo "f76ab187df5b9ed2880fd47c99e4c63f20590db4d92390be501bb1d02d380b73  $m/wix-recipes.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$m/wix-recipes.sha256"
cut -c67- "$m/wix-recipes.sha256" | tar -cf - -T - | tar -C "$area/project" -xf -
cd "$area"
curl -fsSL --proto '=https' --proto-redir '=https' https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7 -o wix.tar.gz
curl -fsSL --proto '=https' --proto-redir '=https' https://raw.githubusercontent.com/dotnet/standard/18a36291e48808fa7ef2d00a764ceb1ec95645a5/LICENSE.TXT -o LICENSE.TXT
```

For the optional cross-build obtain the [LLVM-MinGW archive](https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz)
as `llvm.tar.xz` under `$area`. Keep the downloaded WiX TAR separate
from any source offer. It also contains unselected binaries and artwork.
If upstream changes the archive bytes, stop and investigate.

## Run disconnected

On a clean disconnected Linux x64 machine start in the prepared
directory. Use an empty temporary home. Keep the producer's working
tree and all previously built tools outside this environment.

```bash
set -euo pipefail
umask 077
export HOME=$(mktemp -d)
export PATH=/usr/bin:/bin LANG=C.UTF-8
m=project/tools/rust-qa/prototype/msi
sha256sum --strict -c - <<'SUMS'
9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30  wix.tar.gz
18647d26bc4c4d892a5fd29de1264d10906b3124cafa98313300ff300441c7f0  LICENSE.TXT
SUMS
python3.13 -IB "$m/wix_upstream.py" wix.tar.gz LICENSE.TXT both > report.json
sha256sum --strict -c - <<'SUMS'
1c4cdea2f957c260a0224ca4969cc0220332911d886b13bec1be1380670cf00e  both/texts.zip
e52099d7133a925ddc0265bb5a6331b2c5f8a57d08f1f7ae63d5373fb36fa4da  both/cli.zip
a690d4602f8617f239fd22a6458f0cdaa1998bf1bb4b9d3de3d0314b244c6c39  report.json
SUMS
```

Expect 1,032 SDK texts and 860 direct CLI texts, each ZIP with two
additional records. Both ZIPs must pass byte and member checks before
the new `both` directory appears. The direct selection includes 142
native files. To compile the alternative helper in the same shell run

```bash
echo '7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  llvm.tar.xz' | sha256sum --strict -c -
mkdir llvm
tar -xJf llvm.tar.xz --strip-components=1 -C llvm
python3.13 -IB "$m/wix_mingw.py" both/cli.zip llvm --private-output native > native.json
sha256sum --strict -c - <<'SUMS'
5a52a91d3d7d5a189d281f24e474729f9cf4c285dc1512b38d9cce5999c18d62  native.json
c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5  native/wixnative.exe
SUMS
```

The [six Clang diagnostics](wix-mingw-e2845a6c.md#what-was-compiled)
remain. Keep the adapted native sources, licenses and receipt together.
Do not run the helper here. For a subsequent authorized managed build,
use `both/cli.zip` as the selection and check the
[package conditions](wix-nuget-e2845a6c.md#service-and-package-terms)
first. The private comparison with Windows support and the alternative
using stable NuGet packages have different compiler digests.

## Anonymous retrieval rehearsal

On December 21, 2026, a separate agent in the same Cloud retrieved
the [instructions at aad09d93](https://github.com/VoltKraft/immich-folder-watch/blob/aad09d935c153ea9bd86e9236c94561cae6c2569/docs/rust/wix-upstream-e2845a6c.md)
and [manifest](https://github.com/VoltKraft/immich-folder-watch/blob/aad09d935c153ea9bd86e9236c94561cae6c2569/tools/rust-qa/prototype/msi/wix-recipes.sha256)
and all 38 files over HTTPS without a GitHub login. Using the normal
Cloud proxy, requests for the 38 files and all three upstream inputs
succeeded. A direct connection without the proxy failed. No fee prompt
appeared. Provider costs were not assessed.

The agent had the revision and instructions path, a fresh home, Linux
tools, private temporary storage and a separate network namespace
for the build. It supplied no producer files. Independent readback
matched every one of the 1,894 entries listed in the two manifests,
both ZIP hashes, the two reports and the 144,896-byte helper.
This covers source selection and cross-compilation only. The
[additional .NET 10 trial](wix-net10-e2845a6c.md) uses three more
project files and a fourth upstream input.

## Evidence still needed

- **Source delivery.** Retain the source for the actual product,
  including the build and installation scripts, WiX changes and
  third-party notices. Apply the [MS-RL and AGPL checks](wix-operator-e2845a6c.md#two-different-source-obligations)
  separately. These recipes remove a dependency on a private ZIP.
  Links, hashes and a cross-built substitute alone cannot demonstrate
  [equivalent access](source-duties-e2845a6c.md) to Corresponding Source.
- **Independent recipient, not run.** For an authorized trial, have a
  separate recipient record time, source location, permissions, costs,
  exact input versions and any assistance. Require retrieval from the
  intended source location without producer credentials or private caches.
  Repeat the above commands and the [product rebuild](candidate-checks.md)
  with independently obtained prerequisites. Save failures, missing
  inputs and digest comparisons per target. Check modification and
  reinstallation on the x64 guests. Reconcile any earlier download windows
  separately. No publication, external transfer or operator consent follows.
