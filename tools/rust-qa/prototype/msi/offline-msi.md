# Disconnected Windows x64 installer assembly

For current independent builds use [the local inputs](../../../../docs/rust/recipient-outputs.md#rebuild-the-two-installer-dlls)
and [the one-commit binder](../../../../docs/rust/candidate-project-receipts.md#disconnected-windows-x64-binding).
The original download procedure below remains a separate control.

## Offline check with the source-built SDK

Use [offline_msi_private.py](offline_msi_private.py) for the guarded
x64 candidate built with the reduced 179-file SDK. Run from a clean
full checkout at the package commit. The archived driver and disc
procedures below remain specific to the earlier precompiled SDK.
Keep their inputs separate. The new verifier reads the candidate files
directly and never creates a compiler disc. Only the operator's local
machine needs the private NuGet package.

For a Linux recipe comparison use Python 3.11+, Git, GNU coreutils and
unzip. Set `revision` to the full commit. Set `payload` and `installer`
to the original `windows-payload-x64-<revision>.zip` and
`private-rust-msi-x64-<revision>.zip` from the same
[Windows workflow](../../../../.github/workflows/rust-candidate-windows.yaml).
Obtain `payload_hash` and `installer_hash` independently from the Actions
artifact digests, in lowercase hex without the `sha256:` prefix.

```bash
set -euo pipefail
umask 077
test "$(git rev-parse HEAD)" = "$revision"
test "$(git rev-parse --is-shallow-repository)" = false
printf '%s  %s\n' "$payload_hash" "$payload" "$installer_hash" "$installer" | sha256sum --strict --check
review=$(mktemp -d)
unzip -p "$installer" build.json > "$review/build.json"
receipt_hash=$(unzip -p "$installer" SHA256SUMS | awk '$2 == "build.json" { print $1 }')
python3 -IB tools/rust-qa/prototype/msi/offline_msi_private.py "$revision" "$payload" "$review/build.json" \
  --payload-sha256 "$payload_hash" --receipt-sha256 "$receipt_hash"
printf '%s\n' "$revision" "$payload_hash" "$receipt_hash"
```

Expect `recipeMatched: true` and `rebuilt: false`. This checks the six
payload members, the original guard and compiler record, the portable
package and event inputs and the recipe including the Windows XML bytes,
compiler identity and package UUID. It never loads WiX. Keep the printed
values separately from the input files for the guest comparison.

### Disconnected Windows x64 comparison

For the [single-commit e2845a6c comparison](../../../../docs/rust/windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits)
use the [offline SDK build](../../../../docs/rust/wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm)
and the Rust toolchain setup below. The remaining steps in this section
are for the operator's full-history comparison with original receipts.

**Not run.** Use a licensed disposable [local VM](../../windows-local/README.md)
with a standard test account, Python x64 3.11+, Git for Windows,
PowerShell 7.4+, .NET Framework 4.7.2 or newer and the matching Visual
Studio C++ and Windows SDK tools. See the [Microsoft review](../../../../docs/rust/wix-microsoft.md).
For the WiX build, check `host.json` and `sdk.json` in the verified MSI
archive. Match each `native.<architecture>.versions` and `tools` record.
At [e2845a6c](../../../../docs/rust/windows-recipient-e2845a6c.md)
the x64 host used VC tools `14.52.37025` and Windows SDK `10.0.26100.0`.
The new `message-resource/compiler.json` identifies only the Rust
linker under `tools`. Earlier receipts also identify MC, RC and their
toolset. Check out the full candidate history.
Stage the verified native Rust distribution with
`bash tools/rust-qa/install-toolchain.sh x86_64-pc-windows-msvc` in Git Bash.
Stage only the original payload ZIP and authenticated `build.json` as
reference inputs. No reference MSI is needed.

Before disconnecting, follow the [WiX setup](../../../../docs/rust/wix-sdk-build.md#repeat-the-compilation)
**through the source hash check**. Use the reduced package checks
below for the modified generator. Earlier fixture hashes describe
a different generator. Keep the private package in a fresh
operator-owned directory on that machine. Run the following in PowerShell
from the repository root. Never include the package in an offline kit.

```powershell
$qa = 'tools/rust-qa/prototype/msi'
$sdk = Join-Path $env:TEMP 'ifw-private.nupkg'
python -IB "$qa/wix_sdk_build.py" $tar $dotnet $vs --bind-fixtures --save-private $sdk > "$env:TEMP\ifw-sdk.json"
if ($LASTEXITCODE) { throw 'Private SDK compilation failed' }
if ((Get-FileHash $sdk).Hash -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0') {
    throw 'Unexpected reduced SDK'
}
```

Disconnect all guest network adapters. In the same session set
`$revision`, `$payload_hash` and `$receipt_hash` to the verified values and
`$payload` and `$receipt` to the read-only local input paths. Choose a new
NTFS output directory.

```powershell
$env:GITHUB_WORKSPACE = (Get-Location).Path
. ./tools/rust-qa/enter-windows-build.ps1 -Architecture x64
$output = Join-Path $env:TEMP 'ifw-offline-checked'
python -IB "$qa/offline_msi_private.py" $revision $payload $receipt `
    --payload-sha256 $payload_hash --receipt-sha256 $receipt_hash --rebuild $sdk $output
if ($LASTEXITCODE) { throw 'Independent offline link failed' }
Get-FileHash "$output/prototype.msi", "$output/build.json"
```

Expect `rebuilt: true` and matching hashes for both files. The verifier
checks the recorded tools before rebuilding the resource DLL. At
`e2845a6c` Python serializes the 100-byte resource and Rust's linker
creates the DLL. Only resolved tool paths may change in the record. The
original resource receipt still contributes to the package identity.
The native builder compiles a fresh guard twice and links two MSIs.
The guard supplied with the payload serves only as comparison evidence.
Keep the results private and dispose of the guest after recording the
checks. The [portable application and starter builds](../offline/windows/README.md#rebuild-the-llvm-mingw-applications-and-native-starter),
actual installation and upgrade, rollback and installed notices remain
separate. Keep the [historical MSVC guest](../offline/windows/native-guest.md)
with its own package revisions.

## Historical disc comparisons

This private comparison starts at the boundary between the payload and link
jobs in the private Windows workflow.
It accepts the original portable ZIP, message DLL and message compiler
receipt. It rebuilds the Rust guard and links the MSI twice in the native
Windows guest. The reference installer and guard DLL are absent from this
input disc. The final comparison requires both the original MSI SHA-256 and
the original `build.json` SHA-256.

The [separate cold build](../offline/windows/native-guest.md) handles
compilation of the portable programs. Its source kit restores a shallow
checkout. [The candidate builder](candidate.py) derives the MSI version
from a full first-parent history. The [preparation script](offline_msi.py)
therefore packs the selected commit and all reachable Git objects from
the local repository. It restores them in a temporary directory, verifies
the first-parent count and runs the original recipe comparison there.
Linux can reproduce the WiX XML and package UUID. The last step requires
native Windows, WiX 6.0.2 for .NET Framework and Windows Installer's
summary-information API in `msi.dll`.

## Independent event message comparison

The current driver adds a native check before the MSI build. It uses the
restored revision's [message builder](../../platform-logs/build_message_dll.py)
to compile `Messages.mc` in a separate guest directory. The private Rust
toolchain moves into that checkout's `artifacts/rust/toolchain` directory.
The driver checks the SHA-256 values of the staged x64 `mc.exe`, `rc.exe`
and `rust-lld.exe` against the authenticated message compiler receipt
before invoking the builder. The builder reads the original Git blob and
checks the generated message table without loading the DLL.

The rebuilt DLL must match the original byte for byte. The complete JSON
receipt must also match after substituting just the three verified tool
paths for their hosted locations. This covers the source and converted
input, command lines, compiler and SDK versions, tool hashes and parsed
resource. A mismatch stops the trial before MSI assembly. The MSI builder
still consumes the original read-only payload, including the hosted
receipt whose digest contributes to the package code.

From 0.2.2020 the preparation script also compares all three tool files in
`tools.zip` with the original `message-resource/compiler.json` before
packing the source. The supervisor requires one `IFW-MSI-MESSAGE` JSON
line in `returned/stdout.log`. It checks the revision, DLL and original
receipt digests against `build.json`, the tool digests against the
independently pinned values and `matchedExceptToolPaths: true`. Inspect
`eventMessages` in the successful `verified.json`. The rebuilt receipt's hash can differ
because its paths are local to the guest. The synthetic host checks in
[`test_offline_msi.py`](test_offline_msi.py) exercise failures in the tool,
receipt, DLL and assembly checks. A native guest run is still required.

## Archived inputs

| Revision | MSI version | Original Windows run | Disc directory under `local-1213/checks/` unless stated |
|---|---|---|---|
| `77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e` | 0.2.1948 | [49057694082](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49057694082) | `msi-offline-02` |
| `dab7a4d5637924fb013f96e0e300b31bbb11ae06` | 0.2.1965 | [49061683255](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49061683255) | `msi-control-prep` |
| `db0ade092c6d1b91a3b24a41c5075acbea7eb93c` | 0.2.2020 | [49082302786](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082302786) | `msi-control-prep` and `msi-control-prep-repeat` |
| `25221fec504d627563d0a3a29d1b8dc0cbdf080f` | 0.2.2028 | [49085539906](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085539906) | `msi-control-prep` and `msi-control-prep-02` |
| `c4612411aa52b1e4f570326342305e8452f4096e` | 0.2.2038 | [49088344105](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49088344105) | `msi-control-prep` and `msi-control-prep-02` |
| `473eca1e0359b33561aef7531243c9dc78895991` | 0.2.2061 | [49107388850](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49107388850) | `msi-control-prep` and `msi-control-prep-02` |
| `659dcc94dbef2d72ad33e375680aad1db17186ba` | 0.2.2071 | [49117965633](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49117965633) | `msi-control-prep` and `msi-control-prep-02` |
| `6d89e7d45497f7c485250cc57811d31cc8cd56e1` | 0.2.2079 | [49124042397](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49124042397) | `msi-control-prep` and `msi-control-prep-02` |
| `fea47882d9e42d8743e26b331e1b099eb1ec18bf` | 0.2.2091 | [49133086402](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133086402) | `msi-control-prep` and `msi-control-prep-02` |
| `e1b3b728279c123a30ac6ce01f2177bb688e5f4d` | 0.2.2105 | [49143866743](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49143866743) | `msi-control-prep` and `msi-control-prep-02` |
| `e9d077f76a81cac14e33350b6c82d2c8d582cb66` | 0.2.2113 | [49148595470](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49148595470) | `msi-control-prep` and `msi-control-prep-02` |
| `78c476695b51adba2a429bcdaad1e8462fb63ecc` | 0.2.2126 | [49155964828](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49155964828) | `msi-control-prep` and `msi-control-prep-02` |
| `600e58ab6a2d083fbb72faaf840f9a3d32cbd976` | 0.2.2135 | [49163137600](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49163137600) | `msi-control-prep` and `msi-control-prep-02` |
| `1782c07f84f89d880aa7639234373b7d5db6f225` | 0.2.2138 | [49165586120](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49165586120) | `msi-control-prep` and `msi-control-prep-02` |
| `b38fec328663985b84575b55d61cb08c5c904332` | 0.2.2155 | [49176426708](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49176426708) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `9153d990cc4868b043839c9288f9c14f4ef56579` | 0.2.2162 | [49180824338](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49180824338) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `49418a6fdc5cf8088b27f03eabd72e73af66c2fe` | 0.2.2167 | [49184114237](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49184114237) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `a83ecf87cebfabf171644a777eec9df0002b400d` | 0.2.2171 | [49188169317](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49188169317) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `49860d2b5153e6279359a7bc939666a216916aef` | 0.2.2180 | [49199006134](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49199006134) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `635d0c64ed1022f2ad0df6ce4316b3325ba34e7e` | 0.2.2182 | [49204292318](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49204292318) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `d1ef8a39f8e51c0bc53666b2eacb09e37447d722` | 0.2.2184 | [49207878212](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49207878212) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `0b717dbc23217861094403bd0d29c20d08ca4e2e` | 0.2.2187 | [49214251320](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49214251320) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `0c18cca72fdcdac1ca9908f3b77394f2d7177c62` | 0.2.2189 | [49219571881](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49219571881) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `01d419856ec34dfb4d6ad291c8882dbc5d7aa67f` | 0.2.2190 | [49222593780](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49222593780) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `edbe202430b4232cd4c49c5e3728d214f0820b07` | 0.2.2197 | [49235706885](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49235706885) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `f20c4f99ec6b2361dfea179085f974b7c0ea2eac` | 0.2.2209 | [49284650505](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49284650505) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5` | 0.2.2217 | [49296623346](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49296623346) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `7fb475ba29d8080d4d36cf66206a2e1b81611cf0` | 0.2.2222 | [49318156984](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49318156984) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `567c847299727fc1e7bd24791f043bf2f77c0102` | 0.2.2231 | [49343428738](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49343428738) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `00ef48f4fca976135323ff8f360a69aab3244cb1` | 0.2.2237 | [49368723206](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49368723206) | `local-1214/checks/msi-control-prep` and `msi-control-prep-02` |
| `bb98cf11ca2b64e9f710f77fe8d7f1dbee013170` | 0.2.2255 | [49470142472](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49470142472) | `local-1214/checks/msi-control-prep` and its `repeat` subdirectory |
| `37a79e7706d19b9ec4c5e167e1f9dca2fa01c917` | 0.2.2264 | [49513191776](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49513191776) | `local-1215/checks/msi-control-prep` and its `repeat` subdirectory |
| `2d37d9187c717f32d2100b5fd269165bedfc8515` | 0.2.2269 | [49523445209](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49523445209) | `local-1215/checks/msi-control-prep` and its `repeat` subdirectory |
| `58d546665ad7dd1b74c445563b025ea3dc1974db` | 0.2.2273 | [49532569373](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49532569373) | `local-1215/checks/msi-control-prep` and its `repeat` subdirectory |
| `f6ca516cc64acf0c6591f03946548c9c3cc12851` | 0.2.2277 | [49539238070](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49539238070) | `local-1215/checks/msi-control-prep` and its `repeat` subdirectory |
| `83b43f00850439d494ff33454609e686cacbaa27` | 0.2.2302 | [49690458492](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49690458492) | `local-1216/checks/msi-control-prep` and its `repeat` subdirectory |
| `ebfbe9f5d7c3e378711365d47216f0a448ed8cdc` | 0.2.2307 | [49699946393](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699946393) | `local-1216/checks/msi-control-prep` and its `repeat` subdirectory |
| `9bd98eb0b94a4d401a4d246d66b240247d0b6395` | 0.2.2313 | [49710372592](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49710372592) | `local-1216/checks/msi-control-prep` and its `repeat` subdirectory |
| `bc7b7918849bf5d16f182fd3b583315599b774b5` | 0.2.2335 | [49845639446](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49845639446) | `local-1216/checks/msi-control-prep` and its `repeat` subdirectory |

All controls use the same verified PowerShell bootstrap. The first two predate the
independent event message comparison and reuse the original message DLL.
Preparation verifies the archived Python driver from Git commit `54b2613e`
for 0.2.1948 and `53c8d1c9` for 0.2.1965 against each original disc's
driver digest. Omitting `--revision` during preparation or the value after
`--msi-only` on the supervisor retains the 0.2.1948 control.

For 0.2.1965 the payload, linked and final archives matched the
[retained Actions checksums](../../../../docs/rust/candidate-dab7a4d5.sha256).
The MSI and receipt in both installer archives were byte identical.
The host restored the 1,965-commit first-parent history, matched the
original packaging recipe and compared the input disc with the staged files.
The supervisor prepared the seed and returned `guestStarted: false`.

| 0.2.1965 input or expected output | SHA-256 |
|---|---|
| `msi-inputs.iso` | `d3b77f655ad85cf6934e76ed570908fc8e63e92fe84c5b4b8987475c7d90b9be` |
| `files/inputs.json` | `09e206567bace801af6e9548e63699560e1dc8532ce1f35346623c6af97386bd` |
| Expected `prototype.msi` | `3e5a4490672dc6015ab6a664a424b008bf5df647857e415df917db96730d40ce` |
| Expected `build.json` | `0a75f092a6e7fee82c5d37e9a3259c9164e2f555a9df324e026c43bb502db1e3` |

### Preparation at db0ade09

The host verified the three archives against `local-1213/verified.json`.
The original link output and the final private archive contained identical
MSI and build receipt bytes. `msi-control-prep/archive-verification.json`
records the Actions run, artifact IDs, outer hashes and selected members.
Both preparations restored the 2,020 first-parent commits, matched the
packaging recipe and produced identical 543,496,192-byte discs. Each
`media-verification.json` records all eleven files after ISO extraction.
The [supervisor](../offline/windows/guest_vm.py) prepared the provisioning
seed in a temporary directory. `msi-control-prep/supervisor/preparation.json`
records `seedCreated: true` and `guestStarted: false`. These host checks
leave the native message, process guard and installer builds open.

| 0.2.2020 input or expected output | SHA-256 |
|---|---|
| `windows-payload-x64` archive | `255a930f2bb81cf39e855544100fde14d48625d5827414252570e48d5a08e78c` |
| `windows-linked-x64` archive | `9bf0d157c3f3bd471352c08c13a500b472936b84c183cdc63f71792405bf5aca` |
| `private-rust-msi-x64` archive | `c1556d44a795e1bd6cbd14a33881ca40c9f93a69064b2c6d1b6308fd06d238ff` |
| `msi-inputs.iso` | `348ec92034ab175dfc9ad5aee19dcc32252fc40a107d70adf78461e8516051ef` |
| `files/inputs.json` | `d2aaa132edf4bd27b53997bd3cfe980423e1bbf2b606f0e83fc397c948e1b05f` |
| `files/offline_msi.py` | `b006df90a773cb728cbc4be488133360f57d3d2d864bc51a082945934c8a938c` |
| Expected message DLL | `1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54` |
| Expected `prototype.msi` | `ded150b017587025b22377d5508722cc8325274c4825933d5f4751df4de0b478` |
| Expected `build.json` | `82a4e08541c7c848f75b06dcf3d0829c93e9f42db72963cc7750bca58aeacdc9` |

The host retrieves this driver from `03eafac939d8b83bbb40a11d2222d757bd4d3f46`
and verifies the hash above. It still checks all three message tools
when replaying this disc. Only 0.2.1948 and 0.2.1965 predate the
independent message resource build.

### Preparation at 25221fec

Use the driver from `38239d22a85fc8545898a0f0ec8a5ebdf09ad841` to
reconstruct the same disc. Check the archived Python driver against
`2795efe3caed77264f9f77ce4cea05ac9e688a8749441eb931de735e8563526a`.

The host matched the x64 payload, link output and private installer archives
to the three records in `local-1213/verified.json`. Both installer archives
contained identical MSI and build receipt bytes. The private archive's
`SHA256SUMS` also covered `companion.zip`. See
`msi-control-prep/archive-verification.json` for the individual digests.

Both preparations restored the 2,028 first-parent commits, matched the
packaging recipe and produced byte-identical 543,401,984-byte discs.
Each `media-verification.json` compares all eleven staged files with the
files extracted from that disc. The supervisor verified the installation
ISO and assembled a temporary seed. `msi-control-prep/supervisor/preparation.json`
records `guestStarted: false`. Native assembly still requires the separate
Windows run below.

| 0.2.2028 input or expected output | SHA-256 |
|---|---|
| `windows-payload-x64` archive | `195dbc5bcd063212e68894a0143815224c8e28647a0b5cba18a90c04cda3694c` |
| `windows-linked-x64` archive | `412d7102e7f81a18b49b1b1e41f4da289207c35d225a5c77b729f93cab709aef` |
| `private-rust-msi-x64` archive | `a205a4cae61428ee9827a4d6198f0b80c34ad2a011147641fb2839bbb083efb3` |
| `msi-inputs.iso` | `a8aa178e3f313f34ff9cce19ba8f7b59f0fee6e5438143b7d5fc699f51569d2c` |
| `files/inputs.json` | `2781d2cb23253ae265770ff15cce50af3cadc0957755aaa6180c6933e1d3afef` |
| `files/offline_msi.py` | `2795efe3caed77264f9f77ce4cea05ac9e688a8749441eb931de735e8563526a` |
| Expected message DLL | `1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54` |
| Expected `prototype.msi` | `92a0b51e245eb3c1164b2f17d17afda93b31ac6c6159615e0901cd45e7b276ee` |
| Expected `build.json` | `5c26c75ff69a6d431bbb7f3e41216257b464992bcf9cf4d3467846b706959c14` |

### Preparation at c4612411

The archived Python driver comes from
`a3326b356d98a70796e03bc98aa1f1704d370907`. Its Git object matched
both staging directories and the recorded SHA-256 below.

The three x64 archives matched the Actions digests in `local-1213/verified.json`.
The original link output and the final private archive contained identical
MSI and build receipt bytes. `msi-control-prep/archive-verification.json`
also records the verified companion digest.

Two independent preparations restored the 2,038 first-parent commits,
reproduced the packaging recipe and produced byte-identical 543,453,184-byte
discs. Both `media-verification.json` reports cover the eleven staged files
and their copies extracted from the respective discs. The supervisor verified
the Windows ISO and created a temporary seed. Its `preparation.json` records
`guestStarted: false`. The native message DLL, guard and installer builds
remain separate Windows checks.

| 0.2.2038 input or expected output | SHA-256 |
|---|---|
| `windows-payload-x64` archive | `a81220e8d57d87f8bef9a75faee1a3d352b5cac3b86d46883ab39f09d35705e3` |
| `windows-linked-x64` archive | `f5af678d6720ce5a86c0b5e0742cff796deeacf489305d2929433e7b35d51a5a` |
| `private-rust-msi-x64` archive | `da6a7160714a14136c3e0996285f3f97d59394af4028e734151cff0cf2abcc63` |
| `msi-inputs.iso` | `62b6f520685a70bb25d45443b23fa66400c5286583dbd239a1c16b62c08c283a` |
| `files/inputs.json` | `bee9938cd23ca0787605ed4fb2b48390440d7917a002e4903ae073fd5f02c47e` |
| `files/offline_msi.py` | `fc9eb35a42ca38eb2637d400ef8e9161bac731dfb432f2671283a351eed8c08a` |
| Expected message DLL | `1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54` |
| Expected `prototype.msi` | `34542dcd5042228679fcdee4e6214af3bcf6baddb250232ff1f9291c2ef63025` |
| Expected `build.json` | `2d00d3e21ef2622c44e65486a999eec33c826ca51db7a7d1c233e4629d36b3f9` |

### Preparation at 473eca1e

The original link output and final private archive had identical MSI
and build receipt bytes. The two independent discs matched byte for
byte. Each extracted tree matched all eleven staged files. The host
verified the original tool inputs and Windows ISO and created the seed.
No guest started during these checks.

| 0.2.2061 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `97281e97690e507214307dfcf1b1c2c9546385c7b6bd323e34a85c90ba4c1bb9` |
| `files/inputs.json` | `dcd92754a0d41247afda7053bcb0d49cef61a42aff00abc52321aac5037da203` |
| `files/offline_msi.py` | `89ea14f51b42952958d0fe9e39ea3dedddf8507d4671bb3b8782106cf0e62922` |
| Expected `build.json` | `deefd0c5d1e5738edd46cb9e20ce05ece610cb821e183d0c6f7f5ffa712d8567` |
| Expected `prototype.msi` | `f4a842449db2161cc81f61820bf632ced814568ce71a030519627c32d4ba65fe` |

### Preparation at 659dcc94

Both native linker outputs matched the final installer and receipt
bytes on their respective architectures. The two independent x64
disc assemblies matched each other and their extracted trees.
The host prepared and verified the seed without starting a guest.
Use the [original archives](../../../../docs/rust/candidate-659dcc94.sha256)
and `145f6436` for the previous 0.2.2061 preparation driver.

| 0.2.2071 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `214b5d07a9172601e22614d08c32a7e87e80a8156d7bc99272b8c5497f7e4f97` |
| `files/inputs.json` | `4f07ce9ea44fa54a5211cef729e34a9fb4c73575d8303c49637aae47fd02ac88` |
| `files/offline_msi.py` | `2c9bbb0a59f3a343cfa06f69153cfeedaebd5dcfc4853b0faad1872769ab3626` |
| Expected `build.json` | `804c632152c5ceecdb6d68b108b3f398ab2eb7886c95a2f4b855ab19651e27cb` |
| Expected `prototype.msi` | `db397beb6b479c40d77eb9a27e611b535df881aeae8eb0ef160180c01560c4e3` |

### Preparation at 6d89e7d4

The x64 and experimental ARM64 payload, link and private installer archives
matched the six digests in `local-1213/verified.json`. On each architecture
the linked MSI and receipt matched the final archive byte for byte.
`msi-control-prep/archive-verification.json` records the individual hashes.

Both x64 preparations restored 2,079 first-parent commits and matched the
packaging recipe. The two 543,729,664-byte DVDs and their manifests were
identical. Each `media-verification.json` covers all eleven files after
extraction. Replaying the 0.2.2071 driver from `592a03e5` also reproduced
its archived DVD and manifest byte for byte.

The supervisor prepared a 160 MiB seed and recorded `guestStarted: false`
in `msi-control-prep/supervisor/preparation.json`. Check the native MSI
and receipt independently in the fresh x64 guest below.

| 0.2.2079 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `9c9e5174c156d012017e26601d98c5656562d4bb3cb9f3b7c6ce3ac958defd0f` |
| `files/inputs.json` | `211013e31ad3878d8bdb627bcb1013362c2dae1c00e1ad9dab3a86e1d138be7a` |
| `files/offline_msi.py` | `15d87ad28b8b0ab74c0a5d93d3fbfde175e447d4df2be89a754bf84a38147a6d` |
| Expected `build.json` | `f6c4edd01a755510fd94ebbda2750ebe5bff298a3c18df798ad38070dec62874` |
| Expected `prototype.msi` | `9f0f98d88a82a4e2a241e463c921f431224718429c3c1255a6089bb108dae039` |

### Preparation at fea47882

The six Windows payload, link and private installer archives matched
`local-1213/verified.json`. Both x64 and experimental ARM64 retained the
same MSI and build receipt from link to final packaging. The file hashes
are in `msi-control-prep/archive-verification.json`.

Both x64 preparations restored 2,091 first-parent commits and matched the
original packaging recipe. The two 543,795,200-byte DVDs and their manifests
were byte-identical. Each `media-verification.json` covers the eleven files
extracted from its DVD. The archived Python driver from `17b251ea` and the
PowerShell bootstrap matched the original 0.2.2079 copies.

All 16 host tests for the driver and seven MSI readback tests passed.
The supervisor verified the Windows installation ISO and the new DVD,
created the seed and reserved 160 MiB for results.
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The native x64 link and comparison of both outputs remain separate checks.

| 0.2.2091 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `5f1326ae8681d551720b53ef31961f6194f6ab2b6df6719e157b9b50d7c11978` |
| `files/inputs.json` | `d64d58703d1a7fe81fdb2f62f235cba6a09ac32b8f0226fb4563c3157c769554` |
| `files/offline_msi.py` | `91246ec972afd1b1c6b7b544c06a5c84576747ca12914c2d8603345c3eb4b283` |
| Expected `build.json` | `e34bd4e2a93f5d36c37b2caadb23d2f84dfa96d09ab1003eef45cb6d1a5dcf5f` |
| Expected `prototype.msi` | `336ec78f1923bd391c70d41b97f5ca0269cd4b141536ff4868e4df1c9af398bc` |

### Preparation at e1b3b728

The six Windows payload, link and private installer archives matched
`local-1213/verified.json` for run `49143866743`. Both x64 and experimental
ARM64 preserved the linked MSI and `build.json` through final packaging.
The SHA-256 of `msi-control-prep/archive-verification.json` is
`8c0ea0dc9dfdcf3c9bd45aa71ddac2cd76796863b0e12a5d2db2094cc84f8ff9`.

Both x64 preparations restored 2,105 first-parent commits and matched
the packaging recipe. The two 543,895,552-byte DVDs, input manifests
and `media-verification.json` reports matched byte for byte. Each report
records all eleven files extracted from its DVD. The archived driver
from `4d0b75d2` and the PowerShell bootstrap matched the 0.2.2091 disc.

All 16 driver tests and seven MSI readback tests passed on the host.
The supervisor verified the pinned Windows ISO and the new DVD, created
the seed and reserved 160 MiB for results. The receipt at
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The native x64 link and comparison of both outputs remain open.

| 0.2.2105 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `1112a394ae102a319991e26cadd69b14c171afc4aefd8710de2ce5333f5aeeed` |
| `files/inputs.json` | `bae2fa556b6022d7b67c063ab058a3bf12e5766167ad7d89446c58ba3a6f478d` |
| `files/offline_msi.py` | `69d248cbf90468b1d3209030539afbc347cf5b6670c0cca921b252187549fb5c` |
| Expected `build.json` | `1cba27fe127511e1e3dbae145dac8a38c25212122bc004ca4992ddf4ec9d74a3` |
| Expected `prototype.msi` | `1a263af41c2614bbeb4f03547511878298de8d781f532b220acd8e55349700b3` |

### Preparation at e9d077f7

The six Windows archives matched `local-1213/verified.json` for run
`49148595470`. Both x64 and experimental ARM64 preserved the linked MSI
and `build.json` in the private installer archive. The SHA-256 of
`msi-control-prep/archive-verification.json` is
`8497690f225f4911d1c8edb8c0868a413cc351856e2f15cc15ec34ca42421b3e`.

Both x64 preparations restored 2,113 first-parent commits and matched
the packaging recipe. The two 543,940,608-byte DVDs, input manifests
and `media-verification.json` reports matched byte for byte. Each report
covers all eleven files extracted from its DVD. The Python driver from
`a3c6add5` and the PowerShell bootstrap matched the 0.2.2105 disc.

All 16 host driver tests and seven MSI readback tests passed. The
supervisor verified the Windows installation ISO and input DVD, created
the seed and reserved 160 MiB for results. The receipt at
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The native x64 link and comparison of both outputs remain open.

| 0.2.2113 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `0a4b814b65dd6be956e1ae32f926bd859b7f37ff3b713bc58970041d34f4bc78` |
| `files/inputs.json` | `aa791562677d252c9fa8d56be17769c1afd539a156c61050c5bf14c5c8e29ac3` |
| `files/offline_msi.py` | `a7b7345d1643583b36de71069a116b77b28477d6ad46394bec93f2dfef68783a` |
| Expected `build.json` | `9e99f16e20e01446173fa4d0f64207f297b448003136dac407f672bc24f3f7fd` |
| Expected `prototype.msi` | `3e2620d2841a992c546948c064f1fd6485b99cc7c48c135f8e825ffca537b140` |

### Preparation at 78c47669

The six Windows archives from run `49155964828` matched
`local-1213/verified.json`. Both x64 and experimental ARM64 preserved the
linked MSI and `build.json` in the private installer archive. The SHA-256
of `msi-control-prep/archive-verification.json` is
`130cd7881167b3dedb88cc2f93da031be2e1102b484b63b3c51fa37da19fdb24`.

Both x64 preparations restored 2,126 first-parent commits and matched
the packaging recipe. The two 544,075,776-byte DVDs and all eleven files
extracted from each matched byte for byte. Both `media-verification.json`
reports have SHA-256
`f7ac9af9a75e27a7b7aa02643fd10f2f707810f03109e2ad1231edb1aea00e32`.
The Python driver from `2ed77f70` and the PowerShell bootstrap matched
the 0.2.2113 disc.

All 16 host driver tests and seven MSI readback tests passed. The
supervisor verified both ISOs, created the seed and reserved 160 MiB
for results. The receipt at `msi-control-prep/supervisor/preparation.json`
records `guestStarted: false`. The native x64 link and comparison of
both outputs remain open.

| 0.2.2126 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `14a898047693da43982bb591c5670220e5da7732734bbc3c02aca5fa2a40f9a3` |
| `files/inputs.json` | `533499948e4733c04d2c9103b945f6671368ac065c5d5cf9474ddbae7f3b2b56` |
| `files/offline_msi.py` | `5fbadd5e0df2858a2e08d721d052dfc139d15368b78e2ff01809dd804b31b9fd` |
| Expected `build.json` | `657e833b8b7aa1775f9fdd6796698603bb5d89afdab0926a0b816e02bafe8a46` |
| Expected `prototype.msi` | `8940705b9e5768ab763f31792cf963aecba2abbde03c9d86372401116d06cfbc` |

### Preparation at 600e58ab

The six Windows archives from run `49163137600` matched the local
Actions records. The private x64 and experimental ARM64 installer
archives retained the linked MSI and `build.json` for each target.
The SHA-256 of `msi-control-prep/archive-verification.json` is
`72d5b81af0a71b6fe99340b33ecf41323838efc12b06c11617d9c35e0c916dad`.

Both x64 preparations restored 2,135 first-parent commits and matched
the packaging recipe. The two 544,174,080-byte discs and all eleven
files extracted from each matched byte for byte. Both
`media-verification.json` reports have SHA-256
`edfc88bed697523d374b57651cace9edb2b7277593dfe0af60a50774dc002391`.
The Python driver and PowerShell bootstrap from `a31f91a4` matched
both previous 0.2.2126 stages.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified both ISOs and prepared the seed and 160 MiB
result volume. The receipt at `msi-control-prep/supervisor/preparation.json`
records `guestStarted: false`. Native x64 assembly requires a separate run.

| 0.2.2135 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `b43e905a28ca5d74d86ae4d46d2faf5f2a18c10dc6141cd55da0d3b54222c852` |
| `files/inputs.json` | `78b103b8e59cdb10152f78838ef7890cf21ffc030fec3eba79ff850d6456dee4` |
| `files/offline_msi.py` | `896a54a4d0c38be6a8b8704e690e346939940ff21ffd9929cdc271f406b18f4d` |
| Expected `build.json` | `ea8c97eff375ee9517efb5baa2151d9837ca0e25ee75fbf03bb916cc1509af35` |
| Expected `prototype.msi` | `49ede02d96ffcfff25fec79dc1e3bb4da9578a1a0bc3c4e0ad0e589485d1a256` |

### Preparation at 1782c07f

The six Windows archives from run `49165586120` matched the local
Actions records. The private x64 and experimental ARM64 archives each
retained the original linked MSI and `build.json`. The SHA-256 of
`msi-control-prep/archive-verification.json` is
`f77780c3596027923d7c5ccbf94dc52b265dd6820c90892b8b0a301bf753889d`.

Both x64 preparations restored 2,138 first-parent commits and matched
the packaging recipe. The two 544,186,368-byte discs and all eleven
files extracted from each matched byte for byte. Both
`media-verification.json` reports have SHA-256
`835ae37537f211904234f0ee9f3ae315bfda9005a26424b47afb2691f4cee0e6`.
The Python driver and PowerShell bootstrap from `c9b51532` matched
both previous 0.2.2135 stages.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified both ISOs, prepared the seed and reserved
160 MiB for results. The receipt at `msi-control-prep/supervisor/preparation.json`
records `guestStarted: false`. Native x64 assembly requires a separate run.

| 0.2.2138 input or expected output | SHA-256 |
| --- | --- |
| `msi-inputs.iso` | `5effceb3405c0f9daf986d55c1433c32b18ba8f24113c21cc73a618dd60be10d` |
| `files/inputs.json` | `e90ae146675a7853de4238ba7acf31885711624eef65ad7075c624ba12551152` |
| `files/offline_msi.py` | `6437ef49e4b3881fa5ca1eb5b18766277652a664dacacbf762eb1f9959593216` |
| Expected `build.json` | `8e56f4079ec9b780fa537f24dd777f1dd0b633a4c4b134dad0beee155c461177` |
| Expected `prototype.msi` | `0b0e801015e94bb67c4ef488862fba78ac662a3244bc002259a0d2121265aa5a` |

### Preparation at b38fec32

The six original Windows archives matched `local-1214/verified.json`.
Both the x64 and experimental ARM64 packages retained the linked
installer and build receipt. The two x64 preparations replayed 2,155
first-parent commits. Both 544,268,288-byte discs and all eleven extracted
files matched. The 16 MSI host tests passed. The supervisor verified
the installation and input media and reserved 160 MiB for results.
The expected output hashes below are from Actions. Native assembly
requires a separate guest run.

| 0.2.2155 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `a73da67b896d3f6d345db51bd47732f69e23a1378bffcc6d4591ff5bfc3aa2c3` |
| `media-verification.json` | `5b97a539524435cce99ea78bb745883f8ecff13cb8ab2ecf09e85612a50a3806` |
| `msi-inputs.iso` | `e5a9cd30f4b4d65f5c85ad6f60390ed3c044a77f84b5ffadcb25dcaa097c73dc` |
| `files/inputs.json` | `4fe0c37dd5d2b4d2835c01f4f4ea3046ca13907aade80b79d3059f3e1d185dcb` |
| `files/offline_msi.py` | `c7f8111caff2168cd70c01683af21bf94ed5818d58e217ed6e05cff14729ea1d` |
| Expected `build.json` | `cd7ca2498486a7084c60c6ea93b1fce918855d79cc59ff88cec589e5814940d6` |
| Expected `prototype.msi` | `116bdbdfbd2d81967ffa9fd83a7a0f38fdb0c66d7e18cae2469662caaee25199` |

### Preparation at 9153d990

The six Windows archives matched `local-1214/verified.json` for run
`49180824338`. Both the x64 and experimental ARM64 packages retained
the original linked MSI and `build.json`. Both x64 preparations restored
2,162 first-parent commits and matched the packaging recipe. The two
544,309,248-byte discs and all eleven files extracted from each matched
byte for byte. The previous 0.2.2155 stages retained the Python driver
and PowerShell bootstrap from `b8d4956e`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD, prepared
the seed and reserved 160 MiB for results. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly still
requires a separate Windows x64 guest.

| 0.2.2162 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `e37e24b2204dac9d292eb7a15d48f4d2271692041ee8993bcc7fc0f5c3863cd7` |
| `media-verification.json` | `092659701c905dcdc3e01207f1486d1fdde028dc5f4189827daef577a1cb45b5` |
| `msi-inputs.iso` | `cbaafca6cf6eeebab1c0838178123d18fd2468fb5cd70d49e6f43d0ff4e92f91` |
| `files/inputs.json` | `b4951e24b674eb72664a5811448616cc1500b83ba44080db6262d758a4d13163` |
| `files/offline_msi.py` | `a8e520619d9c4ebe6fbd9de28b3aaeb3d85d21d51f5fc1ef2d5d3912c96601d9` |
| Expected `build.json` | `d2fb2e693622b14941cdea684618eba8353c55d54493b74bc593a548dec50b00` |
| Expected `prototype.msi` | `678141baf7478b1caef8b80355dac2f57f6ab6e4270af1cd9dccd23a426bfe13` |

### Preparation at 49418a6f

The six original payload, link and private installer archives from
`49184114237` matched `local-1214/verified.json`. Both x64 and experimental
ARM64 packages retained their linked MSI and `build.json`. The two
independent x64 stages restored 2,167 first-parent commits and matched
the packaging recipe. Both 544,331,776-byte discs and all eleven files
extracted from each matched byte for byte. The previous 0.2.2162 control
uses the original Python driver from `cc122510`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly still
requires a separate Windows x64 guest.

| 0.2.2167 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `5701d8cc6222fbec729457a39bfc6f7f1eb2a20d3f5946845f83ac2bcfd3d14c` |
| `media-verification.json` | `be83b7ac223afb901a69c1102c66f245072765c0ab497637f6f1b28632e01cc2` |
| `msi-inputs.iso` | `983feed5d8b8aa9f036a1ea055ca38e67790567c4f8ff4aa25d412a5037d65ce` |
| `files/inputs.json` | `ceb0385a03a4e923a2a9a5ff0253c89a6240b227393eceaf2a8c0d8341c6ed56` |
| `files/offline_msi.py` | `58971e256b02ca8616173918f6f2f1ad8b8c694a68e5b56ad9d7c4f15ba20553` |
| Expected `build.json` | `06dfd8b5131a328bb2507de301cf9bfe567752c67d80136012b93223d81cacdb` |
| Expected `prototype.msi` | `07e8d4aaa8f9ed35f0a6e76e587eaf07de5b32be3a7d0db1cc2ddfd9858203d9` |

### Preparation at a83ecf87

The six payload, link and private installer archives from `49188169317`
matched `local-1214/verified.json`. Both x64 and experimental ARM64
packages retained their linked MSI and `build.json`. Each x64 preparation
restored 2,171 first-parent commits and matched the packaging recipe.
Both 544,354,304-byte discs and all eleven files extracted from each
matched byte for byte. The previous 0.2.2167 control uses the archived
Python driver from `96b38f81`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly still
requires a separate Windows x64 guest.

| 0.2.2171 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `4c829eeed4f435fbbfe3384d069f7b012dcf053ebcaf1a710dbd0d68c81c8453` |
| `media-verification.json` | `1085bf1521f6bd41c647e802a5790e1a3ae50bb5d7d11c07a797756eb4e1a87f` |
| `msi-inputs.iso` | `cba5b5e942b0956d3a5e9a6b3ade1792c0057467ab30362ef7cc6c692c0f8579` |
| `files/inputs.json` | `d062f758b0416c4c3ec3ef979531ec8ebba459a2e1c364b3319b598261167c7e` |
| `files/offline_msi.py` | `eeac4039cdab7109e6992c076020de7cfeb6fffe403bc01e0c7862ccc5c8cde4` |
| Expected `build.json` | `3705912c301d2b26c9d53b89304a5ac58266df1992ac24a1d0117b550c336423` |
| Expected `prototype.msi` | `d57c30065bd5606d9ba42bbbcb37ee61ef6ed08e80a47b1a8906587f223f67f4` |

### Preparation at 49860d2b

The six payload, link and private installer archives from `49199006134`
matched `local-1214/verified.json`. Both x64 and experimental ARM64
packages retained their linked MSI and `build.json`. Each x64 preparation
restored 2,180 first-parent commits and matched the packaging recipe.
Both 544,448,512-byte discs and all eleven files extracted from each
matched byte for byte. The previous 0.2.2171 control uses the archived
Python driver from `d1fdd7b9`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly still
requires a separate Windows x64 guest.

| 0.2.2180 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `de50aa8e8e71881d0bb54c68bbb3a7d43422c467e16f3084483078eb46ccf932` |
| `media-verification.json` | `509220dc15842c9ecb7638f0bff1d3feea845640b67314820f7f2f6e3befbcf6` |
| `msi-inputs.iso` | `472218741fc583b2b1e6441dc95fa1699b2c038c08297ce1c3129a57b287bc99` |
| `files/inputs.json` | `cb4c767f3f8873936851c07479c515e0aeebdd80c9173c971e5197a9d9d96f8c` |
| `files/offline_msi.py` | `2574a35abf469a4ef5a727a3710f05f9e4c0d8cdeba0e6a008572a69bb84b66e` |
| Expected `build.json` | `b3eec54b33253dad02df51939dc1c7f416b83f218f7db8f758411c7f2f6fe76d` |
| Expected `prototype.msi` | `4d685d6ab6b5b2dfd0a3f9bfdc964d8520450a5bfccfafcf8c43376dfc74d0e0` |

### Preparation at 635d0c64

The six payload, link and private installer archives from `49204292318`
matched `local-1214/verified.json`. Both the x64 and experimental ARM64
packages retained the exact MSI and `build.json` from their link jobs.
Each x64 preparation restored 2,182 first-parent commits and matched
the original packaging recipe. The two 544,499,712-byte discs and all
eleven files extracted from each matched byte for byte. The 0.2.2180
control keeps the Python driver from `63751858`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly requires
a separate Windows x64 guest.

| 0.2.2182 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `6e546c4b7193274334f43fd772425beef891f06c3c4e41454d1891f8f0695a79` |
| `media-verification.json` | `fe15ec87ad66e8c07441cea2c38525cbcedaa3ac9f41a7156acaaf7e0c4387ca` |
| `msi-inputs.iso` | `7280f70ccfc580f66095538324f385eeedcd092719f3ef751675ca82cfe8bcd6` |
| `files/inputs.json` | `a10c243fdc0223f82dbbe2c5994e10fb68bdd5c581942c43bd02ccf6485bd8a9` |
| `files/offline_msi.py` | `bfd3e8f800613a9d53f69bc6451fd93323fcfd77ba69692f7f448e07c21324c6` |
| Expected `build.json` | `f0dcefc609f56b10876ddb0e7082add51b04d6286ec1a4542c87805e4ef9b0b5` |
| Expected `prototype.msi` | `2fcec40a1244a5147896d019207a124c7e61a807267922dfd501af16394adab4` |

### Preparation at d1ef8a39

The six payload, link and private installer archives from `49207878212`
matched `local-1214/verified.json`. Both the x64 and experimental ARM64
packages retained the exact MSI and `build.json` from their link jobs.
Each x64 preparation restored 2,184 first-parent commits and matched
the original packaging recipe. The two 544,536,576-byte discs and all
eleven files extracted from each matched byte for byte. The 0.2.2182
control keeps the Python driver from `7f442ca0`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly requires
a separate Windows x64 guest.

| 0.2.2184 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `2b6bf14625eeaeafae738a53399d1740f19a170245da6431648361b44082fa67` |
| `media-verification.json` | `36b16993ca56061c895b1571f1a082875451f0a8705d36c35de4f7515ff3f3e9` |
| `msi-inputs.iso` | `25beda0e79c4b1195c613a2eabd3c58904df1f55546337161023825b7cc2c73a` |
| `files/inputs.json` | `d94ef98fd6df651152afe1c8186b14fba20ec3f82d5e26f1dd60be2d5688e9cf` |
| `files/offline_msi.py` | `d03b02c6f0dfd638499d307922b39ccdcf929199555df5935906ba7f6751f423` |
| Expected `build.json` | `8d3f64d3278063eaf689aa21895e21e83ffaf98628c47e18d7b87ceb0a9c9986` |
| Expected `prototype.msi` | `2574e1fbbfdb9e5621acbecec777c693a329e02016dd524772c832f85b3f6287` |

### Preparation at 0b717dbc

The six payload, link and private installer archives from `49214251320`
matched `local-1214/verified.json`. Both x64 and experimental ARM64
retained the original MSI and `build.json` from their link jobs.
Each x64 preparation restored 2,187 first-parent commits and matched
the original packaging recipe. Both 544,563,200-byte discs and all
eleven files extracted from each matched byte for byte. The 0.2.2184
control keeps the Python driver from `1b0b2dc1`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly requires
a separate Windows x64 guest.

| 0.2.2187 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `b03e0072d9f244f04cc3983c22541fc481ea3462672385aaa38a0fa9bfcf3593` |
| `media-verification.json` | `7d18c0cab7c36bb2ee2f138ccaac93744d6c61597b199a84c9f49960240ccc96` |
| `msi-inputs.iso` | `b1c07e456f0c49fc630a9e60a08895d4486644ec96b1657f4dbb35eb77b9cf37` |
| `files/inputs.json` | `d96ed8719a27936ae58135477769fbf8aa1af987c6ac009b625d6557d7d7fcbb` |
| `files/offline_msi.py` | `792423e5c59eb55be9b3cb074a2eb3751c287425771f7d4b8818be20e9e2db4d` |
| Expected `build.json` | `ac8cfb4a5a5713a81b4d7a0e97eae3ea602cd79dd1cd7b81ae2ce283543698e9` |
| Expected `prototype.msi` | `6c63bfd236d2af043454635018578f0e340e6132ede32ea3081c8487d00e6146` |

### Preparation at 0c18cca7

The six payload, link and private installer archives from `49219571881`
matched `local-1214/verified.json`. Both x64 and experimental ARM64
retained the original MSI and `build.json` from their link jobs.
Each x64 preparation restored 2,189 first-parent commits and matched
the original packaging recipe. Both 544,595,968-byte discs and all
eleven files extracted from each matched byte for byte. The 0.2.2187
control keeps the Python driver from `3c6afdaf`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly requires
a separate Windows x64 guest.

| 0.2.2189 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `b0d34dd021d06bdd4aa343303b12c3c35bcbf2949c8525951b1e87e908f038d6` |
| `media-verification.json` | `46dffa70db33d34c32ca9bd738c39a0d0f224ba763aa9d635809a102796a447e` |
| `msi-inputs.iso` | `5e6700cc4d72b0c18d65dc91c5baddbf2d02fdcc2860636096a00e8ccee6d08a` |
| `files/inputs.json` | `95618831274573dbee6dc9fd1694f695938acaef13020a17ed85ba345352851c` |
| `files/offline_msi.py` | `95b06171d63d0f4e16d93a473ca9f7102b5fc76d1d11d7b4c8585263f9509a59` |
| Expected `build.json` | `b9012aa863328bcbfd94abbe83926aaba5b212c0d0eabaecea35c6b5c8281689` |
| Expected `prototype.msi` | `1e4a34aed91c951778fc864ab7327bb255d412a31d2d6ce95453bfe3deaf58db` |

### Preparation at 01d41985

The six payload, link and private installer archives from `49222593780`
matched `local-1214/verified.json`. Both x64 and experimental ARM64
retained the original MSI and `build.json` from their link jobs.
Each x64 preparation restored 2,190 first-parent commits and matched
the original packaging recipe. Both 544,598,016-byte discs and all
eleven files extracted from each matched byte for byte. The 0.2.2189
control keeps the Python driver from `64ac21d8`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly requires
a separate Windows x64 guest.

| 0.2.2190 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `45d7caca4396edf1e912a1f3aee5262b9d01e73b98d6d801ef902f32a8a0eb7f` |
| `media-verification.json` | `9306fde78270f1528347d113cdad937b390b8a3daed0448c1f223d08241892f7` |
| `msi-inputs.iso` | `f60fa422fab90884c70677b829a2ec93818cf2f9366a653a5a98c0588726f56c` |
| `files/inputs.json` | `480eedf43e50e3252a052ee40817b3a4fdaea60826e3a2ffe5fd0b9be59c0f82` |
| `files/offline_msi.py` | `c3961b2ff09a9761d1de0f4a5143ea6db3625a982cf58379a4a857e2e4094dd2` |
| Expected `build.json` | `067434adee35927156f2b452d966bf744efb74ca188d462e179c67928b3e175f` |
| Expected `prototype.msi` | `ca0b2e8d84886c86623f3b89a1afea90d052b1500c26a166a339c48654404c37` |

### Preparation at edbe2024

The six payload, link and private installer archives from `49235706885`
matched `local-1214/verified.json`. Both x64 and experimental ARM64
retained the original MSI and `build.json` from their link jobs.
Each x64 preparation restored 2,197 first-parent commits and matched
the original packaging recipe. Both 544,649,216-byte discs and all
eleven files extracted from each matched byte for byte. The 0.2.2190
control keeps the Python driver from `5399dd97`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor verified the installation ISO and input DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The expected outputs below come from Actions. Native assembly requires
a separate Windows x64 guest.

| 0.2.2197 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `5b8f9825a2a221b54440a874544afc9746f51aa0321f2538071f252978ee85ce` |
| `media-verification.json` | `d6da3075def82fc0b09d0430bbedf5a46b7a585b677f43e5c31cb8097eb41f7b` |
| `msi-inputs.iso` | `3f9b7882ef08de08032e8a70014fa17a1180e69aa0137bd7a04eab788d7a5b8c` |
| `files/inputs.json` | `f1202f6814fa14e01b6c8edad91e37b3ed90a67984338a99340380a8edb639a5` |
| `files/offline_msi.py` | `fd7001e659f5cd5b14c6b8a62ddd760390ebde1014a15e1076bf377654dddb69` |
| Expected `build.json` | `346854f4e55842092d9453bf3d01008829426ab96a0d7ee4be6ee64be396a655` |
| Expected `prototype.msi` | `9b109526059c8dfd1eb2c5215cbd59a2e491d0886f4eb2c174f52e83f126ed4c` |

### Preparation at f20c4f99

The six original payload, link and installer archives matched the
[Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49284650505).
Each final x64 and experimental ARM64 installer retained its linked
MSI and build receipt. Both x64 preparations restored 2,209 first-parent
commits and reproduced the original packaging recipe. The two
544,737,280-byte input discs and all eleven files extracted from
each were byte identical. The previous 0.2.2197 disc uses the archived
Python driver from `c14ddb12`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor checked the installation ISO and DVD and prepared a
seed and a 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
The original Actions outputs below still require a native MSI comparison.

| 0.2.2209 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `965868d4e4626126e77a14d2dd8d30e46905aa598e7b86e2e1273f59380e3264` |
| `media-verification.json` | `447e2c3e0d4389c3fc228c066c6c90cbf68fc23fd1b4a680322823f84940bcb4` |
| `msi-inputs.iso` | `5466fbb8e82fb3b5d82fbb8a70f8d6de7a820a68a0d86c4b9146ee967f207d52` |
| `files/inputs.json` | `89246b8ab5cc476770ed941b10041478939726dfd98276941901519dda388f59` |
| `files/offline_msi.py` | `8aaf939b76773c604f8d59498b6d27a2ea90edc5761e2551d38c674493476da3` |
| Expected `build.json` | `737649bd5d50d7d9580fecc8b074801d5fbc190f5cfbb435aa91adb36016f2c3` |
| Expected `prototype.msi` | `b2d79a9e682eb2915e45551d81fb2dbf38d4089365841a51be5f52d49afa07e7` |

### Preparation at 11ed12c4

The six payload, link and installer archives matched the
[Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49296623346).
The final x64 and experimental ARM64 packages each contained the
MSI and build receipt from the corresponding link job. Both x64
preparations restored 2,217 first-parent commits and reproduced the
original packaging recipe. The two 544,806,912-byte discs matched,
as did all eleven files extracted from each. The 0.2.2209 control
keeps its original Python driver from `ef471fa6`.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor checked the installation ISO and DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2217 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `03726d0785c7d1dcda5a20f6f009de106ba22b3c35e5d8768e33592ce04509b1` |
| `media-verification.json` | `325ea1de5fef21e3ef49cbf2563700ccbde4438957efcd340fc346439d778b8d` |
| `msi-inputs.iso` | `5572ac7439dc932674dae5b3f8f3a6562c119d5ac01fb0a754b39bf98c4e6259` |
| `files/inputs.json` | `89b4f4af33b23d7de40432ed81d22301c69d6c35b2d73dfcc50de19c0ea10a9d` |
| `files/offline_msi.py` | `39a93ac9a6ec68206a1a6553a4c9cc7a0161ad8f9f437b944e253d47eee62e80` |
| Expected `build.json` | `afadb5ed92b21b4e0bffbfc5780325d45ae890af6c05f7b581788dc6f141df54` |
| Expected `prototype.msi` | `966b056f43d5ae828fc423b0a37228285f284992eb1b96e854357b6fc89563a3` |

### Preparation at 7fb475ba

All six payload, link and installer archives matched the
[Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49318156984).
The x64 and experimental ARM64 installers and build receipts matched
their respective link jobs. Both x64 preparations restored all 2,222
first-parent commits and reproduced the packaging recipe. We compared
the two 544,854,016-byte discs and all eleven files extracted from each.
Every byte matched. The 0.2.2217 driver from `15daace9` still reproduces
the archived control files.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor checked the installation ISO and DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2222 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `770fab9cf027d54ca957163a86976900963c761de592035ac8f267dfdbe237d6` |
| `media-verification.json` | `fe05d5dfbe50e9277461aca2a303d7e7b4d92c8032141e359bfe23d477fae632` |
| `msi-inputs.iso` | `a945fc91f873a162c9c489e57c7170f19a67b921c8fad20e3bbb89b8c55c3bb7` |
| `files/inputs.json` | `efae24b44bb326863b047b3361c9216c051bc6b7d9ae067443fadd3ff6545084` |
| `files/offline_msi.py` | `a7f0685e25661f6bc611a8b21f52bf7c7f1624879122d0c1b101fba1d3364b01` |
| Expected `build.json` | `cbcf5b40ef4975863789ecfd43f9c847e16fd256efd2810fa7b49317ca8b2093` |
| Expected `prototype.msi` | `8e6e01c6c219c343175dc9adff15225fdbe17981ace44df3ba3039cd9fca8d45` |

### Preparation at 567c8472

All six payload, link and installer archives matched the
[Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49343428738).
The x64 and experimental ARM64 installers and build receipts matched
their respective link jobs. Both x64 preparations restored all 2,231
first-parent commits and reproduced the packaging recipe. We compared
the two 544,897,024-byte discs and all eleven files extracted from each.
Every byte matched. The 0.2.2222 driver from `69a99569` still reproduces
the archived control files.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor checked the installation ISO and DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2231 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `5250fcb1feb48fa6ae334faf77aa7fdf5e84ba56ad993e8b7c143cf94c42d3bc` |
| `media-verification.json` | `0e30204496200ff98c8bfa68b292c202c1f1e6ad260e1f5b48463d6c428fac46` |
| `msi-inputs.iso` | `b5c34b71eceff0514afa557e40e2c4d1f6bf564d84e2828aeed0dcc0562d83db` |
| `files/inputs.json` | `de54f30d4ac2834f4b8bde9e87f0b1ced8e53449919cb7102bdb2fcf7659c6ed` |
| `files/offline_msi.py` | `b348155fabac7ea1fe5c7230b644120076703d7c3a53c3fa7357a3642da62713` |
| Expected `build.json` | `a0b878fdaf767f6d020fe84cdcf5e70fa1824fa518d306e16d428f593934a5c0` |
| Expected `prototype.msi` | `b9d4dccaa98b19bc4453965fef6d4ad629a807cba50790b0fd12eb1393b79218` |

### Preparation at 00ef48f4

All six payload, link and installer archives matched the
[Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49368723206).
The x64 and experimental ARM64 installers and build receipts matched
their respective link jobs. Both x64 preparations restored all 2,237
first-parent commits and reproduced the packaging recipe. We compared
the two 544,921,600-byte discs and all eleven files extracted from each.
Every byte matched. The 0.2.2231 driver from `e59baeec` still reproduces
the archived control files.

All 16 MSI host tests and seven supervisor readback tests passed.
The supervisor checked the installation ISO and DVD and prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2237 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `be1888feed73bec5ea494791f979058bb90165ec5bda949a5638d8f4d2f5196e` |
| `media-verification.json` | `f8ee6ff32b3fc94d4f63ab27bc2b2a21b19de9f5cb23ba55d4464c66941064f9` |
| `msi-inputs.iso` | `0bc5bb248be562eb9207e45f91736d3ceb41b17fc6880916ccca4a0c5f73ef03` |
| `files/inputs.json` | `af1905a335c638514285f078a0317bfffeabda4a18a3ef88aa73477c7dc1dd64` |
| `files/offline_msi.py` | `cf49b6f69f128e943f6121091b9140c0796f74d6aa1d177eda72deb468184ace` |
| Expected `build.json` | `5eb24ceca45e0cf9308544f704a3cf429fb3fb505b44f20d9234e96da3358cf4` |
| Expected `prototype.msi` | `3b4b82c61676891d4f08134b38aa8b1ed4d2916e8d33c0ad485257f6a4b02d67` |

### Preparation at bb98cf11

The six payload, link and installer archives matched the hashes from
[Windows run 49470142472](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49470142472).
The x64 and experimental ARM64 installers and build receipts matched
their respective link jobs. Both x64 preparations restored all 2,255
first-parent commits and reproduced the packaging recipe. The two
545,155,072-byte discs were identical. All eleven files extracted from
each disc matched their staging copies. The archived driver from
`b14fc689` matched both earlier 0.2.2237 preparations.

All 16 MSI host tests passed. The Windows offline suite also passed
all seven MSI readback tests. The supervisor verified the installation
ISO and the input disc and prepared a seed and 160 MiB result volume.
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2255 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `3ff00c237fb9c6accd3e0e266f0191c16205cb98610e9ada5f846c62a1acb635` |
| `media-verification.json` | `45d96807dcff32929b9e49543a325d86e1dd7f3c7d0600547cba032dc5f1ea1a` |
| `msi-inputs.iso` | `21ab0f724466d8cccd551a1601981967234d890215b3e4da3cb011bd4c7c9eef` |
| `files/inputs.json` | `01be8990e81c42d0c0cde8234d23c20da2d43b5330a3cbf8b1abfb49f2f2a2ec` |
| `files/offline_msi.py` | `30d0ca849986a0326e12cdf3656fc0ecdb36e18662bc9cc5d924decf9130f743` |
| Expected `build.json` | `ff5914b775f664ece324918cfb250f3bdeeccba3619fb590d916f0e5a2e89c30` |
| Expected `prototype.msi` | `7d4d31521d3fd16096375a078cbeaef441d21a8ac9979389f2637ea8bce5f33a` |

### Preparation at 37a79e77

The six payload, link and installer archives matched the hashes from
[Windows run 49513191776](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49513191776).
The x64 and experimental ARM64 installers and build receipts matched
their respective link jobs. Both x64 preparations restored all 2,264
first-parent commits and reproduced the packaging recipe. The two
545,282,048-byte discs were identical. All eleven files extracted from
each disc matched their staging copies. The archived driver from
`99d7f5d1` matched both earlier 0.2.2255 preparations.

All 16 MSI host tests and all seven MSI readback tests passed.
The supervisor verified the installation ISO and input disc and
prepared a seed and a 160 MiB result volume.
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2264 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `a23412f0106fad2b7b6dd89832bcdf5401bf5d0385d93acdb8a20b67789259d5` |
| `media-verification.json` | `5be0f20397d72d8b91fc0e5c4f6e41685698dfe50bf9054f4a57b8ce061129cd` |
| `msi-inputs.iso` | `585242057a29232f98d9ced1490bcc06b852baef9e71e747657444e80e415ef9` |
| `files/inputs.json` | `9f55ee651c9abcb250937b9c524770cf5eb369b51143da6ed87d1ffea3568d49` |
| `files/offline_msi.py` | `04701576aad4ce160bcbdbb1bdb9b2d97fc7977b06a26006a820fc95522f4354` |
| Expected `build.json` | `e688829608b5c2b351426c7fa2033a9da2ed2132450bca4f77fe765196ad5dbe` |
| Expected `prototype.msi` | `879d690ed2c0710078cb351c9482eace40188b7b8902b9236aa5798ddbd67d27` |

### Preparation at 2d37d918

The six original payload, link and installer archives matched the hashes
from [Windows run 49523445209](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49523445209).
The x64 and experimental ARM64 installers and build receipts matched
their respective link jobs. Each x64 preparation restored all 2,269
first-parent commits and reproduced the packaging recipe. The two
545,331,200-byte discs were identical. All eleven files extracted from
each disc matched their staging copies. The archived driver from
`075c0dfa` matched both earlier 0.2.2264 preparations.

All 16 MSI host tests and all seven MSI readback tests passed.
The supervisor verified the installation ISO and the input disc and
prepared a seed and a 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2269 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `a492107dd29ecbed10c2c8e9ba3c47c2a68047c98093d673248359e541ffa780` |
| `media-verification.json` | `8a091b6fe9536a857b43ad5e9ed9f1605d1f23656ce58d3d44fb058f12e62ad6` |
| `msi-inputs.iso` | `acbc0cadc48ca92f6ee438525df4e3f695dde4178705fddeb017e1bf822c8e15` |
| `files/inputs.json` | `d36453087a42f4786f165010ab5579a71a5b1aace865e7877b584f2df42dec6a` |
| `files/offline_msi.py` | `39dd508a62a79507dd6457faeb02794e6f94c41dec8e9f0db59f8525285bd3d0` |
| Expected `build.json` | `1a12f37136f103f04c1155a3bbcb1e98b8fa99a08fbda66bec58e1fa2c98ed98` |
| Expected `prototype.msi` | `87f3a0430a3b2a203011f21a6881c0fb4a68c696c7b21497780a5005502f8135` |

### Preparation at 58d54666

All six original payload, link and installer archives matched
[Windows run 49532569373](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49532569373).
On both x64 and experimental ARM64 the installer and build receipt matched
the link job. The two independent x64 preparations each restored the
2,273 first-parent commits and reproduced the packaging recipe. The two
545,368,064-byte discs were identical. All eleven extracted files on each
matched their staging copies. The archived driver at `0db70431` matched
both earlier 0.2.2269 preparations.

All 16 MSI host tests and seven MSI readback tests passed. The supervisor
verified the installation ISO, input disc and Python archive, then prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2273 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `a94cd41d98bdc9d3f9b51221d62148b8a9013f026013d20c88aca1facf9364d3` |
| `media-verification.json` | `984fb04afaab7a2bd499753f7beec49c9fc83399e1bc615b9a6c1eefed182974` |
| `msi-inputs.iso` | `befa75bea9bfe9072284ec03ef71fb1dc34e675913088a9e4c2e8289b39f5c2e` |
| `files/inputs.json` | `4ea7169e5603934d7cf7f8d83b945161cfe05623736d5126f614857b60f4e0dc` |
| `files/offline_msi.py` | `6712300bf4151fa1f823747b198b9ba3f2a0a980d470ef37230c8ea67dbeac4e` |
| Expected `build.json` | `21986280165ba8bb1fc3ce7676118a4608cdd23b82f89fa9845c80671bb86e8c` |
| Expected `prototype.msi` | `ba9d23857294016c1ca555169c94cfc87d2253d8dac1fa5858b416f6ea816c59` |

### Preparation at f6ca516c

All six payload, link and installer archives matched
[Windows run 49539238070](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49539238070).
On x64 and experimental ARM64 the installers and receipts matched the
link jobs. The two independent x64 preparations each restored 2,277
first-parent commits and reproduced the packaging recipe. The two
545,400,832-byte discs were identical. All eleven extracted files on each
matched their staging copies. The archived driver at `1b5656b6` matched
both earlier 0.2.2273 preparations.

All 16 MSI host tests and seven MSI readback tests passed. The supervisor
verified the installation ISO, input disc and Python archive, then prepared
the seed and 160 MiB result volume. The receipt in
`msi-control-prep/supervisor/preparation.json` records `guestStarted: false`.
Compare the native guest outputs with the expected Actions files below.

| 0.2.2277 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `4d00288ccca9b6dc14ec1e1b8e15e9e66e3aa1f1c570f2aefa4b073cbc749c1e` |
| `media-verification.json` | `3314e18b20596a13c6a23caca30af4b8a96dd34a7b30be47c2cab74b8525cebd` |
| `msi-inputs.iso` | `97c2e04c93c7ebcc87a85f5459a48cc11ec48c294b78aefa0a9c990061895c53` |
| `files/inputs.json` | `48d7639f9a39bb0a71264af9055cea5b83a478f9974cb1a351f233a87bc650ad` |
| `files/offline_msi.py` | `16bb0ec2e4bf91667982c1330e9ea015d57ec68791f3f95cc31ff189ac069813` |
| Expected `build.json` | `b327ce6a305d4f73f71f29c5ed10875d40621fae68bffa1df0ba4b9fdaa7c156` |
| Expected `prototype.msi` | `6197a600202e71d8c5ee95127df84be1e9dba80edd5fcd2abbb38177c6112ed7` |

### Preparation at 83b43f00

The six payload, link and installer archives matched
[Windows run 49690458492](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49690458492).
On x64 and experimental ARM64 the installers and receipts matched
the link jobs. Each x64 preparation independently restored 2,302
first-parent commits and reproduced the packaging recipe. The two
545,540,096-byte discs were identical. All eleven extracted files
on each matched their staging copies. Both earlier 0.2.2277 preparations
matched the archived MSI driver at `07ae5ed2`.

All 16 MSI host tests and seven MSI readback tests passed.
Run the disconnected Windows comparison to verify the native outputs.

| 0.2.2302 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `4f2cc03d52cc942ed0089939c1052b3cc8b26b2c07865db88a396a3f99d5b439` |
| `media-verification.json` | `6f3134acc70987db61dd987cf10f788cda781b208762e1fa1f1a83cabf0e70cf` |
| `msi-inputs.iso` | `fa50528f06d48ad8a9810fa5cd11f89b2b67323147fdac2e8f25df19bf18aac4` |
| `files/inputs.json` | `f7517dd444ebd39b17aa78e3e82c5a0658d4d2dee6d87f47beaa8bdfdf0a9efd` |
| `files/offline_msi.py` | `5d157b3f801a65079ac3889403a0b7c5c0b1aa6f574f9b596ba51f49924ce430` |
| Expected `build.json` | `267ec8325999b83c3e4c070146be13221b7b8fc56686de103004f95ebd01ae3d` |
| Expected `prototype.msi` | `0451a7862f71d968b92a34a1b2ec98ec5506c1b904b1b813c59027e1199bf60e` |

### Preparation at ebfbe9f5

The six payload, link and installer archives matched
[Windows run 49699946393](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699946393).
The x64 and experimental ARM64 installers and receipts matched their
link jobs. Each x64 preparation independently restored 2,307 first-parent
commits and reproduced the packaging recipe. The two 545,583,104-byte
discs were identical. The eleven files extracted from each disc matched
their staging copies. Both earlier 0.2.2302 preparations matched the
archived MSI driver at `470e7612`.

All 16 MSI host tests and seven MSI readback tests passed.
Run the disconnected Windows comparison to verify the native outputs.

| 0.2.2307 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `d6d3c1f75e4870ea68559e2c3c356a2fcc960a6f47aea9e9370fc4ead7237ee3` |
| `media-verification.json` | `08360988ba6b0ef404b2190338aed9e1e09c1c0cf831515238c6d64a3ca166f3` |
| `msi-inputs.iso` | `89f05f7ec08137335f5cac02ae1a1e68ccf9aecc1d2812e0ad2c79f50abfc022` |
| `files/inputs.json` | `d37bd9fb07d8102b693992155eb1acafe92991de8a52c509f2f5d46963a88eea` |
| `files/offline_msi.py` | `e9da8aa5af719eebe0141d9e26656f0be20942bf33c579bae05507f8e498cb0a` |
| Expected `build.json` | `a801b0bbb9acbc588a8f52e290f52551cdb9fa1fcc37c9b31d635deb84173264` |
| Expected `prototype.msi` | `cbc0c78e52f67c6243b993cf1622315f4097c959d705d148faa442ec599d59b8` |

### Preparation at 9bd98eb0

The six payload, link and installer archives matched
[Windows run 49710372592](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49710372592).
The x64 and experimental ARM64 installers and receipts matched their
link jobs. Each x64 preparation independently restored 2,313 first-parent
commits and reproduced the packaging recipe. The two 545,622,016-byte
discs were identical. The eleven files extracted from each disc matched
their staging copies. Both earlier 0.2.2307 preparations matched the
archived MSI driver at `4ed46e54`. After the independent comparisons,
local Btrfs reflinks replaced the duplicate disc and staged files and
the first stage's tool and Python ZIPs. Every file passed a second
byte comparison and SHA-256 check.

All 16 MSI host tests and seven MSI readback tests passed.
Run the disconnected Windows comparison to verify the native outputs.

| 0.2.2313 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `743378d2c215a28de8c48681e09ba8477cff2e8cbdacadaa5b6cba2686ae8ea5` |
| `media-verification.json` | `7eb654bc58dde3748d743284244bcb7d7406d2793a1f8dbd74bde4c3b1674430` |
| `msi-inputs.iso` | `1d9c280a77826b776517e255b5983e768a4e71235dc0acdc810bc05ca97e783e` |
| `files/inputs.json` | `000fc123aa08b0f6cd8e8dd7224ab718d962fc0eaca03c9a79a18d8dc8a8ac6c` |
| `files/offline_msi.py` | `439db0ff58c7ee4efe6eb31ceb818a1069df125981758eba7fad74f885d6bbab` |
| Expected `build.json` | `46c69bcbdbc8703e7426bc5e94a0f0c09dfc3a9824c22a9c83b78c3f0266d24c` |
| Expected `prototype.msi` | `c4805eb99d126e6318c52c2f31ff09a78fc129aafd66e906b628e64904e86f15` |

### Preparation at bc7b7918

All six payload, link and installer archives matched the Actions records.
Both x64 stages produced identical 545,892,352-byte DVDs. All eleven
extracted files matched their respective staging directories. Both
previous stages retained the original driver at `5305ebd6`. All 16 MSI
host tests and seven readback tests passed. Confirm the two expected
outputs independently on the disconnected Windows x64 desktop.

| 0.2.2335 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `02ee6160e76fd7dc6905c9b7676a728db5e90fafa60dde35167efeaeefc3d9e0` |
| `media-verification.json` | `79872fa5f7167afc3b50b503d5b9cea60c160c7c932581983c984a4f62461a5d` |
| `msi-inputs.iso` | `b0bc1fc3ae8fa13053560484de1550c3064786a38421f3d95660d6bf7d50d294` |
| `files/inputs.json` | `6e7c0fe91cee937a3670f49d24c15379161b81c9dfcaf2861eb91864571e1c71` |
| `files/offline_msi.py` | `b6b4064c20ec4c3ed014df3b9f4e4e5fde1d25f275a2f76b346d538af1d25977` |
| Expected `build.json` | `9605498972d6e7487dfc187f45168d7b161b00724dc17b630c2033ecb236c621` |
| Expected `prototype.msi` | `76be7a46a7119eabb8bea41f5a8a308174244ff09436502c46c4948b7cfca810` |

### Preparation at d0e8d92e

The six Windows payload, link and installer archives matched the
[candidate checksums](../../../../docs/rust/candidate-d0e8d92e.sha256)
and Actions run `50066321065`. The two x64 preparations produced
byte-identical 546,125,824-byte DVDs. Each readback matched all eleven
staged files. The previous `bc7b7918` control uses its original driver
from `da57eacc`. All 16 MSI host tests and seven readback tests passed.
The host prepared the seed and result volume with `guestStarted: false`.
Use the disconnected guest to reproduce the message resource, installer
and receipt. ARM64 remains an experimental build check.

| 0.2.2370 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `33626cccacfcafbe09bf785fdd4733302e83caf36bab6c36340cb9b26b609b00` |
| `media-verification.json` | `bf807a814f0a6aeb552dc04e90ea1ac2e9f2bf2984c63117f015e35c7078625b` |
| `msi-inputs.iso` | `f7897e39a9cca391ac8610f956af3cd74fbecd8fa660d320702dbca45f39ae08` |
| `files/inputs.json` | `dd894efaa8d81168063f527f27ecf8a185b4449ce9b37f98a95a55e8af9a52a0` |
| `files/offline_msi.py` | `fe96658a1570ae3ad642f716b98977db4a7d4df28a41acd7a851f2132ad4b58f` |
| Expected `build.json` | `e8514d88cab71d65ae72ef2be2c480467b2ab5a9f3abcfcb81531cacd36770fb` |
| Expected `prototype.msi` | `75c979b01b744e2f7109f7b68a0271dbb6e13f3208e9d754d773af9688ba4bb6` |

### Preparation at bcb582c1

The [six Windows inputs](../../../../docs/rust/candidate-bcb582c1.sha256)
from run `50179344517` matched both installer receipts and their portable
packages. The two 546,609,152-byte x64 images were identical. Both readbacks
matched all eleven files. The `d0e8d92e` control retains its original driver
from `bcb582c1`. All 16 MSI host tests and seven readback tests passed.
Guest compilation and installation require separate runs.

| 0.2.2395 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `7c4dc7f7f41ace8741c43609ce754ee81ff9c8f4595118b4603c6aec79227a8e` |
| `media-verification.json` | `88badbf0284a9ff694bfacbcfe5883833560e742e4c6f6b89cab84026e8b07f1` |
| `msi-inputs.iso` | `fd1945fc7117d082d6786b912ed32296613f63defbae73cc4a17f6b3d28ef0ae` |
| `files/inputs.json` | `7415121d7e2ba21e12c53d5ec4a5f2ac57e944e4da4322ca423a0c2c05004eba` |
| `files/offline_msi.py` | `18e3197af3322f710404a40675c0cff3eed15272452caf7ada84c9b5845a7074` |
| Expected `build.json` | `f37a64624f8c9cd7bc03a71e5db9b0508f52370087a4b462e754ac841cd03956` |
| Expected `prototype.msi` | `48fd844128e2589035d08d5692bb5e15adefb66f8f90e29035192a3adc15fd8f` |

### Preparation at 6db1b8ec

The [six Windows inputs](../../../../docs/rust/candidate-6db1b8ec.sha256)
matched both MSI receipts and their portable packages. Two independently
assembled x64 discs contained 546,672,640 bytes each and matched byte for
byte. Both extractions reproduced all eleven inputs. The host passed 16 MSI
tests. The preparation step created a provisioning image without starting
a guest. The previous driver for `bcb582c1` is available at `6db1b8ec`.

| 0.2.2407 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `61305efcd0cf93a03d66e3ca005b36dbfe55234aed156c68c119b1ffc5dd3d64` |
| `media-verification.json` | `901e8ff43d686679015a58452d79fbde25d12d540a150cf2bd4e274f5c39f5b0` |
| `msi-inputs.iso` | `569ec0adb6b97ffa47934277290edb1692a4fad2eeeb7b8d063acfedb5b0ddd1` |
| `files/inputs.json` | `9ccde06efc3b6fdd322f537c779dc090640894ab79a0b9bf3354432902bb6dbd` |
| `files/offline_msi.py` | `80737d085a0f3b3d86730ecac1308a6883f8f524468a24fe3a6afdf29b4e85ba` |
| Expected `build.json` | `f9e6842d73cc936a996d919fbc052e68a69eb11dc56152903e23a07a21049b7e` |
| Expected `prototype.msi` | `de9733b1ffb26c8f73268e80dc25796e5d4352450accbe7ba671cfc64900ce6c` |

### Preparation at 56a25007

The [six Windows inputs](../../../../docs/rust/candidate-56a25007.sha256)
matched both MSI receipts and portable packages. Two separately assembled
x64 discs matched byte for byte at 546,738,176 bytes each. Both extractions
matched all eleven inputs. The previous driver for `6db1b8ec` is available at
`56a25007`. Native compilation requires a separate guest run.

| 0.2.2420 input or expected output | SHA-256 |
| --- | --- |
| `archive-verification.json` | `b0b3f7fd66244f8fb82b15a47fcf610a41c8dd8bbd6d34b9a1d9626df166c873` |
| `media-verification.json` | `5242d5f0eba0fa2121ba3962454e188712001996b4a318edf1502d77e7e3f9e9` |
| `msi-inputs.iso` | `6b328c5a2807307c9b46bea1e1e10466917ce4098bceac70096d95fc0a65a548` |
| `files/inputs.json` | `8ba9448f36259850c0d0606c079a6e72211ca22815f6879e10359abbcfdb2073` |
| `files/offline_msi.py` | `db9a34c7f16b33cb9328d85e0940e8bdd9f9efc05daf32b005393e3e5ff30067` |
| Expected `build.json` | `e0b4492bcf6bebcaff996ac71282c0d13f001f33f8085ea4df2303f214d03e7a` |
| Expected `prototype.msi` | `103ff95f0f83706ca792c918c45ff35d583de570f19fb256d6639ca904f5b461` |

## Prepare on Linux

Run in the complete local repository. Supply the original WiX SDK NuGet
package as `wix` and a fresh private destination under ignored artifacts
as `work`. The control uses the verified tools and Python from the
`170eb55` compiler disc. Keep this medium private. It contains the native
tools, libraries and full repository history.

```sh
set -eu
umask 077
revision=56a250079d0ebbe4f2751c9714648ad801ea706e
inputs=artifacts/rust/prototype/$revision/local-1218
compiler=artifacts/rust/prototype/170eb55/offline/windows-current/guest-media/files
qa=tools/rust-qa/prototype/msi
python3 -B "$qa/test_offline_msi.py"
python3 -B "$qa/../offline/windows/test_guest_vm.py" MsiReadbackTests
python3 -B "$qa/offline_msi.py" --revision "$revision" "$inputs/archives/windows-payload-x64-$revision.zip" \
  "$inputs/private-rust-msi-x64/build.json" "$compiler" "$wix" "$work/files"
export TZ=UTC
SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$revision")
export SOURCE_DATE_EPOCH
find "$work/files" -depth -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
xorriso -as mkisofs -quiet -iso-level 3 -J -R -V IFWMSI -o "$work/msi-inputs.iso" "$work/files"
python3 -IB - "$work" <<'PY'
from pathlib import Path
import subprocess, sys, tempfile
root = Path(sys.argv[1])
with tempfile.TemporaryDirectory(dir=root) as scratch:
    tree = Path(scratch) / 'disc'
    subprocess.run(['xorriso', '-osirrox', 'on', '-indev', 'stdio:' + str((root / 'msi-inputs.iso').resolve()),
                    '-extract', '/', tree], check=True)
    subprocess.run(['diff', '-qr', '--no-dereference', root / 'files', tree], check=True)
PY
sha256sum "$work/msi-inputs.iso" "$work/files/inputs.json" "$work/files/offline_msi.ps1"
```

Normalize timestamps only in the newly staged copy. A direct
`xorriso -compare_r` reports differing inode change times after this
normalization. Compare the extracted tree and file contents instead.
The older controls
retain their original discs. Repeat preparation with a second fresh
destination and compare both the manifest and the complete ISO with
`cmp`. Retain the three hashes with the run. The temporary Linux check uses the
guard receipt from the original build to recover the recipe. A matching
recipe alone leaves the native link and the complete MSI digest unverified.

## Run the archived disc in the local Windows x64 guest

Follow the [local VM checks](../../windows-local/README.md) first. Set
`windows_iso` to the verified Windows installation ISO. Use the existing
MSI input DVD for the selected revision and fresh output directories. The
[guest supervisor](../offline/windows/guest_vm.py) pins this ISO, its
manifest, the bootstrap script and the original build receipt independently
of the compiler DVD for the same revision. A newly assembled disc requires
its own reviewed pins.

```sh
set -eu
umask 077
revision=56a250079d0ebbe4f2751c9714648ad801ea706e
inputs=artifacts/rust/prototype/$revision/local-1218
media="$inputs/checks/msi-control-prep"
supervisor=tools/rust-qa/prototype/offline/windows/guest_vm.py
python3 -B "$supervisor" --prepare-only --msi-only "$revision" --windows-iso "$windows_iso" \
  --compiler-iso "$media/msi-inputs.iso" --python "$media/files/python.zip" \
  --output "$media/supervisor"
```

Check `inputs.json` and `preparation.json` for the expected media and
`guestStarted: false`. Then run the disconnected guest separately.

```sh
python3 -B "$supervisor" --msi-only "$revision" --windows-iso "$windows_iso" \
  --compiler-iso "$media/msi-inputs.iso" --python "$media/files/python.zip" \
  --output "$inputs/checks/msi-offline-guest-01"
result="$inputs/checks/msi-offline-guest-01"
cmp "$result/returned/prototype.msi" "$inputs/private-rust-msi-x64/prototype.msi"
cmp "$result/returned/build.json" "$inputs/private-rust-msi-x64/build.json"
(cd "$result" && sha256sum inputs.json verified.json shutdown.json encrypted-disk.json)
```

The standard user runs the checked bootstrap on the read-only `IFWMSI`
disc. The host compares the serial report with the bound output volume
after a clean shutdown. Inspect `returned/` for the guest build logs,
rebuilt `prototype.msi` and `build.json`. A successful `verified.json`
requires `nativeMsiByteIdentical: true`, the exact receipt and a matching
portable input digest. For 0.2.2370 check `eventMessages.matchedExceptToolPaths`,
the `guest-shutdown` event and the `removed` and `keyDestroyed` flags in
`encrypted-disk.json`. This comparison covers installer assembly only.
Run the portable compiler comparison separately with `--revision`.

## Run manually on a fresh Windows x64 test desktop

Use the [local VM checks](../../windows-local/README.md) before provisioning
a disposable, disconnected Windows x64 guest. Present the verified ISO
read-only. Use an ordinary test account and a short fresh path on local
NTFS, under a parent writable by that account. Supply the host's two
file hashes as `$scriptHash` and `$manifestHash` in Windows PowerShell.

```powershell
$disc = @([IO.DriveInfo]::GetDrives() | Where-Object {
    $_.IsReady -and $_.DriveType -eq 'CDRom' -and $_.VolumeLabel -eq 'IFWMSI'
})
if ($disc.Count -ne 1) { throw 'Expected one IFWMSI disc.' }
$script = Join-Path $disc[0].RootDirectory 'offline_msi.ps1'
if ((Get-FileHash -LiteralPath $script).Hash -ine $scriptHash) { throw 'Unexpected bootstrap.' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -InputsSha256 $manifestHash -Work C:\q\m
if ($LASTEXITCODE) { throw 'Offline installer build failed.' }
Get-FileHash C:\q\m\rebuilt\prototype.msi, C:\q\m\rebuilt\build.json
```

Retain both outputs for host comparison before discarding the encrypted
guest. Verify the [installer inventory](inventory.md#first-party-process-guard)
from the matching checkout using the original payload. Installation,
upgrade, repair and rollback are separate VM checks. This driver neither
installs nor publishes the package.
