# Windows x64 installer inputs without the candidate archives

This trial is for `e2845a6cfe4b4f342c2170cfa41317ab2933a243`
only. It starts with [the same public inputs as Linux](linux-public-e2845a6c.md)
and independently provisioned tools. It does not require a previous
Windows ZIP, MSI, executable, compiler record, notice archive or
private source transfer. Use the original candidate for acceptance.
Keep all comparison files private.

## What changed in the application build

The [original job](https://github.com/VoltKraft/immich-folder-watch/blob/e2845a6cfe4b4f342c2170cfa41317ab2933a243/.github/workflows/rust-candidate-windows.yaml#L119-L132)
built in `$RUNNER_TEMP/gnu-build`. The [Linux observer](../../tools/rust-qa/prototype/offline/windows/public_pair.sh)
now reproduces `/home/runner/work/_temp/gnu-build` inside a new
temporary mount. No host directory at that path is needed.
The Windows executable hashes stayed identical. Changing the work
path restored both object lists to their original order and reproduced
the worker archive hash and all twelve previously different object
hashes. This control tests the path as a whole. It does not locate
each path-dependent byte in intermediate files.

| Raw record | SHA-256 with the original work path |
| --- | --- |
| Fresh editor with the reduced registry | `9a49c1d8571c9e84c16800aa485f36b4a977ec812635f2429419b035f64ca49d` |
| Editor included in the historical package | `c402402e8829c0de50dbf32ab8fc9251ace57de62a2a381bf3129893b3f07e48` |
| Worker, both fresh and packaged | `fec9f8db5917f8717f11c3b47450af41dddc1ace6599e7644372ad42da3cc38b` |

Keep the two fresh compiler records. The historical editor record
differs only in `registryReceiptSha256`. Recover that field in memory
for the packaging copy. Require the two original record hashes,
the reduced registry on the actual editor build, both replayed
program hashes and the [existing comparison](windows-fixtures-e2845a6c.md).
Never replace a fresh record on disk with the packaging copy.

## Prepare and repeat

Follow [tool preparation](windows-public-e2845a6c.md#prepare-the-tools)
through the tool archive hashes. Stay online for the Node.js download.
Use the [public observer](../../tools/rust-qa/prototype/offline/windows/public_payload.py)
at `d5bf5ceaab7a69d464d5cd0e4a97841bb3cbb0a2` for the payload
and MSI build inputs. Before disconnecting, stage the [two evidence
readers](recipient-record-e2845a6c.md#stage-the-evidence-readers) from
`94aac32f` separately for capture and review. Keep the two checkouts separate.
The earlier `e14886e9` launcher used another work path and cannot
supply these compiler records. Use Python 3.13 and keep the original
downloads separate. The outer ZIP also needs a standalone Linux Node.js
executable. While still online obtain [Node.js 24.22.3](https://nodejs.org/dist/v24.22.3/)
and check the [official hashes](https://nodejs.org/dist/v24.22.3/SHASUMS256.txt)
and [release signatures](https://github.com/nodejs/node#verifying-binaries).
The trial verified the detached signature against the [Node.js
keyring](https://github.com/nodejs/release-keys). The temporary trust
database had no independent certification for the signer. Authenticate
the fingerprint independently before relying on this source. The
following commands use GnuPG and a private directory.

```bash
set -euo pipefail
umask 077
mkdir "$area/node"
name=node-v24.22.3-linux-x64
(
  cd "$area/node"
  for file in SHASUMS256.txt SHASUMS256.txt.sig; do
    curl -qfsSL --proto '=https' --proto-redir '=https' --retry 3 \
      "https://nodejs.org/dist/v24.22.3/$file" -o "$file"
  done
  curl -qfsSL --proto '=https' --proto-redir '=https' --retry 3 \
    https://raw.githubusercontent.com/nodejs/release-keys/main/gpg/pubring.kbx -o pubring.kbx
  mkdir -m 700 home
  gpg --homedir "$PWD/home" --batch --no-auto-key-retrieve --no-default-keyring \
    --keyring "$PWD/pubring.kbx" --status-fd 1 --verify SHASUMS256.txt.sig SHASUMS256.txt >status
  grep -F '[GNUPG:] VALIDSIG 5BE8A3F6C8A5C01D106C0AD820B1A390B168D356 ' status
  grep -Fx "4f2b175a6d53a5c617a80dba2676238a0688cef28c6da4eba35c7d844e66fcfb  $name.tar.xz" SHASUMS256.txt
  curl -qfsSL --proto '=https' --proto-redir '=https' --retry 3 \
    "https://nodejs.org/dist/v24.22.3/$name.tar.xz" -o "$name.tar.xz"
  echo "4f2b175a6d53a5c617a80dba2676238a0688cef28c6da4eba35c7d844e66fcfb  $name.tar.xz" | sha256sum --strict -c -
  tar -xJf "$name.tar.xz" "$name/bin/node"
  echo "a7ec1b37e6ff9d187e4198c5b6df9a4eb1c74dd31804fb3bac55cc4ceca1ac01  $name/bin/node" | sha256sum --strict -c -
)
export PATH="$area/node/$name/bin:$PATH"
```

For native MSI binding, prepare the following **before disconnecting**.

1. From the product shell use the Linux block in the [Windows Rust
   setup](windows-recipient-e2845a6c.md#prepare-native-rust-from-two-public-files)
   with this `area/observer`. Retain `area/rust-setup` separately.
2. In a separate shell prepare [one SDK route](recipient-sdk-e2845a6c.md#choose-the-actual-source-route).
   Use the specified SDK observer and its own work directory. For
   [selected inputs](wix-sdk-selected.md#while-connected) use `ef8ff37a`.
   For [edited inputs](wix-edited-texts.md#before-disconnection) use
   `195eb3f4` and the verified edited ZIP. The [preparation host](wix-edited-texts.md#operator-preparation)
   can generate it offline from authorized Git inputs. Defer the
   one-commit pack and public record assembly until offline.
   For [whole TAR inputs](wix-sdk-offline-e2845a6c.md#prepare-private-inputs)
   stage only the verified recipes and media while online. The product
   pack does not exist yet. Retain the product shell and its original
   `area` and `d5bf5cea` observer.
   Provision the licensed guest tools and the two evidence readers
   before taking the VM offline. Keep the compiler media private.
3. Stage the [Windows .NET comparison](wix-dotnet-inputs.md#linux-preparation)
   and [Visual Studio reader](wix-vs-inputs.md#before-disconnection)
   from their own verified revisions. The preceding observers predate
   these tools. Keep the readers with their licenses in separate
   private directories outside the product, SDK and evidence trees.
   Keep both original Windows .NET ZIPs on the preparation host.

After disconnecting, run the .NET media comparison separately.
Retain the result for the Windows guest. Return to the product shell
and finish the offline source preparation from the Linux guide. Use
private, absolute paths for
`area`, `kit`, `host` and `std` as defined in the preparation guide.
For the whole TAR route now [copy and verify the product pack](wix-sdk-offline-e2845a6c.md#add-the-product-pack-offline)
in the separate SDK shell. For selected inputs use the separately
prepared Git data in that shell. For [edited preparation](wix-edited-texts.md#prepare-offline)
use the product shell's absolute `kit` path in the SDK shell. Continue
below in the product shell. Complete the [26-file set](recipient-record-e2845a6c.md#public-reconstruction-records)
after the handoff and before the SDK preflight.
Choose new output directories each time.

```bash
set -euo pipefail
umask 077
cd "$area/observer"
win=tools/rust-qa/prototype/offline/windows
node -p '[process.versions.node, process.versions.zlib]'
bash "$win/public_pair.sh" "$kit" "$host" "$std" "$area/pair"
(cd "$area/pair" && sha256sum --strict -c - <<'SUMS'
9a49c1d8571c9e84c16800aa485f36b4a977ec812635f2429419b035f64ca49d  prototype-desktop/compiler.json
5ff9d19cdd3b6fd421b46a47b9e4fb279ecc42e04dd8a9461514fa2894566cee  prototype-desktop/immich-folder-watch.exe
fec9f8db5917f8717f11c3b47450af41dddc1ace6599e7644372ad42da3cc38b  prototype-worker/build.json
9444853429e7428a52d0312e5ec0cdff3b7176eb0f0edbea686812d401008f33  prototype-worker/immich-folder-watch-worker.exe
SUMS
)
bash "$win/public_pair.sh" --payload "$area/pair" "$kit" "$host" "$std" "$area/out"
cd "$area/out"
sha256sum --strict -c - <<'SUMS'
41ee9a30d227be8c7c71d58d5b60b825a46a10df58db5754d3466d6b4890cb3d  comparison.json
052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c  historical-build.json
4da7ae28120feeb39c1c636340aa8abbc323305dcc1aeb9a92f89a2454c24b80  payload-x64.zip
SUMS
cat comparison.json
```

The `--payload` command starts a separate offline namespace. It reads
only the two new applications and their receipts from the first output.
It rechecks the eight source files and regenerates the reviewed notice
inventory and the two reduced trees. It links the starter, guard and
message resource twice and checks all three outputs. The [packaging
observer](../../tools/rust-qa/prototype/offline/windows/public_payload.py)
uses the original builder, repeats the portable assembly, exercises
the VM archive reader and checks the Windows XML and package UUID.
The outer ZIP requires the original entry order, compression and timestamps.
Reject any mismatched digest or failed command. Preserve `pair` and
`out` for the [recipient comparison](recipient-record-e2845a6c.md#public-reconstruction-records).
Use 22 files for the portable ZIP. For a recipient of the MSI alone
add the four binding inputs below. A received portable ZIP is unnecessary.

## Observations

The Linux build started with the source kit reconstructed from two
anonymous Git fetches and the 486 verified inputs. We used historical
records to prepare the constants below. Neither offline build mounted
the private QA archive. A separate comparison used it after assembly.
Both builds reproduced the portable ZIP twice. The installed Node.js
binary and the official download had different hashes but reported
24.22.3 and zlib 1.3.2.1-motley-285e94b. Their results agreed.
The six-member payload ZIP and 4,759-byte historical MSI record
matched the original files byte for byte. The readback covered all
eleven portable entries and 1,649 notice entries. The additional BSD
notice and four credit files matched the product tree.

The Windows template SHA-256 was
`9d7e9556451fb2d85b1f70559f46e5a073a7f0eea12332a46d62dc80903e8a53`.
The resulting package code was `{5CE53848-6490-5382-83DF-8884ADF9CAC0}`.
The separate four-file check below confirmed the recipe without
the observer checkout or any other project inputs.

## Historical facts and limits

The following inputs describe the original build. Preserve the original
records separately for audits. A reconstructed file cannot establish
the operator's income, agreements, past actions or actual recipients.

- The [first-parent count](windows-recipient-e2845a6c.md#installer-history-control)
  supplies `2526` for the one-commit checkout. The builder bytes
  remain unchanged. The product code and package code are recomputed.
- The support records use the pinned Windows Rust version, distribution
  and linker, including the hosted linker's path and size. These describe
  the historical compiler. The actual support checks use Linux Rust,
  target metadata and generated imports.
- The original two temporary compiler ZIP hashes are metadata in
  `windows-package.json`. They identify the historical ZIPs with
  their original file times. The new intermediate ZIPs are local inputs
  to the portable builder and have their own metadata.
- The original MSI digest is the expected value for both native builds.
  Only after recomputing the recipe and package code does the observer
  include it in the historical reference. Require `msiRebuilt=false`
  and `distributionApproved=false` in the separate trial report.

## Verify the handoff separately

In the same offline shell create a private directory. The four files
below also allow the [existing one-commit comparison](windows-recipient-e2845a6c.md#repeat-with-the-original-payload)
on another authorized, disconnected host. Keep the separate record
that the payload and build record were reconstructed. Keep the
reader's project license alongside the four inputs. Leave the license
outside the strict 26-file inventory.

```bash
set -euo pipefail
umask 077
handoff=$(mktemp -d)
private="$handoff/binding"
mkdir "$private"
cp "$area/observer/LICENSE" "$handoff/LICENSE"
echo "8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  $handoff/LICENSE" | sha256sum --strict -c -
cp "$kit/project.pack" "$private/"
cp "$area/observer/tools/rust-qa/prototype/msi/recipient_msi.py" "$private/"
cp "$area/out/payload-x64.zip" "$private/payload.zip"
cp "$area/out/historical-build.json" "$private/build.json"
cd "$private"
echo '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40  recipient_msi.py' | sha256sum --strict -c -
python3.13 -IB recipient_msi.py project.pack payload.zip build.json checkout > comparison.json
echo 'bea9b5ec51339df3ce46f21b58d47f3eb08fb421df48f820eb56c71db9d73cc7  comparison.json' | sha256sum --strict -c -
git -C checkout diff --exit-code HEAD
test "$(git -C checkout rev-list --count HEAD)" = 1
```

Expect `recipeMatched=true` and `rebuilt=false`. The licensed,
disconnected Windows x64 VM still needs the [native double build](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits)
using the original 179-file SDK built once from the [chosen inputs](recipient-sdk-e2845a6c.md#choose-the-actual-source-route). Keep the alternative WiX
compiler experiments separate. Use the same handoff for the
[corrected configuration comparison](recipient-notices-e2845a6c.md#recipient-comparison-without-the-original-installer)
in a separate disposable environment. No Windows execution, native binding,
installation, external recipient confirmation, rights decision or
delivery occurred in this trial. Check [Microsoft permissions](microsoft-operator-e2845a6c.md),
[WiX coverage and sources](wix-operator-e2845a6c.md) and the [actual
access route](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient).
