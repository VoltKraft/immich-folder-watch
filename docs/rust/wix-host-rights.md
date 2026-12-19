# Windows build hosts and private installer review

**Keep the compiler and test media private.** This review identifies the
hosted tool edition and separates its use from licensing a copy of the
tools for someone else. The operator's agreement, assigned users and
permitted build devices remain unverified. No account or payment data
was inspected. Keep these records outside the repository and CI logs.
Handle [previous WiX binary use](wix-operator-history.md) separately.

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
- **VC runtime.** The [starter](prototype.md) can open Microsoft's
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
  to the exact compiler receipts. Use [private link captures](../../tools/rust-qa/prototype/offline/windows/coff-inputs.md#capture-in-the-native-build)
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
| [Starter](../../tools/rust-qa/prototype/build_windows_launcher.py) | Single Rust object, no default libraries, `kernel32.lib`, `shell32.lib` and `user32.lib`, exact import names | Apply the SDK linked-output conditions to the applicable SDK contribution. No VC++ runtime installer is included. |
| [Process guard](../../tools/rust-qa/prototype/msi/process_guard.py) | Single Rust object, no default libraries, the same platform's `kernel32.lib` and `msi.lib`, five Kernel32 imports and MSI ordinal 145 | Review the linked result inside the MSI. The guard runs as an immediate action and is absent from the installed application directory. |
| [Message resource](../../tools/rust-qa/platform-logs/build_message_dll.py) | The resource-only link uses `/noentry`, `/nodefaultlib` and `Messages.res`. Verify its source, tools, image and event registration. | Preserve the project message text and check the actual SDK tool terms. Do not copy the SDK tools to the installed directory. |
| Editor and worker | Collect the [COFF evidence](../../tools/rust-qa/prototype/offline/windows/coff-inputs.md#capture-in-the-native-build) in a licensed x64 rebuild, including the actual object members and retained contributions. | Check static contributions independently of runtime imports. Distinguish the Windows UCRT from the VC runtime. Reassess the exact selected files against the matching terms before distribution. |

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
