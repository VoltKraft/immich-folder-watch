# Windows build hosts and private installer review

**Keep the compiler and test media private.** This review identifies the
hosted tool edition and separates its use from licensing a copy of the
tools for someone else. The operator's agreement, assigned users and
permitted build devices remain unverified. No account or payment data
was inspected. Keep these records outside the repository and CI logs.
Handle [previous WiX binary use](wix-operator-history.md) separately.

See [the event resource reconstruction and WiX input selection](wix-operator-scope.md)
for narrower decisions on the two original 0.2.2518 products.

## LLVM-MinGW packages

### Host and output checks at 6860e960

[Run 91](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130)
used the same images as [run 89](#host-and-output-checks-at-35097ab0).
The two Windows support jobs (`156263479125` and `156263479481`)
reported `20261213.340.1` on x64 and `20261213.244.1` on ARM64.
The two application jobs (`156266365676` and `156266365627`)
used Ubuntu 24.04 image `20261129.29.1`. Both Windows link jobs
(`156270248457` and `156270248419`) used x64 `20261213.340.1`.
The product receipts identify Visual Studio Enterprise `18.13.12503.80`.

Repeat the [host comparison](#repeat-the-host-and-output-comparison)
using `IFW-6860e960-private-qa.zip` and
`revision = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'`.
Expect the same host versions, SDK SHA-256
`2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0`
and the same limits on identifying a valid program copyright notice.
No installed file or guard matches a whole SDK member. The SDK
and Visual Studio agreements remain operator checks. Document the
actual program notice after [installation and repair](candidate-6860e960.md#windows-x64)
if relying on the linked-output grant. An FSF credit on the license
document identifies only that document's holder.

### Copyright evidence in the delivered images

For the [SDK linked-output grant](#what-may-leave-the-build-machine),
§2(a)(ii) requires the distributor to “Display your valid copyright
notice on your programs”. Microsoft documents one possible location,
the [LegalCopyright field](https://learn.microsoft.com/en-us/windows/win32/menurc/versioninfo-resource).
The grant does not prescribe that field. Inspection of the
[PE resource directories](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)
and their [resource types](https://learn.microsoft.com/en-us/windows/win32/menurc/resource-types)
for **both original 0.2.2518 products** found no `RT_VERSION` (16)
in any of the ten images. A literal text search finds ten occurrences
per architecture.

| Image on each target | PE resources | Case-insensitive occurrences of `copyright` |
| --- | --- | --- |
| Editor | None | Four wide Google font credits and one ASCII Adobe credit, all inside the five complete Noto fonts |
| Worker | None | Five inside the complete 122,784-byte Brotli standard dictionary |
| Starter and embedded guard | None | Zero in each |
| Event DLL | One message table (11), ID 1, language 0x409 | Zero |

Repeat offline with Python 3.13 from the checkout after the [transfer
and cabinet checks](candidate-6860e960.md#verify-the-transfer). Set
`transfer` to the verified private QA ZIP. Use a private directory for
the output.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
qa=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$qa" -p test_operator_notices.py
python3.13 -IB "$qa/operator_notices.py" "$transfer" > "$area/operator.json"
echo "39f5a7d0de64fab010b6dd20d41170e45f29003cd902a9547838a440c83fd7ac  $area/operator.json" | sha256sum -c -
```

The [check](../../tools/rust-qa/prototype/msi/operator_notices.py) matches
the support images to the installed inventory and embedded action, then
compares complete data ranges to their shipped manifest hashes. Offsets
identify the first C byte, counting overlapping UTF-16LE and UTF-16BE
matches once. This covers ASCII and UTF-16 literals. It cannot rule out
other wording, encoded content or a notice assembled at runtime.

**Still unverified.** No installed UI was exercised. If relying on the
grant, retain the authorized holder and wording privately. During the
[isolated x64 run](candidate-6860e960.md#windows-x64), record the visible
location, programs covered, language and exact wording before and after
repair. A font credit, dictionary text or publisher name cannot establish
the distributor's own valid notice. Check the downstream terms and
indemnity [separately](#before-any-external-transfer). Otherwise record
the basis for excluding covered Microsoft material from the linked
results. A prospective change to [independent imports](../../tools/rust-qa/prototype/msi/rebuild-imports.md)
would need evidence for the actual new packages. It cannot establish
past build permissions. ARM64 remains experimental with no installed test.

### Host and output checks at 35097ab0

For [MSI 0.2.2511](candidate-35097ab0.md) the six setup logs separate
the build hosts. Both original Windows manifests still match the digests
[below](#application-compiler-images). The product receipts agree with
the selected x64 Enterprise installation in the two link jobs.

| Jobs in [run 89](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771) | Image and version | Relevant use |
| --- | --- | --- |
| [x64 support](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/job/156206473706) | Windows Server `windows-2025-vs2026` `20261213.340.1` | Starter, guard, event library and separate desktop test consumer |
| [ARM64 support](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/job/156206473925) | `windows-11-vs2026-arm64` `20261213.244.1` | ARM64 starter, guard and event library |
| [x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/job/156209356217) and [ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/job/156209356265) applications | Ubuntu 24.04 `20261129.29.1` | LLVM-MinGW editor and worker |
| [x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/job/156212041055) and [ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771/job/156212041097) links | Both on x64 `windows-2025-vs2026` `20261213.340.1` | [Independent WiX builds](wix-operator-history.md#source-builds-through-run-89), fixtures and two links per product |

**What this resolves.** The current editor and worker use the Windows
system UCRT. The old Visual C++ installer is unnecessary for the x64
upgrade from `c77a5a00`. The two current starters use kernel32 and
user32. The two guards use kernel32 and msi. Each of these four images
matches its [independent link using generated imports](../../tools/rust-qa/prototype/msi/rebuild-imports.md).
That narrows the Microsoft contribution question to interface data
in those links. Preserve the original SDK usage evidence. The
substitute link cannot change the tools actually used. The resource
compiler and message compiler have their own licensing basis.

**Conditional delivery gap.** If the operator relies on Windows SDK
§2(a)(ii) for distributing a linked result, verify display of a valid
program copyright notice. Neither package's SPDX record identifies a
copyright holder. The only holder identified among each companion's
17 file records is the Free Software Foundation for the license text.
The portable README and notice index contain no literal `copyright`.
These observations cannot establish what an installed UI displays.
Obtain the authorized wording from the actual rights holder and check
the [local installation](candidate-35097ab0.md#windows-x64), including
repair. Record where the notice appears and how downstream protection
and the [other conditions](#before-any-external-transfer) are met, or
document why no such grant is needed. A compiler comparison alone
cannot settle that question.

### Repeat the host and output comparison

On Linux with Bash, curl and Python 3.13 set `transfer` to the verified
`IFW-35097ab0-private-qa.zip`. First perform the [archive and cabinet
checks](candidate-35097ab0.md#verify-the-transfer). Keep intermediate
files private. The only network requests below retrieve two license
texts at the pinned WiX source commit.

```bash
set -euo pipefail
umask 077
terms=$(mktemp -d)
base=https://raw.githubusercontent.com/wixtoolset/wix/b3f340393117094a75ea8ced77f2357e4aa095e7
for name in OSMFEULA.txt LICENSE.TXT; do
  curl -fsSL "$base/$name" -o "$terms/$name"
done
python3.13 -IB - "$transfer" "$terms" <<'PY'
from hashlib import sha256
from io import BytesIO
import json, sys
from pathlib import Path
from zipfile import ZipFile

revision = '35097ab0763ca096a4f72f31693caed26507bf6c'
outer = ZipFile(sys.argv[1])
def item(name):
    return ZipFile(BytesIO(outer.read(f'archives/{name}-{revision}.zip')))

for arch in ('x64', 'arm64'):
    final = item('private-rust-msi-' + ('arm64-experimental' if arch == 'arm64' else arch))
    support = item('windows-support-' + arch)
    host = json.loads(final.read('host.json'))
    build = json.loads(final.read('build.json'))
    sdk = json.loads(final.read('sdk.json'))
    files = sdk['package']['files']
    assert host['product'] == 'Microsoft.VisualStudio.Product.Enterprise'
    assert host['imageVersion'] == '20261213.340.1' and host['installationVersion'] == '18.13.12503.80'
    assert sdk['package']['id'] == 'Ifw.Private.WixSdk'
    assert build['architecture'] == arch and build['sdkSha256'] == sdk['package']['sha256']
    assert len(files) == 179 and sdk['binding']['compilerFiles'] == 34
    assert sdk['binding']['compilerSha256'] == build['sourceBinder']['compilerSha256']
    assert sdk['sourceRevision'] == 'b3f340393117094a75ea8ced77f2357e4aa095e7'
    for name in ('LICENSE.TXT', 'OSMFEULA.txt'):
        assert files['upstream/' + name] == sha256((Path(sys.argv[2]) / name).read_bytes()).hexdigest()
    assert not any(k.lower().endswith(('.cub', '/mergemod.dll')) for k in files)
    assert sum(k.endswith('/burn.exe') for k in files) == 12
    assert len(build['files']) == 11
    assert not set(build['files'].values()) & set(files.values())
    assert build['processGuard']['sha256'] not in files.values()
    assert build['eventMessages']['sha256'] not in files.values()
    message = json.loads(support.read('message-resource/compiler.json'))
    starter = json.loads(support.read('prototype-worker/launcher-compiler.json'))
    guard = json.loads(support.read('process-guard/compiler.json'))
    assert message['revision'] == starter['revision'] == guard['revision'] == build['revision'] == revision
    assert message['windowsSdkVersion'] == starter['windowsSdk'] == '10.0.26100.0'
    assert message['vcToolsVersion'] == '14.52.37025'
    assert set(starter['sdkImportLibrarySha256']) == {'kernel32.lib', 'user32.lib'}
    assert set(guard['sdkImportLibrarySha256']) == {'kernel32.lib', 'msi.lib'}
    with ZipFile(BytesIO(final.read('companion.zip'))) as archive:
        doc = json.loads(archive.read('installer.spdx.json'))
    assert len(doc['files']) == 17
    assert doc['packages'][0]['copyrightText'] == 'NOASSERTION'
    identified, = [f for f in doc['files'] if f['copyrightText'] not in ('NOASSERTION', 'NONE')]
    assert identified['fileName'].endswith('/LICENSE') and 'Free Software Foundation' in identified['copyrightText']
    name = 'immich-folder-watch-windows-' + arch
    with ZipFile(BytesIO(item('windows-payload-' + arch).read(name + '.zip'))) as archive:
        assert b'copyright' not in archive.read(name + '/README.md').lower()
        with ZipFile(BytesIO(archive.read(name + '/third-party-notices.zip'))) as texts:
            assert b'copyright' not in texts.read('NOTICE.txt').lower()
    print(arch, host['imageVersion'], host['installationVersion'], build['sdkSha256'])
PY
```

Expect two rows, x64 then ARM64, both with image `20261213.340.1`,
Enterprise `18.13.12503.80` and private SDK SHA-256
`e34cf0f5c7b5d8f9e48558d4e7145a3faf42698dc822e4dc392685cc82448938`.
The reduced SDK still contains 12 Burn stub paths, but omits the merge
DLLs and validation cubes. No installed file or guard equals an SDK
member by digest. This whole-file check cannot identify fragments
within another file. Retain the [installer membership review](msi-llvm-review.md)
and keep the SDK private.

### Earlier LLVM-MinGW builds

For [c77a5a00](candidate-c77a5a00.md), the [x64 support job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334/job/155986959986)
reported `windows-2025-vs2026` image `20261213.340.1`. The [ARM64 support job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334/job/155986960219)
reported `windows-11-vs2026-arm64` image `20261213.244.1`. The application
builds used Ubuntu 24.04 image `20261129.29.1`. Both [x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334/job/155992964657)
and [ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334/job/155992964654)
MSI link jobs used the x64 Windows image. Keep the two original host
receipts and check the same build-device and user entitlements below.
The x64 test upgrade from `af03720d` requires no VC installer. The
older MSVC controls still require their own authorized inputs.

For [af03720d](candidate-af03720d.md) the [Linux application builds](windows-gnullvm.md)
supply the editor and worker. Use [the current license review](msi-llvm-review.md)
for those files. The starter still uses the Windows Rust target with
`/nodefaultlib`, `kernel32.lib` and `user32.lib`. The process guard,
message DLL and WiX tooling still have their own hosted build records.
Keep the applicable SDK, Visual Studio, .NET and Windows host agreement
checks. Review the historical x64 predecessor separately before using
its VC runtime installer. The current portable package needs no copy
of that installer or a Microsoft runtime DLL.

The [x64 support job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519/job/155975008358)
reported `windows-2025-vs2026` version `20261213.340.1`. The
[ARM64 support job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519/job/155975008704)
reported `windows-11-vs2026-arm64` version `20261213.244.1`. These
match the previously checked runner manifests. Keep those observations
distinct from the two Ubuntu application builds. Both the [x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519/job/155980937054)
and [ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519/job/155980937072)
product link jobs ran on x64 image `20261213.340.1`. Both original
`host.json` files report `Microsoft.VisualStudio.Product.Enterprise`
with display version `18.13.0`.

## Which image ran the compiler

On 2026-12-19 the setup logs for the
[191-file build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50525799355/job/155901044626)
and all four [fixture runs](wix-sdk-build.md#synthetic-msi-qualification)
through `13ff2f92` identified `windows-2025-vs2026`, image
`20261213.340.1`. The [versioned manifest](https://github.com/actions/runner-images/blob/win25-vs2026/20261213.340/images/windows/Windows2025-VS2026-Readme.md)
lists Visual Studio **Enterprise 2026** `18.13.12503.80` and Windows SDK
`10.0.26100.0`. The manifest's [raw bytes](https://raw.githubusercontent.com/actions/runner-images/win25-vs2026/20261213.340/images/windows/Windows2025-VS2026-Readme.md)
had SHA-256 `a0a51bd8c61dbd22fd53db8382ff53c132d1bfdb6c057eea910d3963e1624456`.
The YAML label `windows-2025` alone cannot establish the edition.
For each job use **Set up job → Runner Image → Included Software** as
[GitHub recommends](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners#preinstalled-software-for-github-owned-images).

## Verify the host records

At `32715e72` and `63e61fd1` all four `host.json` records identified `win25-vs2026`,
`VisualStudio.18.Release`, Enterprise display version `18.13.0` and
the installation and image versions above. In `sdk.json` the x64 host
selected MSVC `14.52.37025`, Windows SDK `10.0.26100.0` and UCRT
`10.0.26100.0` for all three targets. All four ZIP hashes matched the
Actions digests. The PowerShell check below passed on Linux with both
receipts. Their host fields and native records matched. The order of
the host fields differed.

Use PowerShell 7 and the two authenticated ZIPs from the
[full and fixture run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533003639).
Compare the ZIP hashes to the run's artifact digests before extracting.
Set `$full` and `$fixture` to the separate extracted directories. The
[workflow](../../.github/workflows/rust-wix-sdk-source.yaml) checks that
the installation selected by `vswhere` matches the compiler root.
The [builder](../../tools/rust-qa/prototype/msi/wix_sdk_build.py) records
the actual developer environment separately for each target.

```powershell
$ErrorActionPreference = 'Stop'
foreach ($dir in $full, $fixture) {
    $record = Get-Content -Raw (Join-Path $dir 'host.json') | ConvertFrom-Json
    $sdk = Get-Content -Raw (Join-Path $dir 'sdk.json') | ConvertFrom-Json
    $record | Select-Object image, imageVersion, runner, product, installationVersion, channel, displayVersion
    if ($record.runner -ne 'github-hosted' -or $record.image -ne 'win25-vs2026' -or
        $record.channel -ne 'VisualStudio.18.Release' -or $record.displayVersion -ne '18.13.0' -or
        $record.imageVersion -ne '20261213.340.1' -or
        $record.product -ne 'Microsoft.VisualStudio.Product.Enterprise' -or
        $record.installationVersion -ne '18.13.12503.80') { throw 'Review the host' }
    foreach ($arch in 'x86', 'x64', 'arm64') {
        $v = $sdk.native.$arch.versions
        if ($v.VSCMD_ARG_HOST_ARCH -ne 'x64' -or $v.VSCMD_ARG_TGT_ARCH -ne $arch -or
            $v.VCTOOLSVERSION -ne '14.52.37025' -or
            $v.WINDOWSSDKVERSION -ne '10.0.26100.0' -or
            $v.UCRTVERSION -ne '10.0.26100.0') { throw "Review the $arch toolchain" }
    }
}
```

These checks address the x64 SDK host only. Record the separate
[application build](../../.github/workflows/rust-candidate-windows.yaml)
hosts independently for each architecture.

## Which rights need evidence

1. **Hosted service.** The [GitHub Actions terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions)
   effective 2026-08-27 supplement the applicable customer agreement.
   They limit use to development and testing of the application, allow
   only one licensed user to access an Actions VM at a time and prohibit
   remote desktop use. Keep the work tied to this repository's installer.
   [GitHub places Windows runners in Azure](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners#cloud-hosts-used-by-github-hosted-runners).
   Verify which agreement covers the preinstalled Enterprise tools and
   who may use them. The Actions clause appointing GitHub as an authorized
   developer addresses Apple software.
2. **Visual Studio.** For a route based on the
   [2026 Enterprise and Professional terms](https://visualstudio.microsoft.com/license-terms/vs2026-ga-pro-enterprise/),
   check full-use rights and assigned users under part II. Section II.6(c)
   covers build devices owned by the licensee, hosted on Azure for that
   licensee, or managed by an authorized outsourcer and dedicated solely
   to that licensee. It limits work to building and verifying applications
   developed using the software and associated quality or performance tests.
   Confirm that the actual hosted arrangement and development process
   qualify. Check separate workload terms and distinguish the evaluation
   limits in part I and the preview limits in II.3. If relying on a
   [Microsoft Customer Agreement subscription](https://www.microsoft.com/licensing/terms/productoffering/VisualStudioSubscriptions/MCA),
   also check the licensed user, term, outsourcing and Azure activation
   provisions. An image inventory cannot prove any of these facts.
3. **Local alternative.** On an operator-controlled test VM check
   [Community 2026](https://visualstudio.microsoft.com/license-terms/vs2026-ga-community/)
   section 2 for an individual developing their own application or the
   organization's actual permitted use. For the open-source route verify
   the requirement that the application be released under an OSI-approved
   license. [AGPL-3.0-only](https://spdx.org/licenses/AGPL-3.0-only.html)
   and [MS-RL](https://spdx.org/licenses/MS-RL.html) have that designation.
   Verify the release status of the work in question separately. Community
   terms cannot establish rights for the hosted Enterprise product.
   The [Build Tools exception](wix-microsoft.md#windows-sdk-and-visual-studio-rights)
   for required third-party C++ dependencies does not establish coverage
   for the entire SDK experiment.
4. **Record the decision privately.** For each build period retain the
   run and image, actual product and channel, controlling agreement and
   revision, basis for each user's and device's eligibility, permitted
   purpose and any expiry. If the hosted terms leave coverage unresolved,
   obtain written clarification from the provider or use a separately
   licensed build host. Recheck when the image or terms change. The 2026
   terms address updates and continued use. Keep license keys and user
   identifiers out of reports.

### Selecting the actual hosted grant

On 2026-12-20 the Enterprise and Build Tools downloads below and the
[Windows SDK RTF](wix-microsoft.md#windows-sdk-and-visual-studio-rights)
matched the previously recorded hashes. Use the terms in force at
the time of each build. Distinguish the following routes.

- **Provider coverage.** Under the [Actions development and testing
  clause](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions)
  record the service agreement that covers preinstalled Visual Studio,
  the Windows SDK and access by the relevant user. The clause itself
  does not name a Visual Studio edition or assign an Enterprise seat.
- **Enterprise license.** Under the Azure option in part II.6(c),
  identify the licensee for whom the build device was hosted.
  The authorized outsourcer option has a different scope.
  The definition excludes an outsourcer using a Listed Provider as
  its data center provider. Microsoft's [October 2019 English list](https://www.microsoft.com/licensing/docs/view/Listed-Providers)
  includes Microsoft and its affiliates (DOCX SHA-256
  `a3122e0ba21964a6824c7ba7f9a759992b6ee291fb84de8297fd7e95432f7e42`).
  GitHub identifies Azure as the Windows host. Do not rely on the
  outsourcer route on that evidence. The separate Azure route still
  needs coverage for this arrangement. Part I does not include
  II.6(c) or II.7 in the trial rights it incorporates.
- **Subscription.** Under the [MCA Developer Tools terms](https://www.microsoft.com/licensing/terms/productoffering/VisualStudioSubscriptions/MCA),
  check outsourced device management and the specific software covered
  by the subscription level. The Azure provision requires an active
  term and subscription activation. The acceptance-testing clause lets
  end users test or give feedback. It does not assign them build rights.
- **Separate build hosts.** For the narrow Build Tools §1(d) route
  identify only reasonably required third-party OSI-licensed C++
  components, and document any necessary minor changes under §1(e).
  That clause cannot alone cover the Rust starter, guard, resource
  tools, all optional Burn targets or the entire qualification suite.
  Windows SDK §1(c)(i) and (iii) distinguish compiling one's programs
  from providing a build service to others. Check whose machines and
  programs are involved. Included Microsoft products retain their own
  terms.

Retain the provider's entitlement reference or the applicable independent
grant, assigned roles, build purpose, dates and host evidence privately.
No service agreement, seat assignment, activation or local VM license
was supplied for this comparison.

### Choose the agreement for the hosted jobs

The public terms checked on 2026-12-20 identify different purchase
routes. Start with the actual order and service period. The current
runner labels, an Azure invoice and the repository license each leave
this question open.

1. For a direct GitHub corporate purchase, the [GitHub Customer
   Terms](https://github.com/customer-terms) identify the General
   Terms and the additional terms for Actions. For a purchase through
   Microsoft, GitHub directs the customer to its Microsoft agreement.
   For self-service or legacy terms retain the applicable account
   agreement. Check the [Actions supplement](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions)
   for each route. It expressly includes Microsoft volume licensing
   agreements among the possible main agreements.
   The [December 21 recheck](#public-agreement-texts) recovered both
   previously inaccessible pages. Use the actual accepted copies.
2. **Only for the Microsoft Customer Agreement route**, the [GitHub
   Offerings entry](https://www.microsoft.com/licensing/terms/productoffering/GitHubEnterprise/MCA)
   lists GitHub Enterprise as a prerequisite to purchasing GitHub
   Actions. That entry and the [Online Services terms](https://www.microsoft.com/licensing/terms/product/ForOnlineServices/MCA)
   require checking service entitlements, assignments and applicable
   limits. Retrieve the terms from purchase or renewal and any terms
   for newly introduced software. This prerequisite cannot be applied
   to unrelated plans. “GitHub Enterprise” identifies the service.
   A Visual Studio Enterprise assignment requires its own evidence
   if relying on that separate license.
3. The Online Services clause **Use of Software with the Online
   Service** covers software the customer may need to install to
   use the service. Rights there are tied to the service and its term.
   This clause alone cannot establish the license for a Visual Studio
   instance already provisioned by GitHub or for unrelated tools a
   job chooses to install. **Technical Limitations** requires explicit
   authorization to remove software or source copies from the service.
   Keep the compiler installation and private SDK on the build host.
   Check the specific [output grants](#what-may-leave-the-build-machine)
   for transferred material.
4. [GitHub's billing instructions](https://docs.github.com/en/billing/concepts/azure-subscriptions)
   show that an existing volume customer can route metered charges to
   Azure while existing license charges stay separate. Billing through
   Azure cannot demonstrate that the build VM was hosted **for the
   licensee** under Visual Studio II.6(c). Microsoft's [Visual Studio
   licensing guidance](https://www.microsoft.com/licensing/guidance/Visual-Studio)
   discusses shared and dedicated hosting in Build Tools examples 4–5.
   Its “Using Visual Studio on the Build Server” example specifically
   concerns Azure DevOps Server Build Services. It does not decide which
   users need licenses for these GitHub Actions jobs.
5. The same guidance under “Other Channels” identifies Visual Studio
   Enterprise through participating hosted solution partners under
   the [Services Provider License Agreement](https://www.microsoft.com/licensing/licensing-programs/spla-program).
   If a provider cites this basis, retain confirmation of the covered
   service, product, hosting arrangement and period under the applicable
   Services Provider Use Rights. This is separate from the customer's
   own Visual Studio subscription. No evidence here identifies GitHub's
   licensing channel.

For [run 91](#host-and-output-checks-at-6860e960), request private
evidence of coverage for the following activities if relying on provider
rights. Keep separate records for Windows support and x64 product links.
In particular, record whether the provider covers non-interactive use
of preinstalled Enterprise tools for this customer and user population.

| Job activity at `6860e960` | Decision |
| --- | --- |
| [Windows support](https://github.com/VoltKraft/immich-folder-watch/blob/6860e9607a6d1a4e52ca5ead4f8699ad35b927c0/.github/workflows/rust-candidate-windows.yaml#L38-L67) on x64 and ARM64 | Verify rights to the Windows developer environment and SDK for the Rust starter, guard and event DLL. Include the separate x64 test consumer. The open-source C++ dependency exception alone cannot cover these jobs. |
| [Link hosts](https://github.com/VoltKraft/immich-folder-watch/blob/6860e9607a6d1a4e52ca5ead4f8699ad35b927c0/.github/workflows/rust-candidate-windows.yaml#L230-L279) for both installers | The job selects an existing VC installation, separately requests two .NET SDKs and builds the private package. Include the [MSBuild references](https://github.com/VoltKraft/immich-folder-watch/blob/6860e9607a6d1a4e52ca5ead4f8699ad35b927c0/tools/rust-qa/prototype/msi/wix_sdk_build.py#L210-L213), [native helpers and Burn builds](https://github.com/VoltKraft/immich-folder-watch/blob/6860e9607a6d1a4e52ca5ead4f8699ad35b927c0/tools/rust-qa/prototype/msi/wix_sdk_build.py#L295-L315) and fixture tests. Omitting Burn from the final binding step does not remove its compilation from the review. |

The receipts identify actual tool use. If neither provider evidence
nor a qualifying [independent license](#selecting-the-actual-hosted-grant)
is available, record the past use as unresolved. A future build on
a separately licensed host needs a new package comparison.

### End of support applies to a build input

Microsoft's [release index](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json)
identifies SDK `6.0.428` and runtime `6.0.36` as the final .NET 6
versions. [Support ended on November 12, 2024](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core).
The [managed compiler](https://github.com/VoltKraft/immich-folder-watch/blob/6860e9607a6d1a4e52ca5ead4f8699ad35b927c0/tools/rust-qa/prototype/msi/wix_sdk_build.py#L164-L183)
uses Roslyn from 10.0.401 but still reads the older reference pack
and SDK files. This also affects a [local SDK rebuild](../../tools/rust-qa/prototype/msi/offline-msi.md#disconnected-windows-x64-comparison).
The MCA Online Services **Microsoft Software License Terms**, where
applicable, assign continued use after support ends to the customer's
risk and disclaim liability for related performance problems. Check the
support position under the actual agreement. End of support alone
establishes neither license expiry nor a runtime requirement for MSI users.

Both verified link archives contain only the MSI and three JSON records.
The [eleven .NET 6 SDK support DLLs](wix-microsoft.md#windows-net-and-nuget)
and all 170 external references recorded for the `net6.0` target have
no whole-file hash match in the 34 files selected for the x64 Framework
binder. The two shared top-level DLLs are WiX assemblies built for
.NET Standard. These comparisons cannot detect fragments or identify
every module loaded by the process. For a future build that avoids
.NET 6, qualify a Framework-only builder separately, including the
tool notices, fixtures, repeated product links and both MSI inventories.
Removing an installed runtime from a test machine would leave the
build dependency unchanged.

<details>
<summary>Repeat the support and binder check for both original products</summary>

On Linux use Bash, curl and Python 3.13 after [transfer verification](candidate-6860e960.md#verify-the-transfer).
Set `transfer` to the verified private QA ZIP. The only network request
retrieves public lifecycle metadata.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
curl -fsSL https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json > "$area/index.json"
python3.13 -IB - "$transfer" "$area/index.json" <<'PY'
from hashlib import sha256
from io import BytesIO
import json, sys
from pathlib import Path
from zipfile import ZipFile

channel, = [v for v in json.loads(Path(sys.argv[2]).read_bytes())['releases-index']
            if v['channel-version'] == '6.0']
assert [channel[k] for k in ('latest-sdk', 'latest-runtime', 'support-phase', 'eol-date')] == [
    '6.0.428', '6.0.36', 'eol', '2024-11-12']
revision = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'
pins = {k: v for v, k in (s.split() for s in Path('docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
with ZipFile(sys.argv[1]) as outer:
    for arch in ('x64', 'arm64'):
        name = f'windows-linked-{arch}-{revision}.zip'
        raw = outer.read('archives/' + name)
        assert sha256(raw).hexdigest() == pins[name]
        with ZipFile(BytesIO(raw)) as z:
            assert sorted(z.namelist()) == ['build.json', 'host.json', 'prototype.msi', 'sdk.json']
            sdk = json.loads(z.read('sdk.json'))
            build = json.loads(z.read('build.json'))
            assert sha256(z.read('prototype.msi')).hexdigest() == build['sha256']
        assert sdk['package']['sha256'] == build['sdkSha256'] and build['architecture'] == arch
        files = sdk['package']['files']
        def direct(prefix):
            return {k[len(prefix):]: v for k, v in files.items() if k.startswith(prefix)
                    and '/' not in k[len(prefix):]}
        host = direct('tools/net472/x64/')
        six = direct('tools/net6.0/')
        refs = sdk['managed']['references']['net6.0']
        crypto = {'System.Security.Cryptography.' + k + '.dll' for k in ('Pkcs', 'ProtectedData')}
        first = {k for k in six if k.startswith('NuGet.')} | {'Newtonsoft.Json.dll'}
        assert len(first) == 9 and all(refs[k] == six[k] for k in first)
        assert len(files) == 179 and len(host) == sdk['binding']['compilerFiles'] == 34
        assert len(refs) == 170 and not set(refs.values()).intersection(host.values())
        assert not {six[k] for k in first | crypto}.intersection(host.values())
        shared = {k for k, v in six.items() if v in host.values()}
        assert shared == {'WixToolset.Core.Native.dll', 'WixToolset.Dtf.Resources.dll'}
        print(arch, len(first | crypto), len(refs), len(host), sorted(shared))
PY
```

Expect x64 and ARM64 rows with `11 170 34` and the same two WiX names.

</details>

### Microsoft license downloads

For comparison, these are the SHA-256 values of Microsoft's linked
English downloads checked on 2026-12-19. All four texts say they were
last updated on 2025-10-01. Review the agreement delivered with the
actual product if the file or edition differs.

| Document | SHA-256 |
| --- | --- |
| [Enterprise and Professional](https://visualstudio.microsoft.com/wp-content/uploads/2026/07/Visual_Studio_2026-License-Enterprise_Professional_ENU-2-1.docx) | `dd2ab92a7c2bb90dd509e16572707a34b13bc0bc09b9199d115f25594ac39053` |
| [Community](https://visualstudio.microsoft.com/wp-content/uploads/2026/07/Visual_Studio_2026-License-Community_ENU-2-1.docx) | `02ac07637f4a513a807cd3721c7620433fc483bc049d25784b0c10c54b05e1fb` |
| [Build Tools](https://visualstudio.microsoft.com/wp-content/uploads/2026/07/Visual_Studio_2026-License-Diagnostic_and_Build_Tools_ENU-2-1.docx) | `ff03a242ec131e8353643612cdf58ae3d6cc9b51d7dce929351d140ba24a8b83` |
| [VC++ V14](https://visualstudio.microsoft.com/wp-content/uploads/2026/07/Visual-C-V14-License-Redistributable_and_Runtime_ENU-2-1.docx) | `08651651a7602fc7c0e2763de0fde1ff9f868df2780597cd1775ee9d6441c783` |

## What may leave the build machine

- **Windows SDK.** The [guard comparison](../../tools/rust-qa/prototype/msi/process-guard.md#build-and-verification)
  names Microsoft's [x64](https://api.nuget.org/v3-flatcontainer/microsoft.windows.sdk.cpp.x64/10.0.26100.9457/microsoft.windows.sdk.cpp.x64.nuspec)
  and [ARM64](https://api.nuget.org/v3-flatcontainer/microsoft.windows.sdk.cpp.arm64/10.0.26100.9457/microsoft.windows.sdk.cpp.arm64.nuspec)
  packages at `10.0.26100.9457`. Both require the [base package](https://api.nuget.org/v3-flatcontainer/microsoft.windows.sdk.cpp/10.0.26100.9457/microsoft.windows.sdk.cpp.nuspec)
  at that exact version. All three manifests declare
  `requireLicenseAcceptance=true` and point to the [same RTF](https://aka.ms/WinSDKLicenseURL)
  verified in the [SDK review](wix-microsoft.md#windows-sdk-and-visual-studio-rights).
  Section 1(c) covers compiling, verifying and archiving programs and
  certain build services. Section 2(a) separately governs distribution.
  The reviewed [REDIST list](https://learn.microsoft.com/en-us/legal/windows-sdk/redist)
  covers the linked results from the specified SDK import-library paths
  subject to those conditions. The manifest check involved no package
  installation. The installed directory version alone cannot identify
  the [servicing release](https://learn.microsoft.com/en-us/windows/apps/windows-sdk/downloads).
- **VC runtime.** The [old MSVC starter](prototype.md) can open Microsoft's
  download page. The [local test medium](../../tools/rust-qa/windows-local/desktop-connection/runtime_disc.py)
  stages a separate Microsoft installer. Check authorization before the
  [silent VM installation](../../tools/rust-qa/windows-local/desktop-connection/install_vc_runtime.ps1).
  The [V14 runtime terms](https://visualstudio.microsoft.com/license-terms/vs2026-ga-visualcpp-v14-redist-runtime/)
  allow installation and use but restrict onward distribution. A separate
  [Visual Studio grant](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution#visual-c-runtime-files)
  covers specified unmodified files for licensed users subject to its
  conditions. Keep the runtime installer outside the MSI and portable ZIP.
  The list does not settle the [static VC inputs](wix-microsoft.md#windows-sdk-and-visual-studio-rights)
  of the private WiX helper and Burn.
- **Application.** Compare the MSI, embedded streams and portable payload
  to the exact compiler receipts. Use [private link captures](../../tools/rust-qa/prototype/offline/windows/coff-inputs.md#compare-the-hosted-compiler-with-the-local-windows-guest)
  for retained VC or SDK contributions in the editor and worker. Keep the
  raw libraries and captures on the licensed machine. For each contribution
  document the Microsoft grant, downstream protections and compatibility
  with [AGPL sections 1, 6 and 10](../../LICENSE). A System Library finding
  affects source obligations. It cannot grant Microsoft redistribution
  rights or justify imposing extra terms on the AGPL code. Supply the
  source and rebuild instructions with tools acquired independently
  where required. Pending that review, RI-AC09 remains open.

## Separate the installed programs from the build tools

The [product comparison](../../tools/rust-qa/prototype/msi/private_receipts.py)
checks the hosted tool identity, compiler environments and direct PE imports
without starting a Windows program. The [installer inventory](../../tools/rust-qa/prototype/msi/inventory.md)
also checks the cabinet, embedded action and message resource. Treat the
following as distinct decisions for the operator.

| Material | Evidence to keep | Remaining decision |
| --- | --- | --- |
| Source-built WiX and Microsoft support assemblies | Source revision, SDK and compiler digests, host edition and tool versions | Confirm hosted use for each period. Keep the SDK and its native code on the authorized host. An installer recipient needs none of these build tools to run the application. |
| [Starter](../../tools/rust-qa/prototype/build_windows_launcher.py) | Single Rust object, no default libraries, `kernel32.lib` and `user32.lib` at `6860e960`, exact import names | Apply the SDK linked-output conditions to the applicable SDK contribution. No VC++ runtime installer is included. |
| [Process guard](../../tools/rust-qa/prototype/msi/process_guard.py) | Single Rust object, no default libraries, the same platform's `kernel32.lib` and `msi.lib`, five Kernel32 imports and MSI ordinal 145 | Review the linked result inside the MSI. The guard runs as an immediate action and is absent from the installed application directory. |
| [Message resource](../../tools/rust-qa/platform-logs/build_message_dll.py) | The resource-only link uses `/noentry`, `/nodefaultlib` and `Messages.res`. Verify its source, tools, image and event registration. | Preserve the project message text and check the actual SDK tool terms. Do not copy the SDK tools to the installed directory. |
| Editor and worker | Compare the [LLVM-MinGW objects](mingw-rights.md) for the current builds. Collect [historical MSVC evidence](#local-link-check-for-0caf8165) separately in a licensed x64 rebuild. | Check static contributions independently of runtime imports. Distinguish the Windows UCRT from the VC runtime. Reassess the exact selected files against the matching terms before distribution. |

For a recipient build, keep the compiler installation and raw import
libraries separate from the application source. Give the recipient
the tool versions, project source, modifications, notices and commands
to reproduce the outputs. A source tree containing third-party executable
assets requires its own redistribution review even if the build omits
those assets. Never offer the build cache as corresponding source.

### Observed in the paired build

For [0caf8165](candidate-artifacts.md#source-built-installer-at-0caf8165)
both product link jobs matched the Enterprise installation and all
three developer environments above. The portable ZIPs matched the
original compiler outputs. On both architectures the starter imported
three DLLs, the editor 26 and the worker 22. The editor and worker
each directly imported `VCRUNTIME140.dll` and Windows UCRT API sets.
Neither the runtime DLL nor its installer appears in the twelve-file
cabinet or the embedded guard. Provision the appropriate runtime from
an authorized source on a clean test machine. Check the installed
version and file path separately.

The compiler receipts list SQLite and ring static build directives for
the worker and no Cargo native build directives for the editor.
Those directives cannot establish which archive members survived
linking. In particular, do not infer a retained test object from a
library name. Keep the editor and worker at `NOASSERTION` pending
the object and distribution review.

The [product report](candidate-0caf8165.md#check-the-product-without-installing-it)
contains the starter and guard library digests, direct DLL names and
Cargo directives. The starter and guard shared the same kernel32
import library per architecture. Their other libraries matched the
reviewed platform pins. The x64 MSI received the guard with SHA-256
`4eae4154cf01481a9766a5321586518693f133ecf2b3701dc359f282aa3200fe`.
The experimental ARM64 guard was
`319efefa96d7f36e9f620988f704e0e9d21ef14410c565e6a3f4545cb0207b18`.
The two platform-specific compiler archives and the two payloads agree
on both resources and their receipts. This verifies file identity
without installing or licensing a runtime.

### Application compiler images

The setup logs of the [x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361290/job/155930898760)
and [ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361290/job/155930898849)
compiler jobs identify two different images. The first uses the
Windows Server image above. The second uses `windows-11-vs2026-arm64`
`20261213.244.1`. Its [Included Software manifest](https://github.com/actions/runner-images/blob/win11-vs2026-arm64/20261213.244/images/windows/Windows11-VS2026-Arm64-Readme.md)
has SHA-256 `bff3d05b977828c66daa3778cc6fb3da3817e89e12c00cfae2afe3b6cb5ca6e5`.
Both manifests list Enterprise 2026 `18.13.12503.80`, Windows Software
Development Kit `10.1.26100.9457` and SDK directory `10.0.26100.0`.
Both logs show Developer PowerShell `18.13.0` and native tools for the
intended architecture. All four application compiler receipts report
VC `14.52.37025` and SDK `10.0.26100.0`. Microsoft's
[release notes](https://learn.microsoft.com/en-us/windows/apps/windows-sdk/release-notes)
list SDK build `10.0.26100.9457` as released in September 2026. Preserve
both the package version and the build version. They cannot establish
the origin of every library byte or the user's rights.

### CRT evidence for the two MSIs

The [compiler archives](candidate-0caf8165.sha256) for `0caf8165`
and [historical controls](candidate-07e3a7ef.sha256) for `07e3a7ef`
passed SHA-256 comparison. For each program and architecture the entire
direct DLL-to-symbol list matched across these two revisions. All eight
PE delay-import directory entries were zero. The counts include named
and ordinal imports. The VC column counts symbols in `VCRUNTIME140.dll`.

| Program | Direct imports | VC | UCRT API sets | UCRT imports |
| --- | ---: | ---: | ---: | ---: |
| x64 editor | 380 | 9 | 6 | 80 |
| x64 worker | 267 | 12 | 8 | 39 |
| ARM64 editor | 366 | 9 | 6 | 70 |
| ARM64 worker | 260 | 12 | 8 | 38 |

All four current images import `_initterm`, `_initterm_e` and
`_initialize_narrow_environment`. [Microsoft's CRT table](https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-library-features?view=msvc-170)
identifies `msvcrt.lib` as a **static** native startup library even with
dynamic UCRT and VC runtime dependencies. The [historical x64 link records](cargo-notice-review-07e3a7ef.md#offline-replay)
matched the original `07e3a7ef` image digests. Both links read the two VC
archives from `VC/Tools/MSVC/14.52.37025/lib/x64`.
The SDK archive came from `Windows Kits/10/lib/10.0.26100.0/ucrt/x64`.

| Historical x64 input | SHA-256 in both links | Distinct member names observed by LLD |
| --- | --- | --- |
| `msvcrt.lib` | `e61d5927b64d5448675b403b3cb43c33ae737237408cc18a8944da3d27b8acdb` | 35 editor, 38 worker, including `exe_main.obj` and `initializers.obj` in both |
| `vcruntime.lib` | `54707f836c459a6bab635ca0f91f46f25bab88559b40c6d69ed36c7a1563481b` | `VCRUNTIME140.dll` and `softmemtag.obj` in both |
| `ucrt.lib` | `7ef4eac926bf597d2f243f16cdfed7e0db22cb3ca34a1d7e088a84c994a03d66` | Six editor and eight worker API set names |

The historical x64 archives include matching import records by DLL and
symbol for all 89 editor and 51 worker VC and UCRT imports at both
revisions. Member reads can include discarded sections. Equal imports do not
establish identical static code across revisions or architectures.
For a separate [starter and guard comparison](../../tools/rust-qa/prototype/msi/rebuild-imports.md)
use the single-object links. Neither one needs CRT startup.

For the rights decision, keep these three cases separate.

1. For an SDK archive in the listed `ucrt` directory, verify the
   unmodified input and the conditional SDK linked-result grant above.
2. For any retained VC startup, helper or data contribution, identify
   the actual toolset agreement. The [2026 Visual C++ Runtime Files list](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution#visual-c-runtime-files)
   covers the specified `VC\redist` tree subject to exclusions and
   separately names an MFC DLL under `VC\Tools`. No entry identified
   here names either VC archive or its directory. Microsoft's technical
   description of static linking establishes no separate grant. Obtain
   an applicable basis for **linked output**, including downstream
   conditions, before relying on these inputs. The omission alone
   cannot establish a prohibition.
3. For the separately installed runtime, the V14 installation right
   and a Visual Studio user's redistribution right are different.
   No stand-alone DLL or runtime setup redistribution is required by
   this packaging design. This leaves the linked-output question intact.

Under [AGPL section 1](../../LICENSE), record which major OS component
or compiler was used, whether its normal package includes the item
as a separate component and whether it serves solely to enable
use with that component or implements a Standard Interface with a
publicly available source implementation. Apply this individually
to the SDK, VC startup and runtime items. A DLL name or installation
alongside a compiler is insufficient. In particular the recorded
linker is Rust's LLD. Finding VC on a host does not establish that
a given program used the VC compiler or that Rust ships VC startup
code. Check for actual compiler use when considering a compiler-based
exception, including any native C objects in the worker.

Microsoft's [component diagram](https://github.com/microsoft/STL/blob/7581ffdf333eb8d85f5daf254687a0cc332f9336/README.md#block-diagram)
separates VCStartup and its initialization code from the open-source STL.
The [STL license](https://github.com/microsoft/STL/blob/7581ffdf333eb8d85f5daf254687a0cc332f9336/LICENSE.txt#L205-L210)
provides no evidence that those startup objects carry the same grant.
[Microsoft's deployment guidance](https://learn.microsoft.com/en-us/cpp/windows/deployment-in-visual-cpp?view=msvc-170#static-linking)
describes static linking. Verify rights under the applicable agreement.
The [GNU Windows runtime example](https://www.gnu.org/licenses/gpl-faq.en.html#WindowsRuntimeAndGPL)
addresses a separately supplied dynamic runtime for GPL software.
It cannot settle whether these embedded objects qualify in this AGPL
Rust build. See the [alternative link and outstanding checks](windows-gnullvm.md)
and [replacement notices](mingw-rights.md). Previous use of the SDK
and WiX remains a separate operator question.

### Compare the import evidence

Use Python 3.13 from the observer root. Set `current` and `previous`
to the authenticated private transfer ZIPs for `0caf8165` and
`07e3a7ef` respectively. The historical transfer must include both
[reference archives](cargo-notice-review-07e3a7ef.md#offline-replay).
Expect equal import digests by architecture and role across revisions.
Compare the historical member names and hashes with the table.

```bash
python3 -IB - "$current" "$previous" <<'PY'
import hashlib, io, json, struct, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, "tools/rust-qa/windows-imports")
from formats import pe_imports

def digest(data):
    return hashlib.sha256(data).hexdigest()

current = {}
with tempfile.TemporaryDirectory() as work:
    for rev, transfer in zip(("0caf8165", "07e3a7ef"), sys.argv[1:], strict=True):
        lines = Path(f"docs/rust/candidate-{rev}.sha256").read_text().splitlines()
        with zipfile.ZipFile(transfer) as outer:
            for arch, machine in [("x64", 0x8664), ("arm64", 0xaa64)]:
                (pin, name), = (s.split() for s in lines if f"windows-compiler-{arch}-" in s)
                data = outer.read("archives/" + name)
                assert digest(data) == pin
                pkg = zipfile.ZipFile(io.BytesIO(data))
                for role, exe in [("desktop", "immich-folder-watch.exe"),
                                  ("worker", "immich-folder-watch-worker.exe")]:
                    image = Path(work) / exe
                    raw = pkg.read(f"prototype-{role}/{exe}")
                    image.write_bytes(raw)
                    pe, = struct.unpack_from("<I", raw, 60)
                    assert struct.unpack_from("<Q", raw, pe + 24 + 112 + 13*8) == (0,)
                    imports = pe_imports(image, machine)
                    if rev == "0caf8165":
                        current[arch, role] = imports
                    else:
                        assert imports == current[arch, role]
                    assert {"_initterm", "_initterm_e", "_initialize_narrow_environment"} <= set(
                        imports["api-ms-win-crt-runtime-l1-1-0.dll"])
                    ucrt = [v for k, v in imports.items() if k.startswith("api-ms-win-crt-")]
                    keys = json.dumps(imports, sort_keys=True, separators=(",", ":"))
                    print(rev, arch, role, sum(map(len, imports.values())),
                          len(imports["VCRUNTIME140.dll"]), len(ucrt), sum(map(len, ucrt)),
                          digest(keys.encode()))
                    if rev == "07e3a7ef" and arch == "x64":
                        payload = outer.read(f"checks/{role}.zip")
                        source = Path("docs/rust/cargo-notice-review-07e3a7ef.md").read_text()
                        assert any(line.startswith(f"| {role}.zip |") and digest(payload) in line
                                   for line in source.splitlines())
                        index = json.loads(zipfile.ZipFile(io.BytesIO(payload)).read("index.json"))
                        assert index["imageSha256"] == digest(raw)
                        for path, row in index["files"].items():
                            if Path(path).name.lower() in {"msvcrt.lib", "vcruntime.lib", "ucrt.lib"}:
                                names = row["observedMemberNames"]
                                print(path, row["sha256"], len(names), sorted(names))
                                for dll in names:
                                    if dll.lower().endswith(".dll"):
                                        available = {m.get("importSymbol") for m in row["members"]
                                                     if m["name"] == dll}
                                        assert set(imports[dll]) <= available
PY
```

### Hosted x64 sections at 0caf8165

The [compile-only reference run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50539768610)
used observer `0edf2835` and the archived `0caf8165` product tree.
The [link observer](../../tools/rust-qa/prototype/offline/windows/coff-inputs.md#compare-the-hosted-compiler-with-the-local-windows-guest)
compared the ordinary compiler image and the image from the captured
link. Both matched the installed file digest for each application.
Both compiler receipts matched byte for byte. The two artifacts
contain JSON only. No product executable ran.

| Program | Original Actions archive SHA-256 | Captured Cargo targets with observed member names / input only / absent |
| --- | --- | --- |
| [Editor](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50539768610/artifacts/17331151375) | `8d98e19959718f841003885fbc764f22e07eb97583d1657b825fa4fe3a0d57ad` | 82 / 37 / 8 |
| [Worker](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50539768610/artifacts/17331230427) | `8e8ed1ec84c6c36d78a88337c77ecd7c9bba18e80c392143863b7a630aaf6614` | 75 / 51 / 2 |

The following counts require a nonempty mapped input section, a
unique archive member, an observed member name and its recorded digest.
The byte totals include zero-initialized data. The last column counts
sections whose names begin with `.text`. Rust code generation units,
direct imports and linker-generated content fall outside these counts.

| Program | Input | Members | Section bytes | Code section bytes |
| --- | --- | ---: | ---: | ---: |
| Editor | `msvcrt.lib` | 30 | 4,365 | 2,867 |
| Editor | `vcruntime.lib` | 1 | 8 | 0 |
| Worker | `MSVCRT.lib` | 32 | 4,939 | 3,417 |
| Worker | `vcruntime.lib` | 1 | 8 | 0 |
| Worker | ring | 24 | 361,001 | 174,498 |
| Worker | SQLite | 1 | 1,558,108 | 1,360,402 |

Both VC archives and the UCRT import archive matched the historical
hashes above. The two new images include `exe_main.obj` and
`initializers.obj` from the VC startup library. The only mapped
`vcruntime.lib` object is `softmemtag.obj` with eight bytes in
`.00cfg`. Five additional editor and six additional worker startup
objects were read without a nonempty section attributed to them.
The separate runtime installer cannot resolve the licensing of
these static contributions. The terms for linked results remain
unresolved on the evidence above. No ARM64 map was collected.

The worker's SQLite object and 24 ring native objects have nonempty
sections. All twelve pregenerated ring NASM objects matched the
original crate. Of the 28 native objects in the captured ring archive,
four had neither an observed member name nor a mapped contribution.
They end in `constant_time_test.o`, `curve25519_64_adx.o`, `gfp_p256.o`
and `p256.o`. The test library directive alone had left this uncertain.
Retain the [source credits](cargo-math-resolution.md#ring-grant-scope)
regardless of the member selection.

Repeat offline with Python 3.13 from the observer checkout after
[verifying and extracting the original transfer](candidate-0caf8165.md#verify-the-transfer).
Set `evidence` to the private review's `reference` directory or put the
two original Actions ZIPs above into a new directory as `desktop.zip`
and `worker.zip`. Use a fresh private directory for two original crates.
Compare the output with the tables above. The editor import library
also matched the original `windows_x86_64_msvc` archive. The counts
refer only to x64. Keep the two JSON pairs with the review.

```bash
set -euo pipefail
work=$(mktemp -d "$results/sections-XXXXXXXX")
python3.13 -IB - "$area" "$evidence" "$work" <<'PY'
import hashlib, json, sys, tarfile
from collections import Counter
from pathlib import Path, PureWindowsPath
from zipfile import ZipFile

sys.path[:0] = ["tools/rust-qa/prototype/offline", "tools/rust-qa/prototype/offline/windows"]
import cargo_link_inputs as cargo
import coff_provenance as coff
import reference_link as link

area, evidence, work = map(Path, sys.argv[1:])
rev = link.SOURCE_BUILT
pins = {"worker": "8e8ed1ec84c6c36d78a88337c77ecd7c9bba18e80c392143863b7a630aaf6614",
        "desktop": "8d98e19959718f841003885fbc764f22e07eb97583d1657b825fa4fe3a0d57ad"}
with tarfile.open(area/"windows-x64-sources/windows-x64-sources.tar", "r|") as kit:
    for member in kit:
        for crate in coff.CRATES:
            name = crate + ".crate"
            if member.name == "inputs/artifacts/rust/assessment-cache/registry/cache/reviewed/" + name:
                with (work/name).open("xb") as out:
                    out.write(kit.extractfile(member).read())
originals = coff.original_objects(work)
for role, pin in pins.items():
    path = evidence/(role + ".zip")
    source = "prototype-" + role
    filename = "compiler.json" if role == "desktop" else "build.json"
    raw = (area/"windows-compiler-x64"/source/filename).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == link.RECEIPTS[rev][role]
    units, ambiguous = cargo.windows_capture(path, pin, rev, role, link.IMAGES[rev][role],
                                             link.RECEIPTS[rev][role], json.loads(raw))
    assert not ambiguous
    with ZipFile(path) as capture:
        report = json.loads(capture.read("comparison.json"))
        index = json.loads(capture.read("index.json"))
    assert report["source"] == link.SOURCE[rev]
    files = coff.normalized(index)[1]
    if role == "desktop":
        assert files[coff.IMPORT]["sha256"] == originals[coff.IMPORT]
    else:
        native = coff.native_objects(files, originals)
        print("Unobserved ring objects", native["ring"]["unobserved"])
    sizes, counts, code = Counter(), Counter(), Counter()
    for name, row in report["nativeContributions"].items():
        lib = Path(row["archive"]).name
        record = files[lib]
        assert row["candidates"] == 1
        assert name in {n.lower() for n in record["observedMemberNames"]}
        matches = [m for m in record["members"] if PureWindowsPath(m["name"]).name.lower() == name]
        assert [m["sha256"] for m in matches] == [row["memberSha256"]]
        counts[lib] += 1
        sizes[lib] += sum(row["sections"].values())
        code[lib] += sum(n for k,n in row["sections"].items() if k.startswith(".text"))
    print(role, Counter(r["stage"] for r in units.values()))
    for lib in sorted(counts):
        print(lib, counts[lib], sizes[lib], code[lib], files[lib]["sha256"])
PY
```

### Local link check for 0caf8165

**Not run on the local Windows x64 VM.** Use a disposable standard
account on a licensed host with the VC tools and SDK above. This
[reference build](../../tools/rust-qa/prototype/offline/windows/coff-inputs.md#compare-the-hosted-compiler-with-the-local-windows-guest)
fetches source archives. Keep the [disconnected rebuild](../../tools/rust-qa/prototype/msi/offline-msi.md#disconnected-windows-x64-comparison)
separate. The historical `capture_replay.py` accepts only `6dc70469`.

Prepare a new clean checkout at `0caf8165` under `C:\q\project`.
Use Git Bash with `python3` and run
`bash tools/rust-qa/install-toolchain.sh x86_64-pc-windows-msvc`
there. Use native x64 Python 3.13 as `python.exe`. Start PowerShell 7
in a **separate observer checkout** of `rewrite/rust` containing
`0edf2835` or later. Record both revisions. Use a fresh
`C:\q\review` path.

```powershell
$ErrorActionPreference = 'Stop'
$revision = '0caf81653c615fa148419f7e68d19b46aa8a39ba'
$observer = (Resolve-Path .\tools\rust-qa\prototype\offline\windows\reference_link.py).Path
$python = (Get-Command python.exe -CommandType Application | Select-Object -First 1).Source
$env:GITHUB_WORKSPACE = (Resolve-Path C:\q\project).Path
Set-Location $env:GITHUB_WORKSPACE
if ((git rev-parse HEAD) -ne $revision) { throw 'Wrong package revision' }
. .\tools\rust-qa\enter-windows-build.ps1 -Architecture x64
foreach ($role in 'desktop','worker') {
    $out = "C:\q\review\$role"
    & $python -B $observer $role $out --revision $revision --index-python $python
    if ($LASTEXITCODE) { throw "Link or comparison failed for $role" }
    $r = Get-Content -Raw "$out\comparison.json" | ConvertFrom-Json -AsHashtable
    $idx = Get-Content -Raw "$out\index.json" | ConvertFrom-Json -AsHashtable
    if (!$r.matchesOriginal -or !$r.nativeContributions.Count -or
        $r.role -ne $role -or $r.revision -ne $revision -or
        $idx.imageSha256 -ne $r.expectedImage -or $idx.mapSha256 -notmatch '^[a-f0-9]{64}$' -or
        $r.indexSha256 -ne (Get-FileHash "$out\index.json" -Algorithm SHA256).Hash) {
        throw "Unmatched link for $role"
    }
    $idx.mapSha256
    foreach ($entry in $r.nativeContributions.GetEnumerator()) {
        $row = $entry.Value
        if (!$row.archive) {
            Write-Warning "No unique archive for $($entry.Key)"
            continue
        }
        $lib = $idx.files[$row.archive]
        $members = @($lib.members | Where-Object {
            ($_.name -split '[/\\]')[-1] -eq $entry.Key
        })
        if ($row.candidates -ne 1 -or $members.Count -ne 1 -or
            $members[0].sha256 -ne $row.memberSha256) {
            throw "Check member $($entry.Key) in $($row.archive)"
        }
    }
    $r.nativeContributions | ConvertTo-Json -Depth 6
}
```

Expect two matching images and matching compiler receipt content.
Retain both JSON pairs locally. The observer checks `mapSha256`
against the temporary map before recording `nativeContributions`.
The command above checks `indexSha256` and the archive member
references. It prints each map digest for the private record. The
raw map expires with the temporary link directory. Absolute paths can
differ between machines, so compare mapped sections and member
digests across hosts. Report any difference in receipt bytes.
A failed match is a different sample. For each nonempty native section
record the archive, member, digest, byte count and applicable terms.
Keep unmatched and ambiguous rows unresolved. Check VC startup and
helper objects separately from SDK imports. Never extrapolate this
x64 evidence to ARM64. ARM64 acceptance remains build-only.

### Before any external transfer

Record the result for each applicable grant privately. In particular,
compare the Windows SDK section 2(a) and the Visual Studio **Distributable
Code** clauses separately. Both require significant functionality and
downstream protection. Check the different indemnity wording. The cited
Enterprise terms except claims based solely on the distributable code.
The cited SDK clause has no matching exception. Its linked-library,
Microsoft-platform, setup, notice and copyright conditions also apply
where relevant. Preserve a valid copyright notice identifying the actual
rightsholder. Do not infer this identity from the MSI manufacturer field.

The exclusion wording addresses source code of Microsoft distributable
code. It does not by itself determine the licensing of independent Rust
sources. Check whether each retained component can be supplied under
its applicable terms while preserving recipients' rights under
[AGPL sections 6, 10 and 12](../../LICENSE). If these conditions cannot
both be met, withhold that distribution and resolve the grant or remove
the contribution. Record a written basis for any exception relied upon.
An empty importer list, a successful link or an SPDX marker cannot
substitute for this decision.

## Public agreement texts

On 2026-12-21 the two previously unavailable English pages returned
HTTP 200 using Python. A separate curl attempt still returned HTTP 500.
These findings narrow the questions for each hosted job. Record the
actual contracting entity, plan, order, effective versions and any
separate authorizations. A public repository does not identify the plan.

| Applicable route | What to verify |
| --- | --- |
| Direct GitHub Customer Agreement | [General Terms](https://github.com/customer-terms/general-terms?locale=en-US), March 2025, sections 1.1–1.5, 1.10, 1.12, 10.3 and definitions. Verify the ordered products, internal purpose, term, individual assignments, sharing and reassignment history. Product-specific terms have priority for that product. The defined Software concerns Enterprise Server. Do not treat this as permission to transfer the runner or its tools. |
| Enterprise Cloud under those or applicable legacy terms | [Enterprise Cloud terms](https://github.com/customer-terms/github-enterprise-cloud-product-specific-terms?locale=en-US), October 2024, sections 1–4. Check rights for third-party content, public use through service features, incidental copies by GitHub and contributions under the repository license. Section 4 directs non-GitHub product use to the applicable publisher terms. Obtain evidence of coverage for the specific Visual Studio installation. |
| Microsoft purchase | Both introductions expressly exclude this route. Use the [Microsoft agreement checks](#choose-the-agreement-for-the-hosted-jobs) and the Actions terms applicable to the order. |
| Account governed by the [Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#d-user-generated-content) | April 27, 2026, D.1 and D.3–8. Check permission to post, allow hosting and service use including public forks, and contribute under the repository license unless separately agreed. Lawful public access does not settle third-party republication rights. |

Review the [Actions terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions),
August 27, 2026, together with the applicable main agreement. Record
the development or test purpose, one licensed user at a time per VM
and absence of remote desktop use. The authorized developer provision
there names Apple software. It cannot establish an equivalent Microsoft
grant. Retain the provider coverage or assignment identified in the
[host review](#choose-the-agreement-for-the-hosted-jobs).

For the current diagnostic, distinguish checked-in project recipes,
third-party inputs acquired on the guest and the two JSON outputs.
Review the exact channel for every earlier installer or SDK transfer.
Do not assume that uploading upstream sources or a third-party tool as
a project contribution is authorized. Verify the separate [WiX and
product source requirements](wix-operator-e2845a6c.md#two-different-source-obligations)
even when a recipient can obtain the same bytes independently.

### Repeat the text comparison

Use Bash, GNU coreutils, Python 3.12 or 3.13 and public HTTPS on Linux.
Use private temporary storage. Both interpreters matched the 193 and
60 text fragments on December 21. Compare the page versions and read
the applicable sections. If the website changes, review the actual
documents before updating any comparison. The hashes cover stripped
nonempty HTML text fragments inside `main` excluding scripts, in order
with LF, including page headings. They do not authenticate an order.

```bash
set -euo pipefail
umask 077
terms=$(mktemp -d)
python3 -IB - "$terms" <<'PY'
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.request import urlopen

class Reader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.main = self.script = False

    def handle_starttag(self, tag, attrs):
        if tag in ('main', 'script'):
            setattr(self, tag, True)

    def handle_endtag(self, tag):
        if tag in ('main', 'script'):
            setattr(self, tag, False)

    def handle_data(self, data):
        if self.main and not self.script and data.strip():
            self.parts.append(data.strip())

for page in ('general-terms', 'github-enterprise-cloud-product-specific-terms'):
    url = 'https://github.com/customer-terms/' + page
    path = Path(sys.argv[1]) / (page + '.html')
    with urlopen(url + '?locale=en-US', timeout=45) as response:
        if response.url not in (url, url + '?locale=en-US') or response.status != 200:
            raise ValueError('Check hosted terms location')
        path.write_bytes(response.read())
    reader = Reader()
    reader.feed(path.read_text(encoding='utf-8'))
    reader.close()
    print(path.name, len(reader.parts), reader.parts[-1])
    path.with_suffix('.txt').write_bytes(('\n'.join(reader.parts) + '\n').encode())
PY
(cd "$terms" && sha256sum --strict -c - <<'SUMS'
7fccf6c5265dfde5f0c3a61b30d51698744301db5b6a15abe01da74cd48595af  general-terms.txt
d89ff5fcf7da40cd8c3d9e647dfbd89854c0d51d238211cc6fe7a5dd7e604cd6  github-enterprise-cloud-product-specific-terms.txt
SUMS
)
```
