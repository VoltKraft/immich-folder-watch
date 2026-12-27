# Private Windows x64 desktop build

Verify the original ZIP against its authenticated Actions digest before use.
Check the full revision in SOURCE.txt, compiler.json and project/REVISION.txt
against the workflow commit. Compare the SHA-256 of project/SHA256SUMS
with SOURCE.txt. Keep this archive together including the six project files.
The standalone desktop does not include the worker or the MSI.

For the 14-change product compare [both MSVC notices](../../../../docs/rust/regular-fixtures.md)
and use the desktop registry without the six prebuilt files.

## Restore and build

Use a fresh private Windows x64 guest, a short path, Git Bash, PowerShell,
Python 3.12 or later and authorized Visual C++ tools and Windows SDK.
Compare versions with compiler.json. Allow HTTPS to the pinned upstreams.
In Git Bash set PROJECT to the absolute extracted project/ directory,
REVISION to the trusted full commit and dest to a new checkout path.

```bash
set -euo pipefail
[[ $REVISION =~ ^[a-f0-9]{40}$ ]]
(cd "$PROJECT" && sha256sum --strict -c SHA256SUMS)
cmp "$PROJECT/REVISION.txt" <(printf '%s\n' "$REVISION")
mkdir "$dest"
cd "$dest"
git init -q --template=
printf '%s\n' "$REVISION" > .git/shallow
git index-pack --stdin < "$PROJECT/project.pack"
git -c core.autocrlf=false checkout -q --detach "$REVISION"
git fsck --full --no-dangling
test "$(git rev-list --count HEAD)" = 1
bash tools/rust-qa/install-toolchain.sh x86_64-pc-windows-msvc
```

Open a new PowerShell in that checkout.

```powershell
$ErrorActionPreference = 'Stop'
$env:GITHUB_WORKSPACE = (Get-Location).Path
. ./tools/rust-qa/enter-windows-build.ps1 -Architecture x64
python -B tools/rust-qa/gui/prototype_build.py --target x86_64-pc-windows-msvc --product-only
if ($LASTEXITCODE) { throw 'Build failed' }
$dir = 'artifacts/rust/local-vm-inputs/prototype-desktop'
Get-FileHash "$dir/immich-folder-watch.exe"
```

Check the output against executableSha256 in the new compiler.json.
Compare the original and rebuilt hashes, source digests, compiler units
and tool versions separately. Record differences. No execution is required.
See project/README.md and inputs.json for the external source inventory
and separate Linux verification steps. The build downloads external
inputs. The private download alone does not ensure ongoing source access.

## Notices and rights

See third-party-notices.zip for the package and font index in manifest.json,
copyright lines and trademarks, crate texts and repository supplements.
The fonts use OFL-1.1.txt and OFL-CJK-1.1.txt. See GPL-3.0.txt for the
indicated third-party adaptations. Some notices also cover build inputs
or unused code. The windows-rs import library uses the Microsoft MIT option.
See crates/windows_x86_64_msvc-0.52.6/license-mit and license-apache-2.0.

Read rust-runtime-credits.txt and windows-division-notice.txt in the archive.
The GNU LLVM inventory describes separate builds. Check the actual MSVC
startup objects, SDK and runtime rights independently before redistribution.
No Visual C++ runtime DLL is supplied. Use an authorized host.
