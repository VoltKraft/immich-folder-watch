from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
WINDOWS_CANDIDATE = "rust-candidate-windows.yaml"
WINDOWS_REFERENCE_LINK = "rust-windows-x64-reference-link.yaml"
HISTORICAL_PREFIXES = ("rust-windows-", "rust-wix-")
HISTORICAL_GUARD = ("github.ref == 'refs/heads/rewrite/rust' && github.event.repository.visibility == 'private' "
                    "&& github.event_name == 'workflow_dispatch' && inputs.historical_tools")
MIXED_ASSESSMENTS = ("rust-desktop-assessment.yaml", "rust-feasibility.yaml", "rust-realtime.yaml")
PWSH = os.environ.get("IFW_TEST_PWSH") or shutil.which("pwsh")


def workflow_script(step_name: str) -> str:
    """Read the exact WinGet inline script, so tests exercise deployed source."""
    source = (WORKFLOWS / "winget.yaml").read_text()
    step = source.split(f"      - name: {step_name}\n", 1)[1]
    step = step.split("\n      - ", 1)[0]
    return "\n".join(line[10:] for line in step.split("        run: |\n", 1)[1].splitlines())


class WorkflowSecurityPolicyTests(unittest.TestCase):
    def test_external_actions_and_containers_are_immutable(self):
        for path in WORKFLOWS.glob("*.yaml"):
            for reference in re.findall(r"^\s*(?:- )?uses: (\S+)", path.read_text(), re.M):
                if not reference.startswith("./"):
                    with self.subTest(workflow=path.name, reference=reference):
                        self.assertRegex(reference, r"@[0-9a-f]{40}$")
            for image in re.findall(r"^\s*image: (\S+)", path.read_text(), re.M):
                self.assertRegex(image, r"@sha256:[0-9a-f]{64}$")

    def test_release_permissions_do_not_reach_build_jobs(self):
        source = (WORKFLOWS / "release.yaml").read_text()
        self.assertIn("\npermissions:\n  contents: read\n", source.split("\njobs:", 1)[0])
        jobs = dict(re.findall(r"^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)", source.split("\njobs:\n", 1)[1], re.M | re.S))
        for name, job in jobs.items():
            scopes = re.findall(r"^      ([\w-]+): (read|write)$", job, re.M)
            allowed = {"contents": "write"} if name == "publish-release" else {"actions": "write"} if name.startswith("trigger-") else {}
            self.assertEqual(dict(scopes), allowed, name)
        for name in ("prepare-release", "build-windows", "build-flatpak", "publish-release"):
            self.assertIn("persist-credentials: false", jobs[name], name)

    def test_pages_smoke_uses_production_upload_pin_without_deployment_permissions(self):
        production = (WORKFLOWS / "flatpak-pages.yaml").read_text()
        smoke = (WORKFLOWS / "pages-artifact-validation.yaml").read_text()
        pattern = r"uses: actions/upload-pages-artifact@([0-9a-f]{40})"
        self.assertEqual(re.findall(pattern, smoke), re.findall(pattern, production))
        self.assertIn("\npermissions:\n  contents: read\n", smoke)
        self.assertNotRegex(smoke, r"(?m)^\s*[\w-]+: write\s*$")
        self.assertNotIn("secrets.", smoke)
        self.assertNotIn("environment:", smoke)
        self.assertNotIn("uses: actions/deploy-pages@", smoke)
        downloads = re.findall(r"uses: actions/download-artifact@([0-9a-f]{40})[^\n]*\n(.*?)(?=\n      -|\Z)", smoke, re.S)
        self.assertEqual(len(downloads), 2)
        self.assertEqual(downloads[0][0], downloads[1][0])
        for _, settings in downloads:
            self.assertIn("artifact-ids: ${{ steps.upload.outputs.artifact_id }}", settings)
        self.assertNotIn("continue-on-error: true", smoke.split("      - name: Retry the exact", 1)[1])

    def check_rust_workflow(self, filename, expected_actions):
        source = (WORKFLOWS / filename).read_text()
        if filename.startswith(HISTORICAL_PREFIXES):
            self.assertNotIn("\n  push:", source)
            self.assertIn(HISTORICAL_GUARD, source)
        else:
            self.assertIn("branches: [rewrite/rust]", source)
        self.assertIn("if: github.ref == 'refs/heads/rewrite/rust'", source)
        self.assertIn("\npermissions:\n  contents: read\n", source)
        self.assertNotRegex(source, r"(?m)^\s*[\w-]+: write\s*$")
        self.assertNotIn("secrets.", source)
        self.assertNotIn("secrets: inherit", source)
        self.assertNotIn("environment:", source)
        self.assertIn("persist-credentials: false", source)
        self.assertIn("${{ github.sha }}", source)
        actions = re.findall(r"^\s*- uses: (\S+)|^\s*uses: (\S+)", source, re.M)
        self.assertEqual({(first or second).split("@", 1)[0] for first, second in actions}, expected_actions)
        # Release listens to the exact CI workflow name. Rust feasibility work
        # must remain outside that publication event chain even if it succeeds.
        name = re.search(r"^name: (.+)$", source, re.M).group(1)
        release = (WORKFLOWS / "release.yaml").read_text()
        trigger = release.split("\npermissions:", 1)[0]
        self.assertNotIn(name, trigger)
        self.assertNotRegex(source, r"(?i)gh\s+(release|workflow)|dispatches|deploy-pages|flatpak\s+build-update-repo")

    def test_rust_reference_is_branch_bound_and_cannot_publish(self):
        self.check_rust_workflow("rust-compatibility.yaml",
                                 {"actions/checkout", "actions/setup-dotnet", "actions/upload-artifact"})

    def test_historical_windows_builds_require_an_explicit_private_dispatch(self):
        for workflow in WORKFLOWS.glob("rust-*.yaml"):
            text = workflow.read_text()
            with self.subTest(workflow=workflow.name):
                if workflow.name.startswith(HISTORICAL_PREFIXES):
                    trigger, jobs = text.split("\njobs:\n", 1)
                    reusable = workflow.name == "rust-windows-arm64-notification.yaml"
                    self.assertEqual(re.findall(r"^  ([a-z_]+):$", trigger, re.M),
                                     ["workflow_dispatch", "workflow_call"] if reusable else ["workflow_dispatch"])
                    blocks = re.findall(r"^  [\w-]+:\n(.*?)(?=^  [\w-]+:\n|\Z)", jobs, re.M | re.S)
                    self.assertTrue(blocks)
                    for block in blocks:
                        condition, = re.findall(r"^    if: (.+)$", block, re.M)
                        if workflow.name == "rust-windows-arm64-writer.yaml":
                            prefix = "github.repository == 'VoltKraft/immich-folder-watch' && "
                            self.assertTrue(condition.startswith(prefix))
                            condition = condition.removeprefix(prefix)
                        if reusable:
                            self.assertTrue(condition.startswith(HISTORICAL_GUARD + " && ("))
                            self.assertNotIn("||", re.sub(r"\([^()]*\)", "", re.sub(r"\([^()]*\)", "", condition)))
                        else:
                            self.assertEqual(condition, HISTORICAL_GUARD)
                        if "uses: ./.github/workflows/rust-windows-arm64-notification.yaml" in block:
                            self.assertIn("historical_tools: ${{ inputs.historical_tools }}", block)
                elif workflow.name in MIXED_ASSESSMENTS:
                    self.assertIn("runs-on: ${{ matrix.runner }}", text)
                    matrix = " ".join(text.split("        include: >-", 1)[1].split("    env:", 1)[0].split())
                    prefix = ("${{ fromJSON(github.event_name == 'workflow_dispatch' && "
                              "github.event.repository.visibility == 'private' && inputs.historical_tools && '")
                    self.assertTrue(matrix.startswith(prefix) and matrix.endswith("') }}"))
                    manual, ordinary = map(json.loads, matrix[len(prefix):-5].split("' || '"))
                    self.assertEqual(manual, [{"runner": "windows-11-arm", "target": "aarch64-pc-windows-msvc", "arch": "arm64"}])
                    self.assertEqual(ordinary, [
                        {"runner": "ubuntu-24.04", "target": "x86_64-unknown-linux-gnu", "arch": "x64"},
                        {"runner": "ubuntu-24.04-arm", "target": "aarch64-unknown-linux-gnu", "arch": "arm64"},
                    ])
                else:
                    # Shipping .NET oracles do not compile Rust, CodeQL runs on Linux.
                    self.assertNotRegex(text, r"(?i)enter-windows-build|vswhere|wixtoolset|wix_sdk_build")
                    if workflow.name not in ("rust-compatibility.yaml", "rust-legacy-install.yaml"):
                        self.assertNotRegex(text, r"windows-(?:20\d\d|11-arm|latest)")
                    continue
                self.assertRegex(text, r"  workflow_dispatch:\n    inputs:\n      historical_tools:\n"
                                       r"        description: [^\n]+\n        type: boolean\n        default: false\n")

    def test_wix_native_probe_limits_inputs_and_only_retains_the_report(self):
        name = "rust-wix-native-source.yaml"
        self.check_rust_workflow(name, {"actions/checkout", "actions/upload-artifact"})
        source = (WORKFLOWS / name).read_text()
        self.assertIn("arch: [x64, arm64]", source)
        self.assertIn("runs-on: windows-2025", source)
        self.assertNotIn("wixnative.exe", source.lower())
        self.assertIn("-host_arch=x64 -arch=%TARGET_ARCH%", source)
        self.assertEqual(re.findall(r"https://\S+", source), [
            "https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7'"])
        digest = "9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30"
        self.assertLess(source.index(digest), source.index("wix_native_probe.py", source.index("jobs:")))
        self.assertEqual(re.findall(r"^ +path: (.+)$", source, re.M), ["native.json"])
        self.assertNotRegex(source, r"(?i)nuget|dotnet|msbuild|wix\.exe|\.nupkg|msiexec")

    def test_wix_sdk_build_retains_only_the_private_compilation_record(self):
        name = "rust-wix-sdk-source.yaml"
        self.check_rust_workflow(name, {"actions/checkout", "actions/setup-dotnet", "actions/upload-artifact"})
        source = (WORKFLOWS / name).read_text()
        self.assertIn("runs-on: windows-2025", source)
        self.assertIn("layout: [full, fixture]", source)
        self.assertEqual(re.findall(r"^ +path: (.+)$", source, re.M), ["|"])
        self.assertIn("path: |\n            sdk.json\n            host.json\n          if-no-files-found: error", source)
        self.assertNotIn("--save-private", source)
        self.assertIn("if ('${{ matrix.layout }}' -eq 'fixture') { $options += '--bind-fixtures' }", source)
        self.assertNotRegex(source, r"(?i)wix(native)?\.exe|\.nupkg|msiexec|acceptEula|dotnet (restore|push)")
        self.assertEqual(re.findall(r"https://\S+", source), [
            "https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7'"])
        digest = "9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30"
        build = source.index("python -IB tools/rust-qa/prototype/msi/wix_sdk_comments.py ", source.index("jobs:"))
        self.assertLess(source.index(digest), build)
        self.assertLess(build, source.index("actions/upload-artifact"))
        self.assertEqual(source.count("actions/upload-artifact"), 1)

    def test_rust_feasibility_is_branch_bound_and_cannot_publish(self):
        self.check_rust_workflow("rust-feasibility.yaml",
                                 {"actions/checkout", "actions/setup-dotnet", "actions/upload-artifact"})

    def test_linux_writer_checks_run_offline_after_the_locked_fetch(self):
        source = (WORKFLOWS / "rust-feasibility.yaml").read_text()
        self.assertIn("      - 'tools/rust-msi/**'", source.split("  workflow_dispatch:")[0])
        step = source.split("      - name: Check the locked Linux MSI writer", 1)[1].split("      - ", 1)[0]
        self.assertIn("if: matrix.target == 'x86_64-unknown-linux-gnu'", step)
        order = ["manifest=tools/rust-msi/Cargo.toml", 'cargo fetch --locked --manifest-path "$manifest"',
                 'export CARGO_NET_OFFLINE=true', 'cargo fmt --all --manifest-path "$manifest" --check',
                 'cargo check --frozen --all-targets --manifest-path "$manifest"',
                 'cargo clippy --frozen --all-targets --manifest-path "$manifest" -- -D warnings',
                 'cargo test --frozen --manifest-path "$manifest"', "test_linux.py", "test_rust_readback.py",
                 'test -s tools/rust-qa/prototype/msi/linux/test_rebuild.py',
                 '"$python" -IB -m unittest discover -s tools/rust-qa/prototype/msi/linux -p test_rebuild.py',
                 "test_candidate_rust_msi.py", "test_candidate_packs.py", "test_candidate_windows_kit.py",
                 'test -s "tools/rust-qa/prototype/offline/$suite"',
                 '"$python" -IB -m unittest discover -s tools/rust-qa/prototype/offline -p "$suite"',
                 'export IFW_TEST_RUSTC="$PWD/artifacts/rust/toolchain/bin/rustc"', 'test -x "$IFW_TEST_RUSTC"',
                 'observers=tools/rust-qa/windows-local', 'test -s "$observers/test_llvm_inputs.py"',
                 '"$python" -IB -m unittest discover -s "$observers" -p test_llvm_inputs.py',
                 'test_candidate_msi_pair.py', 'test_rust_msi.py', 'test_system_ucrt.py',
                 'test_prototype_msi_worker.py', 'test_prototype_msi_event_update.py',
                 'test_cutover_rust.py', 'test_cutover_rust_guest.py', 'test_upgrade_reboot.py',
                 'test_prototype_msi_reboot.py', 'test_msi_resume_host.py', 'test_prototype_msi_clean.py',
                 'test_device_recovery.py', 'test_product_observers.py',
                 'test -s "$observers/desktop-connection/$suite"',
                 '"$python" -IB -m unittest discover -s "$observers/desktop-connection" -p "$suite"']
        self.assertEqual(sorted(order, key=step.index), order)
        self.assertNotRegex(step, r"(?i)upload-artifact|msiexec|\.exe\b|artifacts/rust/feasibility/")

    def test_rust_desktop_assessment_is_branch_bound_and_cannot_publish(self):
        self.check_rust_workflow("rust-desktop-assessment.yaml",
                                 {"actions/checkout", "actions/setup-dotnet", "actions/upload-artifact"})

    def test_linux_desktop_queue_uses_the_inventory_manifest(self):
        source = (WORKFLOWS / "rust-desktop-assessment.yaml").read_text()
        inventory, assessment = source.split("\n  assess:\n", 1)
        self.assertIn("needs: inventory", assessment)
        self.assertIn("digest: ${{ steps.manifest.outputs.digest }}", inventory)
        self.assertIn("contains(matrix.target, 'linux') && needs.inventory.outputs.digest || ''", assessment)
        self.assertIn("queue: max", assessment)
        self.assertNotIn("cancel-in-progress: true", assessment)
        manifest = "tools/rust-qa/performance/worker-inputs.json"
        self.assertIn("sparse-checkout: " + manifest, inventory)
        self.assertIn("digest=$(sha256sum " + manifest + ")", inventory)
        self.assertIn('echo "digest=${digest%% *}" >> "$GITHUB_OUTPUT"', inventory)

    def test_combined_editor_is_exercised_by_both_native_linux_runners(self):
        filename = "rust-linux-ordinary-combined.yaml"
        self.check_rust_workflow(filename, {"actions/checkout", "actions/upload-artifact"})
        source = (WORKFLOWS / filename).read_text()
        self.assertEqual(set(re.findall(r"- runner: (\S+)\s+target: (\S+)", source)), {
            ("ubuntu-24.04", "x86_64-unknown-linux-gnu"), ("ubuntu-24.04-arm", "aarch64-unknown-linux-gnu")})
        for backend in ("x11", "wayland"):
            self.assertIn(f'--backend {backend} --input --binary "$AREA/native/bin/native-gui-assessment"', source)

    def test_combined_windows_gui_and_storage_are_exercised_only_on_native_arm64(self):
        filename = "rust-windows-arm64-ordinary-combined.yaml"
        self.check_rust_workflow(filename, {"actions/checkout", "actions/upload-artifact"})
        source = (WORKFLOWS / filename).read_text()
        self.assertEqual(re.findall(r"^    runs-on: (\S+)$", source, re.M), ["windows-11-arm"])
        self.assertIn("NATIVE_TARGET: aarch64-pc-windows-msvc", source)
        self.assertIn("native_arm64.py --baseline artifacts/rust/combined-profile/runs/aarch64-pc-windows-msvc", source)
        self.assertIn("--observations artifacts/rust/combined-profile/runs/ordinary-arm64-observed", source)

    def test_ordinary_native_jobs_follow_their_own_inputs(self):
        linux = {"linux-ordinary-combined"}
        desktop = {"desktop-assessment"}
        jobs = {}
        for job in linux | desktop:
            workflow = WORKFLOWS / ("rust-" + job + ".yaml")
            push, dispatch, _ = workflow.read_text().partition("  workflow_dispatch:")
            self.assertTrue(dispatch, workflow.name)
            jobs[job] = re.findall(r"^      - '([^']+)'$", push, re.M)

        def selected(path, filters):
            # These filters use literal path components, * and **. The last match wins.
            for rule in reversed(filters):
                pattern = re.escape(rule.removeprefix("!")).replace(r"\*\*/", "(?:.*/)?")
                pattern = pattern.replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
                if re.fullmatch(pattern, path):
                    return not rule.startswith("!")
            return False

        ordinary = "tools/rust-qa/combined-profile/ordinary/"
        cases = {
            "run.py": linux, "profile.json": linux,
            "native_linux.py": linux,
            "desktop_readback.py": linux, "elf_fonts.py": linux,
            "windows/compile_x64.py": set(), "windows/source-index.json": set(),
            "windows/windows_compiler.py": set(), "windows/cargo_witness.py": set(),
            "windows/source_index.py": set(),
            "windows/native_arm64.py": set(), "windows/arm64_editor.py": set(), "windows/arm64-source-index.json": set(),
            "sbom_inputs.py": set(), "sbom_ordinary.py": set(), "windows/pe_fonts.py": set(),
            "windows/test_pe_fonts.py": set(), "windows/sbom_inputs_windows.py": set(),
            "windows/sbom_sources.py": set(), "windows/sbom_windows.py": set(),
        }
        expected = {ordinary + name: selection for name, selection in cases.items()}
        expected["tools/rust-qa/combined-profile/src/main.rs"] = linux | desktop
        for name in ("kit_sources.py", "kit-sources.json", "kit_samples.py", "kit-keysym.rs", "prototype/offline/libc_ioctl_trial.rs"):
            expected["tools/rust-qa/" + name] = linux | desktop
        expected["tools/rust-qa/windows-local/ordinary_combined_guest.py"] = set()
        expected["tools/rust-qa/windows-local/test_ordinary_combined_guest.py"] = set()
        for path, wanted in expected.items():
            with self.subTest(path=path):
                self.assertEqual({job for job, filters in jobs.items() if selected(path, filters)}, wanted)

    def test_plasma_menu_and_watcher_have_both_native_linux_runners(self):
        filename = "rust-linux-plasma.yaml"
        self.check_rust_workflow(filename, {"actions/checkout", "actions/upload-artifact"})
        source = (WORKFLOWS / filename).read_text()
        self.assertEqual(set(re.findall(r"- runner: (\S+)\s+target: (\S+)", source)), {
            ("ubuntu-24.04", "x86_64-unknown-linux-gnu"),
            ("ubuntu-24.04-arm", "aarch64-unknown-linux-gnu"),
        })
        desktop = (WORKFLOWS / "rust-desktop-assessment.yaml").read_text()
        for observer in ("tools/rust-qa/linux-services/gui_watcher.py", "--restart-watcher",
                         'flatpak/run.py plasma-native --hosted-runtime "$PLATFORM_DEPLOYMENT" --tray-menu'):
            self.assertIn(observer, source)
            self.assertNotIn(observer, desktop)
        self.assertIn('tools/RustCompatibilityOracle/installed/launch/graphics.py "$PLATFORM_DEPLOYMENT"', source)
        self.assertIn("artifacts/rust/flatpak-gui-launch-assessment/", source)

    def test_native_linux_worker_budget_reuses_the_two_desktop_measurements(self):
        name = "rust-linux-worker-budget.yaml"
        self.check_rust_workflow(name, {"actions/checkout", "actions/setup-dotnet", "actions/upload-artifact"})
        source = (WORKFLOWS / name).read_text()
        self.assertEqual(re.findall(r"^      - '(.*)'$", source.split("permissions:", 1)[0], re.M), [".github/workflows/" + name])
        self.assertIn("  workflow_dispatch:", source)
        self.assertNotIn("pull_request", source)
        self.assertEqual(set(re.findall(r"- runner: (\S+)\s+target: (\S+)", source)), {
            ("ubuntu-24.04", "x86_64-unknown-linux-gnu"), ("ubuntu-24.04-arm", "aarch64-unknown-linux-gnu")})
        self.assertIn("  actions: read", source)
        broad = (WORKFLOWS / "rust-desktop-assessment.yaml").read_text()
        for phase in ("reference", "candidate"):
            command = "bash tools/rust-qa/performance/hosted_budget.sh " + phase
            self.assertIn(command, source)
            self.assertIn(command, broad)

    def test_focused_windows_workflows_are_branch_bound_and_cannot_publish(self):
        for name in ("rust-windows-msi-interop.yaml", "rust-windows-installed-upload.yaml", "rust-windows-arm64-display.yaml"):
            with self.subTest(workflow=name):
                self.check_rust_workflow(name, {"actions/checkout", "actions/setup-dotnet", "actions/upload-artifact"})
        for name in ("rust-windows-x64-build.yaml", "rust-windows-x64-gui-build.yaml",
                     "rust-windows-x64-combined-build.yaml", "rust-windows-x64-tray-build.yaml",
                     "rust-windows-arm64-notification.yaml"):
            self.check_rust_workflow(name, {"actions/checkout", "actions/upload-artifact"})

    def test_arm64_display_keeps_both_attempts_and_the_native_builds(self):
        source = (WORKFLOWS / "rust-windows-arm64-display.yaml").read_text()
        self.assertEqual(re.findall(r"runs-on: (\S+)", source), ["windows-11-arm"])
        self.assertIn("NATIVE_TARGET: aarch64-pc-windows-msvc", source)
        default, job = source.split("\njobs:\n", 1)
        self.assertNotIn("actions: read", default)
        self.assertIn("    permissions:\n      contents: read\n      actions: read\n", job)
        steps = dict(step.split("\n", 1) for step in job.split("      - name: ")[1:])
        canonical = steps["Observe the canonical source-monitor edit"]
        retained = steps["Observe the retained source-monitor edit"]
        private = steps["Measure the canonical source frame on a private input desktop"]
        private_retained = steps["Measure the retained source frame on a private input desktop"]
        selection = steps["Select the current or requested original ARM64 selection subject"]
        sdk = steps["Select the native SDK for the WPF reference"]
        resources = steps["Compare the ordinary ARM64 GUI with the same desktop's WPF budget"]
        setup_pin = re.search(r"uses: (actions/setup-dotnet@[a-f0-9]{40})",
                              (WORKFLOWS / "rust-desktop-assessment.yaml").read_text())[1]
        self.assertIn(f"uses: {setup_pin}", sdk)
        self.assertIn("steps.selection.outputs.resources == 'true'", sdk)
        self.assertIn("architecture: arm64", sdk)
        self.assertIn("dotnet-version: " + json.loads((WORKFLOWS.parents[1] / "global.json").read_bytes())["sdk"]["version"], sdk)
        self.assertIn("steps.wpf_sdk.outcome == 'success'", resources)
        self.assertIn("tools/rust-qa/windows-performance/run.py $env:NATIVE_TARGET", resources)
        reopened = steps["Reopen the selected filename in the original ARM64 primary"]
        archive = steps["Retain both measurements and the original compiler outputs"]
        self.assertIn("windows-display/run.py $env:NATIVE_TARGET --require source-frame", canonical)
        self.assertIn("windows-display/run.py $env:NATIVE_TARGET --retained --require source-frame", retained)
        self.assertIn("windows-display/private_source.py\n", private)
        self.assertIn("windows-display/private_source.py --retained", private_retained)
        for step in (canonical, retained, private, private_retained, selection, archive):
            self.assertIn("!cancelled() && steps.inputs.outcome == 'success'", step)
        self.assertIn("windows-display/selection_archive.py $id", selection)
        self.assertIn("GH_TOKEN: ${{ github.token }}", selection)
        self.assertEqual(job.count("GH_TOKEN:"), 1)
        self.assertIn("!cancelled() && steps.selection.outcome == 'success'", reopened)
        self.assertIn("windows-display/private_selection.py --archive", reopened)
        self.assertIn("windows-display/private_selection.py\n", reopened)
        self.assertIn("windows-display/archive_pair.py", steps["Compile both native GUI subjects and archive the corresponding worker"])
        self.assertIn("windows-display/venue.py", steps["Read the existing Remote Desktop settings and aggregate WTS session states"])
        for path in ("windows-display-inputs/", "windows-display-runs/", "windows-display-retained-runs/",
                     "windows-display-private/", "windows-display-retained-private/", "windows-display-venue/",
                     "windows-selection-private/"):
            self.assertIn(path, archive)

    def test_rewrite_windows_x64_has_only_compiler_inputs_on_actions(self):
        compiler = "rust-windows-x64-build.yaml"
        gui_compiler = "rust-windows-x64-gui-build.yaml"
        recovery_compiler = "rust-windows-device-recovery.yaml"
        combined_compiler = "rust-windows-x64-combined-build.yaml"
        tray_compiler = "rust-windows-x64-tray-build.yaml"
        storage_compiler = "rust-windows-x64-storage-build.yaml"
        yaml_compiler = "rust-windows-x64-yaml-build.yaml"
        x64_workflows = (compiler, gui_compiler, combined_compiler, tray_compiler, storage_compiler,
                         yaml_compiler, recovery_compiler, WINDOWS_REFERENCE_LINK,
                         "rust-wix-native-source.yaml", "rust-wix-sdk-source.yaml")
        for path in WORKFLOWS.glob("rust-*.yaml"):
            source = path.read_text()
            # Look at runner selections, including inline matrix rows.
            windows = re.findall(r"(?:runs-on|runner|os):\s*['\"]?(windows-[\w.-]+)", source)
            allowed = {"windows-2025"} if path.name in x64_workflows else {"windows-11-arm"}
            self.assertLessEqual(set(windows), allowed, path.name)
        source = (WORKFLOWS / compiler).read_text()
        commands = re.findall(r"^          python -B (.+)$", source, re.M)
        self.assertEqual(commands, [
            "tools/rust-qa/workspace_sources.py $env:NATIVE_TARGET --fetch --output (Join-Path $out.FullName 'sources.json') | Out-Null",
            "tools/rust-qa/prototype/build_windows_launcher.py $out.FullName",
            "../tools/rust-qa/prototype/portable_units.py --windows-worker $out.FullName --revision $env:GITHUB_SHA",
            "tools/rust-qa/platform-logs/build_message_dll.py --revision $env:GITHUB_SHA --output artifacts/rust/local-vm-inputs/message-resource",
            "tools/rust-qa/instance/cross-session/build_msi_endpoint.py $env:NATIVE_TARGET",
            "tools/rust-qa/windows-local/workspace.py build artifacts/rust/local-vm-inputs/workspace",
            "tools/rust-qa/realtime/run.py $env:NATIVE_TARGET --build-only --output artifacts/rust/local-vm-inputs/realtime",
        ])
        gui = (WORKFLOWS / gui_compiler).read_text()
        self.assertEqual(re.findall(r"^          python -B (.+)$", gui, re.M), [
            "tools/rust-qa/gui/prototype_build.py",
            "tools/rust-qa/build-gui-probe.py $env:NATIVE_TARGET --local-x64-inputs artifacts/rust/local-vm-inputs/gui",
        ])
        # The separate GUI job has no early candidate artifact ID. Each upload
        # must include its own matched project and notices.
        inputs = "artifacts/rust/local-vm-inputs/"
        for name, script, raw_dir, output in (
            ("rust-prototype-desktop", "desktop_gui.py", "prototype-desktop", "desktop-download"),
            ("desktop-consumer", "notebook_sources.py windows --include-project", "desktop-consumer", "notebook"),
        ):
            with self.subTest(upload=name):
                upload = "name: " + name + "-windows-x64-${{ github.sha }}"
                self.assertEqual(gui.count(upload), 1)
                staging, artifact = gui.split(upload)
                self.assertIn("fetch-depth: 0", staging)
                step = staging.rsplit("      - name: ", 1)[-1]
                self.assertIn("python -IB tools/rust-qa/prototype/offline/" + script, step)
                self.assertIn(inputs + raw_dir + " " + inputs + output, step)
                self.assertIn("--windows-cache artifacts/rust/assessment-cache/registry/cache", step)
                self.assertTrue(artifact.startswith("\n          path: " + inputs + output + "/\n"))
                self.assertNotIn("path: " + inputs + raw_dir + "/", gui)
        self.check_rust_workflow(recovery_compiler, {"actions/checkout", "actions/upload-artifact"})
        recovery = (WORKFLOWS / recovery_compiler).read_text()
        self.assertEqual(re.findall(r"^    runs-on: (.+)$", recovery, re.M), ["windows-2025"])
        self.assertIn(HISTORICAL_GUARD, recovery)
        # The diagnostic image is only compiled and archived. All five runs belong to the local VM.
        self.assertEqual(re.findall(r"^ +run: (.+(?:\n          .+)*)$", recovery, re.M), [
            'bash tools/rust-qa/install-toolchain.sh "$NATIVE_TARGET"',
            "|\n          . ./tools/rust-qa/enter-windows-build.ps1 -Architecture x64\n"
            "          python -B tools/rust-qa/windows-device-recovery/build.py --acquire\n"
            "          exit $LASTEXITCODE",
        ])
        self.assertEqual(re.findall(r"^          path: (.+)$", recovery, re.M),
                         ["artifacts/rust/local-vm-inputs/windows-device-recovery/"])
        combined = (WORKFLOWS / combined_compiler).read_text()
        self.assertEqual(re.findall(r"^          python -B (.+)$", combined, re.M), [
            "tools/rust-qa/combined-profile/run.py --x64-vm-inputs --fetch "
            "--output artifacts/rust/combined-profile/runs/local-x64-inputs",
            "tools/rust-qa/combined-profile/ordinary/windows/compile_x64.py "
            "--baseline artifacts/rust/combined-profile/runs/local-x64-inputs --fetch "
            "--output artifacts/rust/combined-profile/runs/ordinary-x64-inputs",
        ])
        tray = (WORKFLOWS / tray_compiler).read_text()
        for workflow in ("rust-realtime.yaml", "rust-linux-plasma.yaml"):
            rules = (WORKFLOWS / workflow).read_text().split("  workflow_dispatch:", 1)[0].splitlines()
            for item in ("kit_sources.py", "kit-sources.json", "kit_samples.py", "kit-keysym.rs", "prototype/offline/libc_ioctl_trial.rs"):
                self.assertIn(f"      - 'tools/rust-qa/{item}'", rules, workflow)
        plasma = (WORKFLOWS / "rust-linux-plasma.yaml").read_text().split("  workflow_dispatch:", 1)[0].splitlines()
        for item in ("gui/**", "build-gui-probe.py", "combined-profile/sources.py"):
            self.assertIn(f"      - 'tools/rust-qa/{item}'", plasma)
        self.assertEqual(re.findall(r"^          python -B (.+)$", tray, re.M), [
            "tools/rust-qa/windows-launcher/local_build.py $env:NATIVE_TARGET",
        ])
        storage = (WORKFLOWS / storage_compiler).read_text()
        self.assertEqual(re.findall(r"^          python -B (.+)$", storage, re.M), [
            "tools/rust-qa/storage/run.py x86_64-pc-windows-msvc --compile-for-local-vm "
            "--output artifacts/rust/local-vm-inputs/storage",
        ])
        self.check_rust_workflow(storage_compiler, {"actions/checkout", "actions/setup-dotnet", "actions/upload-artifact"})
        yaml_build = (WORKFLOWS / yaml_compiler).read_text()
        self.assertEqual(re.findall(r"^          python -B (.+)$", yaml_build, re.M), [
            "tools/rust-qa/yaml/run.py x86_64-pc-windows-msvc --compile-for-local-vm "
            "--output artifacts/rust/yaml-assessment/runs/local-x64-inputs",
        ])
        self.check_rust_workflow(yaml_compiler, {"actions/checkout", "actions/setup-dotnet", "actions/upload-artifact"})
        ci = (WORKFLOWS / "ci.yaml").read_text().split("  build-windows:\n", 1)[1].split("    steps:", 1)[0]
        self.assertIn("github.ref != 'refs/heads/rewrite/rust'", ci)
        self.assertIn("github.head_ref == 'rewrite/rust'", ci)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", ci)
        for name in ("rust-compatibility", "rust-legacy-install"):
            with self.subTest(workflow=name):
                runners = re.findall(r"runner: ([\w.-]+)", (WORKFLOWS / (name + ".yaml")).read_text())
                self.assertCountEqual(runners, ["ubuntu-24.04", "ubuntu-24.04-arm", "windows-11-arm"])
        activation = (WORKFLOWS / "rust-windows-msi-interop.yaml").read_text()
        self.assertIn("        arch: [arm64]\n        primary: [Rust, WPF]", activation)
        self.assertIn("arch: arm64-private-input, sdkArch: arm64, primary: WPF", activation)

    def transfer_workflows(self):
        transfers = {WINDOWS_CANDIDATE, "rust-candidate-linux.yaml", "rust-linux-candidate-replay.yaml",
                     "rust-windows-device-recovery.yaml", "rust-windows-x64-build.yaml"}
        transfers.update(path.name for path in WORKFLOWS.glob("rust-windows-x64-*-build.yaml"))
        return transfers

    def test_candidate_and_vm_transfers_require_private_visibility_in_every_job(self):
        for name in sorted(self.transfer_workflows()):
            jobs = (WORKFLOWS / name).read_text().split("\njobs:\n", 1)[1]
            blocks = re.findall(r"^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)", jobs, re.M | re.S)
            self.assertTrue(blocks)
            for job, body in blocks:
                with self.subTest(workflow=name, job=job):
                    conditions = re.findall(r"^    if: (.+)$", body, re.M)
                    guard = "github.ref == 'refs/heads/rewrite/rust' && github.event.repository.visibility == 'private'"
                    if name.startswith(HISTORICAL_PREFIXES):
                        self.assertEqual(conditions, [HISTORICAL_GUARD])
                    else:
                        self.assertIn(conditions, ([guard], [guard + " && !cancelled()"]))

    def test_routine_rust_assessments_run_without_public_artifact_uploads(self):
        # Only the existing report paths may be uploaded without the private guard.
        reports = {
            "rust-codeql.yaml": ["${{ runner.temp }}/ifw-codeql/results/"],
            "rust-wix-sdk-source.yaml": ["sdk.json", "host.json"],
            "rust-wix-native-source.yaml": ["native.json"],
            "rust-linux-import-replay.yaml": ["receipt.json", "updated.json"],
            "rust-linux-link-replay.yaml": ["artifacts/rust/candidate/" + name for name in (
                "SHA256SUMS", "link/SHA256SUMS", "link/result.json", "link/object-index.json", "link/linked-objects.json")],
            WINDOWS_REFERENCE_LINK: ["artifacts/rust/reference-link/${{ matrix.role }}/" + name
                                     for name in ("comparison.json", "index.json")],
        }
        for path in sorted(WORKFLOWS.glob("rust-*.y*ml")):
            name = path.name
            source = path.read_text()
            if "uses: actions/upload-artifact@" not in source or name in self.transfer_workflows():
                continue
            if name in reports:
                with self.subTest(workflow=name):
                    self.assertEqual(source.count("uses: actions/upload-artifact@"), 1)
                    upload = source.split("uses: actions/upload-artifact@", 1)[1].split("\n      - ", 1)[0]
                    paths, = re.findall(r"^          path: (.*(?:\n            .*)*)$", upload, re.M)
                    self.assertEqual([p.strip() for p in paths.splitlines() if p != "|"], reports[name])
                continue
            steps = source.split("\n      - ")
            guarded = 0
            for step in steps:
                if "uses: actions/upload-artifact@" not in step:
                    continue
                with self.subTest(workflow=name, step=step.splitlines()[0]):
                    condition, = re.findall(r"^        if: (.+)$", step, re.M)
                    prefix = "${{ github.event.repository.visibility == 'private' && "
                    self.assertTrue(condition.startswith(prefix) and condition.endswith(" }}"))
                    # No top-level alternative may bypass the visibility check.
                    tail = condition[len(prefix):-3]
                    self.assertNotIn("||", re.sub(r"\([^()]*\)", "", tail))
                    guarded += 1
            self.assertEqual(guarded, source.count("uses: actions/upload-artifact@"))
            self.assertGreater(guarded, 0)

    @unittest.skipUnless(all(map(shutil.which, ("bash", "git", "sha256sum"))), "requires Bash, Git and sha256sum")
    def test_private_assessment_requires_original_project_license(self):
        source = (WORKFLOWS / "rust-desktop-assessment.yaml").read_text()
        step, upload = source.split("        id: project_notice\n", 1)[1].split(
            "      - name: Retain native assessment evidence\n", 1)
        self.assertIn("if: ${{ github.event.repository.visibility == 'private' && always() }}", step)
        self.assertIn("if: ${{ github.event.repository.visibility == 'private' && always()"
                      " && steps.project_notice.outcome == 'success' }}", upload)
        self.assertIn("          path: |\n            artifacts/rust/LICENSE\n", upload)
        script = step.split("        run: |\n", 1)[1]
        original = (ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n")
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            target = root / "artifacts/rust/LICENSE"
            target.parent.mkdir(parents=True)
            env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, env=env, text=True).strip()

            git("init", "--quiet", "--template=", "-b", "rewrite/rust")
            missing = git("write-tree")
            (root / "LICENSE").write_bytes(original)
            git("add", "LICENSE")
            tree = git("write-tree")
            (root / "LICENSE").write_bytes(b"changed")
            git("add", "LICENSE")
            changed = git("write-tree")
            for revision, success in ((missing, False), (changed, False), (tree, True), (tree, False)):
                env["GITHUB_SHA"] = revision
                result = subprocess.run(["bash", "-c", script], cwd=root, env=env, capture_output=True)
                self.assertEqual(result.returncode == 0, success, result.stderr)
                if revision == tree:
                    self.assertEqual(target.read_bytes(), original)
                else:
                    target.unlink(missing_ok=True)

    @unittest.skipUnless(shutil.which("bash") and shutil.which("sha256sum"), "requires Bash and sha256sum")
    def test_notice_receipt_digest_for_both_upload_modes(self):
        source = (WORKFLOWS / "rust-desktop-assessment.yaml").read_text()
        assembly = source.split("        id: notices\n", 1)[1].split("      - name:", 1)[0]
        self.assertIn("github.event.repository.visibility != 'private' || steps.receipt_zip.outcome == 'success'", assembly)
        arm = (WORKFLOWS / "rust-linux-arm64-combined.yaml").read_text()
        self.assertIn("RECEIPT_DIGEST: ${{ steps.receipt.outputs.artifact-digest }}", arm)
        with tempfile.TemporaryDirectory() as work:
            receipt = Path(work) / "native input.zip"
            receipt.write_bytes(b"synthetic compiler receipt")
            local = hashlib.sha256(receipt.read_bytes()).hexdigest()
            uploaded = "a" * 64
            for source, variable in ((assembly, "UPLOADED_SHA256"), (arm, "RECEIPT_DIGEST")):
                self.assertIn("PRIVATE_UPLOAD: ${{ github.event.repository.visibility == 'private' }}", source)
                start = source.index('          if [[ "$PRIVATE_UPLOAD"')
                script = source[start:source.index('          fi\n', start) + len('          fi\n')]
                for private, supplied, expected in (("false", "", local), ("false", uploaded, local),
                                                    ("true", "sha256:" + uploaded, uploaded),
                                                    ("true", uploaded, uploaded), ("true", "", None),
                                                    ("true", "short", None)):
                    with self.subTest(variable=variable, private=private, supplied=supplied):
                        result = subprocess.run(
                            ["bash", "-euc", 'input=$1\n' + script + 'printf %s "$digest"', "bash", str(receipt)],
                            env={**os.environ, "PRIVATE_UPLOAD": private, variable: supplied},
                            capture_output=True, text=True,
                        )
                        self.assertEqual(result.returncode == 0, expected is not None)
                        self.assertEqual(result.stdout, expected or "")

    def test_private_candidates_are_isolated_and_keep_windows_execution_local(self):
        for name in (WINDOWS_CANDIDATE, "rust-candidate-linux.yaml"):
            actions = {"actions/checkout", "actions/upload-artifact", "actions/download-artifact"}
            self.check_rust_workflow(name, actions)
            source = (WORKFLOWS / name).read_text()
            trigger, jobs = source.split("\njobs:\n", 1)
            self.assertEqual(re.findall(r"^  ([a-z_]+):$", trigger, re.M), ["push", "workflow_dispatch"])
            self.assertEqual(re.findall(r"^      - '([^']+)'$", trigger, re.M), [".github/workflows/" + name])
            self.assertIn("experimental", jobs)
            self.assertNotRegex(jobs, r"(?m)^[ ]*(github-token|run-id|repository):")
            self.assertEqual(jobs.count("uses: actions/checkout@"), jobs.count("persist-credentials: false"))
        windows = (WORKFLOWS / WINDOWS_CANDIDATE).read_text().split("\njobs:\n", 1)[1]
        jobs = dict(re.findall(r"^  ([a-z]+):\n(.*?)(?=^  [a-z]+:\n|\Z)", windows, re.M | re.S))
        self.assertEqual(set(jobs), {"window", "compile", "payload", "link", "inventory"})
        self.assertIn('started: ${{ steps.clock.outputs.started }}', jobs["window"])
        self.assertIn('echo "started=$(date -u +%s)" >> "$GITHUB_OUTPUT"', jobs["window"])
        early = jobs["window"]
        self.check_candidate_window(early, "windows")
        self.assertIn("WINDOW_START: ${{ steps.clock.outputs.started }}", early)
        self.assertNotIn("continue-on-error", windows)
        self.assertNotIn("always()", windows)
        self.assertEqual(early.count("uses: actions/upload-artifact@"), 1)
        self.assertIn("if-no-files-found: error", early)
        self.assertIn("name: windows-project-sources-${{ github.sha }}", early)
        expected = ["LICENSE", "README.md", "REVISION.txt", "inputs.json", "project.pack", "SHA256SUMS"]
        self.assertEqual(early.split("          path: |\n")[1].split("          if-no-files-found:")[0].splitlines(),
                         ["            ${{ runner.temp }}/project/" + name for name in expected])
        checks = ["candidate_window.py windows", 'prepare "$GITHUB_SHA"', '"$reader" fetch',
                  '"$reader" verify', "uses: actions/upload-artifact@"]
        self.assertEqual(sorted(checks, key=early.index), checks)
        for job, needs in (("compile", "window"), ("payload", "[window, compile]"),
                           ("link", "[window, payload]"), ("inventory", "[window, link]")):
            self.assertIn(f"    needs: {needs}\n", jobs[job])
            self.assertNotIn("!cancelled()", jobs[job])
            self.assertIn("WINDOW_START: ${{ needs.window.outputs.started }}", jobs[job])
            self.check_candidate_window(jobs[job], "windows")
        linux = (WORKFLOWS / "rust-candidate-linux.yaml").read_text()
        build, gnome = linux.split("\n  gnome:\n")
        self.check_candidate_window(build, "linux")
        self.check_candidate_window(gnome, "linux")
        self.assertNotIn("!cancelled()", gnome)
        self.assertLess(gnome.index("candidate_window.py linux"), gnome.index("uses: actions/download-artifact@"))
        compile_job, link = jobs["compile"], jobs["link"]
        for job in jobs.values():
            self.assertEqual(re.findall(r"^    runs-on: (.+)$", job, re.M), ["ubuntu-24.04"])
        self.assertNotRegex(windows, r"(?i)msiexec|start-process|vswhere|wixtoolset|wix_sdk_build|\.nupkg|dotnet|enter-windows-build")
        for job in (compile_job, jobs["payload"], link):
            self.assertIn("bash tools/rust-qa/install-toolchain.sh x86_64-unknown-linux-gnu", job)
            self.assertIn("arch: [x64, arm64]", job)
            self.assertNotRegex(job, r"(?i)\.exe\b|cargo test|accepteula|https://")
        self.assertIn('linux_support.py "$ARCH" "$GITHUB_SHA" artifacts/rust/local-vm-inputs --fetch', compile_job)
        self.assertIn("gnullvm.py fetch", jobs["payload"])
        self.assertIn('gnullvm.py build "$ARCH" "$GITHUB_SHA"', jobs["payload"])
        self.assertIn('--cross-inputs "$RUNNER_TEMP/llvm-inputs"', jobs["payload"])
        self.assertIn('gnullvm_build.sh "$RUNNER_TEMP/llvm-inputs" "$work" x64 "$PWD" workspace', jobs["payload"])
        self.assertIn("(.binaries | length) > 0", jobs["payload"])
        self.assertNotIn("rust-workspace-windows-x64-", jobs["payload"])
        writer = ['export CARGO_TARGET_DIR="$RUNNER_TEMP/msi-writer"', 'manifest=tools/rust-msi/Cargo.toml',
                  'cargo fetch --locked --manifest-path "$manifest"',
                  'cargo build --release --frozen --manifest-path "$manifest"',
                  '"$RUNNER_TEMP/msi-writer/release/ifw-msi" artifacts/linked --actions --fetch',
                  'sha256sum "$RUNNER_TEMP/msi-writer/release/ifw-msi"', '.writerSha256 == $digest',
                  "uses: actions/upload-artifact@"]
        self.assertEqual(sorted(writer, key=link.index), writer)
        self.assertEqual(re.findall(r"^ +path: (.+)$", link, re.M), ["artifacts/payload", "artifacts/linked/"])
        inventory = jobs["inventory"]
        for check in (".linuxSupport.nativeBuilt == false", ".linuxSupport.reconstructedNativeReceipts == true",
                      ".linuxSupport.linuxGuardLinks == 2", ".linuxSupport.linuxStarterLinks == 2",
                      ".linuxSupport.linuxMessageLinks == 2", ".processGuard.sha256 == .processGuard.repeatedSha256",
                      ".sha256 == $digest and .repeatedSha256 == $digest and .archiveSha256 == $payload",
                      '.processGuard.export == "IfwObserveProcesses"', "aarch64-pc-windows-gnullvm",
                      "x86_64-pc-windows-gnullvm", "cmp <(jq -S .processGuard artifacts/linked/build.json)",
                      "unzip -p companion.zip inventory.json", "unzip -p companion.zip installer.spdx.json",
                      ".linuxSupport == $product[0].linuxSupport", ".installerAction.sha256 == $product[0].processGuard.sha256",
                      '$proof.license == "AGPL-3.0-only"', '.packages[0].licenseConcluded == "NOASSERTION"'):
            self.assertLess(inventory.index(check), inventory.index("uses: actions/upload-artifact@"))

    def check_candidate_window(self, body, platform):
        timeout = int(re.search(r"^    timeout-minutes: (\d+)$", body, re.M).group(1))
        self.assertLessEqual(timeout, 90)
        check = body.index(" -IB tools/rust-qa/candidate_window.py " + platform)
        self.assertLess(check, body.index("uses: actions/upload-artifact@"))

    def test_notebooks_include_or_reference_the_matching_project(self):
        for platform, source, output in (
            ("windows", "windows-project-sources", "artifacts/notebook/"),
            ("linux", "rust-linux-inputs", "artifacts/rust/candidate/notebook/"),
        ):
            with self.subTest(platform=platform):
                workflow = (WORKFLOWS / f"rust-candidate-{platform}.yaml").read_text()
                self.assertEqual(workflow.count("        id: sources\n"), 1)
                self.assertIn("        id: sources\n        with:\n          name: " + source + "-", workflow)
                if platform == "windows":
                    step = 'tools/rust-qa/prototype/offline/windows/notebook_build.py "$GITHUB_SHA"'
                    self.assertLess(workflow.index("cmp artifacts/payload/"), workflow.index(step))
                    prepare = workflow.split(step)[0].rsplit("      - name:", 1)[1]
                    self.assertIn("if: matrix.arch == 'x64'", prepare)
                    self.assertIn('"$CROSS_PYTHON" -IB', prepare)
                    self.assertIn('mktemp -d "$RUNNER_TEMP/notebook-build.XXXXXXXX"', prepare)
                    self.assertIn('"$RUNNER_TEMP/llvm-inputs" "$work" '
                                  "artifacts/payload/immich-folder-watch-windows-x64.zip artifacts/notebook",
                                  workflow.split(step)[1].split("      - uses:")[0])
                else:
                    step = "tools/rust-qa/prototype/offline/notebook_sources.py linux"
                    for key in ("id", "digest"):
                        reference = "steps.sources.outputs.artifact-" + key
                        self.assertIn("SOURCE_" + key.upper() + ": ${{ " + reference + " }}", workflow.split(step)[0])
                upload = "name: desktop-consumer-" + platform + "-x64-"
                self.assertLess(workflow.index("id: sources"), workflow.index(step))
                self.assertLess(workflow.index(step), workflow.index(upload))
                self.assertIn("path: " + output, workflow.split(upload)[1].split("if-no-files")[0])

    def test_linux_package_directions_follow_the_matching_source_upload(self):
        workflow = (WORKFLOWS / "rust-candidate-linux.yaml").read_text()
        source, stage = workflow.split("name: rust-linux-inputs-", 1)[1].split("candidate_linux_source.py stage")
        for key in ("id", "digest"):
            self.assertIn("SOURCE_" + key.upper() + ": ${{ steps.sources.outputs.artifact-" + key + " }}", source)
        self.assertIn("LABEL: ${{ matrix.label }}", source)
        self.assertTrue(stage.startswith(' "$LABEL" "$OUT"'))
        for kind in ("portable", "flatpak"):
            upload = stage.split("name: rust-" + kind + "-", 1)[1].split("if-no-files-found:", 1)[0]
            self.assertIn("artifacts/rust/candidate/" + kind + "/SOURCE.txt", upload)

    def test_support_and_compiler_carry_matching_project_and_application_notices(self):
        workflow = (WORKFLOWS / WINDOWS_CANDIDATE).read_text()
        compile_job, payload = workflow.split("\n  compile:\n", 1)[1].split("\n  payload:\n", 1)
        payload = payload.split("\n  link:\n", 1)[0]
        for job, mode, previous, following in [
                (compile_job, "support", "linux_support.py", "name: windows-support-"),
                (payload, "verify", "path: artifacts/compiled\n", "gnullvm.py build"),
                (payload, "applications", "cmp artifacts/payload/", "cp artifacts/compiled/LICENSE"),
                (payload, "payload", "name: windows-compiler-", "name: windows-payload-")]:
            step = f'candidate_binaries.py {mode} "$ARCH"'
            self.assertLess(job.index(previous), job.index(step))
            self.assertLess(job.index(step), job.index(following))
            env = job.split(step)[0].rsplit("      - name:", 1)[1]
            for key in ("id", "digest"):
                self.assertIn("SOURCE_" + key.upper() + ": ${{ needs.window.outputs.project_" + key + " }}", env)
        selection = compile_job.split("name: windows-support-")[1].split("if-no-files-found:")[0]
        self.assertEqual([line.strip() for line in selection.rstrip().splitlines()[2:]],
                         ["artifacts/rust/local-vm-inputs/" + path for path in
                          ("prototype-worker/", "message-resource/", "process-guard/", "LICENSE", "SOURCE.txt")])
        self.assertIn('applications "$ARCH" artifacts/compiled "artifacts/payload/immich-folder-watch-windows-$ARCH.zip"',
                      payload)

    def test_candidate_msi_keeps_the_same_project_reference_in_both_downloads(self):
        windows = (WORKFLOWS / WINDOWS_CANDIDATE).read_text()
        link, inventory = windows.split("\n  link:\n", 1)[1].split("\n  inventory:\n")
        for job, mode, previous in ((link, "--actions --fetch", "cargo build --release --frozen"),
                                    (inventory, "--verify --actions", "path: artifacts/linked\n")):
            step = 'tools/rust-qa/prototype/msi/linux.py "$ARCH" "$GITHUB_SHA" artifacts/payload'
            checks = [previous, "msitools p7zip-full", step, "artifacts/linked " + mode, "uses: actions/upload-artifact@"]
            self.assertEqual(sorted(checks, key=job.index), checks)
            self.assertLess(job.index("sha256sum --strict --check SHA256SUMS"), job.index("uses: actions/upload-artifact@"))
            env = job.split(step)[0].rsplit("      - name:", 1)[1]
            for key in ("id", "digest"):
                self.assertIn("project_" + key + ": ${{ steps.sources.outputs.artifact-" + key + " }}", windows)
                self.assertIn("SOURCE_" + key.upper() + ": ${{ needs.window.outputs.project_" + key + " }}", env)
        self.assertNotIn("cargo build", inventory)
        self.assertIn('artifacts/payload - artifacts/linked --verify --actions', inventory)

    def test_candidate_programs_request_less_time_than_their_inputs(self):
        for workflow, kit, programs in (
            (WINDOWS_CANDIDATE, "windows-project-sources", [
                "windows-support", "desktop-consumer-windows-x64", "windows-compiler",
                "windows-payload", "windows-linked", "private-rust-msi", "windows-x64-sources"]),
            ("rust-candidate-linux.yaml", "rust-linux-inputs", [
                "rust-portable", "rust-flatpak", "desktop-consumer-linux-x64"]),
        ):
            with self.subTest(workflow=workflow):
                source = (WORKFLOWS / workflow).read_text()
                uploads = re.findall(r"^      - uses: actions/upload-artifact@(.+?)(?=^      - |^  \w+:|\Z)",
                                     source, re.M | re.S)
                periods = {}
                for block in uploads:
                    prefix = re.search(r"^          name: (.+?)-\$\{\{", block, re.M).group(1)
                    self.assertNotIn(prefix, periods)
                    periods[prefix] = int(re.search(r"^          retention-days: (\d+)$", block, re.M).group(1))
                self.assertEqual(periods[kit], 14)
                for name in programs:
                    self.assertEqual(periods[name], 13, name)
                self.assertEqual(set(periods) - {kit, *programs},
                                 set() if workflow == WINDOWS_CANDIDATE else {"rust-immich-linux-x64", "rust-gnome"})
                names = list(periods)
                for name in programs:
                    self.assertLess(names.index(kit), names.index(name))

    def test_candidate_window_rejects_late_jobs_and_reused_runs(self):
        script = ROOT / "tools/rust-qa/candidate_window.py"

        def check(mode, days="14", attempt="1", start=None, accepted=False):
            env = dict(os.environ, GITHUB_RETENTION_DAYS=days, GITHUB_RUN_ATTEMPT=attempt)
            env.pop("WINDOW_START", None)
            if start is not None:
                env["WINDOW_START"] = str(start)
            run = subprocess.run([sys.executable, "-IB", script, mode], env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode == 0, accepted, (mode, env.get("WINDOW_START"), run.stderr))

        now = int(time.time())
        check("linux", accepted=True)
        check("windows", start=now - 19 * 3600, days="90", accepted=True)
        for start in [None, "", "NaN", "1e10", now + 3600, now - 20 * 3600, now - 86400]:
            check("windows", start=start)
        for mode in ("linux", "windows"):
            for days in ("", "13", "0", "14.1"):
                check(mode, days=days, start=now)
            check(mode, start=now, attempt="2")
            check(mode, start=now, attempt="")

    def test_candidate_workflows_preserve_inputs_and_exercise_the_packaged_linux_worker(self):
        windows = (WORKFLOWS / WINDOWS_CANDIDATE).read_text()
        source_upload = windows.split("name: windows-x64-sources-", 1)[1].split("if-no-files-found", 1)[0]
        names = ("windows-x64-sources.tar", "SHA256SUMS", "desktop.zip", "worker.zip",
                 "LICENSE", "SOURCE.txt", "third-party-notices.zip")
        self.assertEqual([line.strip() for line in source_upload.rstrip().splitlines()[2:]],
                         ["artifacts/" + n for n in names])
        copy = "cp " + " ".join("artifacts/compiled/" + n for n in names[-3:]) + " artifacts/"
        self.assertLess(windows.index(copy), windows.index("name: windows-x64-sources-"))
        self.assertLess(windows.index("name: windows-x64-sources-"), windows.index("name: windows-compiler-"))
        linux = (WORKFLOWS / "rust-candidate-linux.yaml").read_text()
        self.assertIn("librsvg2-common", linux)
        self.assertLess(linux.index("GdkPixbuf.Pixbuf.new_from_file"), linux.index("build_linux.py"))
        trial = linux.split("Run the packaged worker", 1)[1]
        self.assertEqual(trial.count("if: matrix.arch == 'x86_64'"), 2)
        build = linux.split("\n  gnome:\n", 1)[0]
        self.assertLess(build.index("hosted-linux-namespace.sh prepare"), build.index("bwrap --unshare-all"))
        self.assertLess(build.index("bwrap --unshare-all"), build.index("successor_worker.py"))
        self.assertLess(build.index("--flush-probe /probe.so"), build.index("hosted-linux-namespace.sh cleanup"))
        self.assertIn("if: always() && matrix.arch == 'x86_64'\n        run: bash tools/rust-qa/hosted-linux-namespace.sh cleanup", build)
        self.assertIn("sha256sum --check SHA256SUMS", trial)
        disconnect = trial.split("/qa/editor_disconnect.py /package/immich-folder-watch-worker", 1)
        self.assertEqual(len(disconnect), 2)
        self.assertIn('bwrap --unshare-all --clearenv --die-with-parent --new-session', disconnect[0])
        self.assertIn('--ro-bind "$dir" /package --ro-bind tools/rust-qa/prototype /qa', disconnect[0])
        self.assertIn('> "$OUT/editor-disconnect.json"', disconnect[1])
        self.assertIn('artifacts/rust/candidate/editor-disconnect.json', disconnect[1])
        boundary = disconnect[1].split("/qa/editor_stop_boundary.py /package/immich-folder-watch-worker", 1)
        self.assertEqual(len(boundary), 2)
        self.assertIn('bwrap --unshare-all --clearenv --die-with-parent --new-session', boundary[0])
        self.assertIn('--ro-bind "$dir" /package --ro-bind tools/rust-qa/prototype /qa', boundary[0])
        self.assertIn('> "$OUT/editor-stop-boundary.json"', boundary[1])
        self.assertIn('artifacts/rust/candidate/editor-stop-boundary.json', boundary[1])
        self.assertIn('immich_server.py "$dir/immich-folder-watch-worker"', trial)

    def test_gnome_trials_use_only_same_run_x64_packages_and_retain_only_results(self):
        source = (WORKFLOWS / "rust-candidate-linux.yaml").read_text()
        build, gnome = source.split("\n  gnome:\n", 1)
        for script in ("profile_media", "profile_albums", "accepted_upload"):
            self.assertIn(f'{script}.py "$dir/immich-folder-watch-worker"', build)
        self.assertIn('gnome_diagnostics.py results', gnome)
        self.assertNotIn("actions/download-artifact", build)
        self.assertIn("needs: build", gnome)
        self.assertIn("package: [portable, flatpak]", gnome)
        self.assertIn("rust-${{ matrix.package }}-x86_64-${{ github.sha }}", gnome)
        self.assertIn("--gpg-verify-remote=ifw-runtime", gnome)
        self.assertNotIn("--no-gpg-verify", gnome)
        self.assertIn("sha256sum --check SHA256SUMS", gnome)
        self.assertIn("--real-server", gnome)
        session = gnome.split("Cancel a private logout", 1)[1].split("      - name:", 1)[0]
        self.assertIn("if: matrix.package == 'portable'", session)
        self.assertIn("tools/rust-qa/prototype/gnome_session_end.py", session)
        self.assertIn("candidate/immich-folder-watch-linux-x64/immich-folder-watch --output session-end", session)
        self.assertIn("cat session-end/result.json", session)
        self.assertIn("--mode single-folder", gnome)
        self.assertEqual(re.findall(r"^ +path: (.+)$", gnome, re.M), ["candidate", "results/result.json"])

    def test_archived_windows_reference_runs_only_the_original_compilers_and_linker(self):
        self.check_rust_workflow(WINDOWS_REFERENCE_LINK, {"actions/checkout", "actions/upload-artifact"})
        source = (WORKFLOWS / WINDOWS_REFERENCE_LINK).read_text()
        trigger, job = source.split("\njobs:\n", 1)
        self.assertEqual(re.findall(r"^  ([a-z_]+):$", trigger, re.M), ["workflow_dispatch"])
        self.assertIn("default: '0caf8165'", trigger)
        self.assertIn("options: ['0caf8165', '07e3a7ef', '56a25007', '6db1b8ec', 'bcb582c1', 'd0e8d92e', '589014bd']", trigger)
        self.assertIn("REFERENCE: ${{ inputs.reference }}", job)
        self.assertIn("    runs-on: windows-2025\n", job)
        self.assertIn("        role: [desktop, worker]\n", job)
        self.assertIn("      NATIVE_TARGET: x86_64-pc-windows-msvc\n", job)
        self.assertIn("switch -CaseSensitive ($env:REFERENCE)", job)
        self.assertEqual(re.findall(r"^            '([0-9a-f]{8})' \{ \$revision = '([^']+)' \}$", job, re.M), [
            ("589014bd", "589014bd62d2fed1c67958b826e7429aeced0bf1"),
            ("d0e8d92e", "d0e8d92e854256ad7416fcade700aa41049c9293"),
            ("bcb582c1", "bcb582c189ec9a4f81e98ce75241614e716cdd5d"),
            ("6db1b8ec", "6db1b8ece884a478711654c55f791936b1730699"),
            ("56a25007", "56a250079d0ebbe4f2751c9714648ad801ea706e"),
            ("07e3a7ef", "07e3a7efc245916cccf2236985b6cb91d56fd93c"),
            ("0caf8165", "0caf81653c615fa148419f7e68d19b46aa8a39ba"),
        ])
        self.assertIn("default { throw 'Unknown reference package' }", job)
        self.assertEqual(re.findall(r"^          git (.+)$", job, re.M), ["switch --detach $revision"])
        self.assertIn('"REPLAY_REVISION=$revision" >> $env:GITHUB_ENV', job)
        self.assertIn('run: bash tools/rust-qa/install-toolchain.sh "$NATIVE_TARGET"', job)
        self.assertEqual(re.findall(r"^          python -B (.+)$", job, re.M), [
            '"$env:RUNNER_TEMP/ifw-link-observer/reference_link.py" ${{ matrix.role }} '
            'artifacts/rust/reference-link/${{ matrix.role }} --revision "$env:REPLAY_REVISION" '
            '--index-python "$($version.FullName)/x64/python.exe"',
        ])
        output = "artifacts/rust/reference-link/${{ matrix.role }}/"
        paths = job.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [output + "comparison.json", output + "index.json"])
        # All references may run only the reviewed shell steps. A new step,
        # job or alternate shell needs review even if the commands above remain present.
        normalized = re.sub(r"^(      - uses: actions/[\w-]+)@[0-9a-f]{40}(?: # [^\n]*)?$",
                            r"\1@PINNED", source, flags=re.M)
        self.assertEqual(hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
                         "1a00e1ae91ff56d9473f65871a7ce5971f0e4783f5a21bc102177cb738fe0796")
        # Only these two Python files come from the triggering revision. Review their
        # executable behavior before allowing a change to this hosted compiler exception.
        observers = ROOT / "tools/rust-qa/prototype/offline/windows"
        for name, digest in {
            "reference_link.py": "01e9d2050d17f3abc8d454cb631a54fa4a55a0d3be8793f7f05eddfb0a30b54a",
            "coff_inputs.py": "f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539",
        }.items():
            with self.subTest(observer=name):
                self.assertIn(f"'{name}' = '{digest}'", job)
                source_bytes = (observers / name).read_text(encoding="utf-8").encode("utf-8")
                self.assertEqual(hashlib.sha256(source_bytes).hexdigest(), digest)

    def test_native_linux_notification_workflow_is_branch_bound_and_cannot_publish(self):
        self.check_rust_workflow("rust-linux-notification.yaml", {"actions/checkout", "actions/upload-artifact"})

    def test_native_notices_use_the_hash_of_the_uploaded_receipt(self):
        source = (WORKFLOWS / "rust-desktop-assessment.yaml").read_text()
        stages = source.split("      - name: Retain the exact native compiler receipt ZIP\n", 1)[1]
        original, rest = stages.split("      - name: Assemble and read back the original notices", 1)
        assembly, rest = rest.split("      - name: Retain the verified native development notices", 1)
        published = rest.split("      - name:", 1)[0]
        self.assertIn("id: receipt_zip", original)
        self.assertIn("archive: false", original)
        self.assertIn("rust-native-input-${{ matrix.target }}-${{ github.sha }}.zip", original)
        self.assertIn("steps.receipt_zip.outputs.artifact-digest", assembly)
        self.assertEqual(assembly.count('--archive-sha256 "$digest"'), 2)
        self.assertIn("steps.notices.outcome == 'success'", published)
        self.assertIn("archive: false", published)

    def test_native_compiler_download_record_is_identical_with_windows_newlines(self):
        script = (ROOT / "tools/rust-qa/install-toolchain.sh").read_text()
        selection = script.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
        inputs = ROOT / "rust/toolchain-inputs.json"
        for target, spec in json.loads(inputs.read_text())["targets"].items():
            with self.subTest(target=target):
                code = "import sys\nsys.stdout.reconfigure(newline='\\r\\n')\n" + selection
                pair = subprocess.check_output([sys.executable, "-c", code, str(inputs), target])
                self.assertEqual(pair, f"{spec['rust']['url']} {spec['rust']['sha256']}\n".encode("ascii"))

    def test_winget_scripts_do_not_interpolate_expression_source(self):
        source = (WORKFLOWS / "winget.yaml").read_text()
        scripts = re.findall(r"^        run: \|\n((?:^          .*\n|^\n)*)", source, re.M)
        self.assertGreater(len(scripts), 5)
        for script in scripts:
            self.assertNotIn("${{", script)


class ReleaseCheckoutSecurityTests(unittest.TestCase):
    def setUp(self):
        source = (WORKFLOWS / "release.yaml").read_text()
        self.job = source.split("  build-flatpak:\n", 1)[1].split("\n  publish-release:", 1)[0]
        guard = self.job.split("      - name: Verify trusted release checkout\n", 1)[1]
        guard = guard.split("\n      - name:", 1)[0]
        self.script = "\n".join(
            line[10:] for line in guard.split("        run: |\n", 1)[1].splitlines()
        )

    def test_trusted_checkout_and_guard_precede_repository_execution(self):
        checkout = self.job.split("      - name: Checkout\n", 1)[1].split("\n      - name:", 1)[0]
        self.assertIn("ref: refs/heads/${{ github.event.repository.default_branch }}", checkout)
        self.assertNotIn("needs.prepare-release.outputs.target_sha", checkout)
        self.assertLess(self.job.index("- name: Verify trusted release checkout"),
                        self.job.index("- name: Read pinned Flatpak SDK"))
        self.assertIn('TARGET_SHA: ${{ needs.prepare-release.outputs.target_sha }}', self.job)
        self.assertIn('--commit "$TARGET_SHA"', self.job)
        self.assertNotIn("${{", self.script)

    def test_guard_accepts_only_exact_checked_out_commit_before_execution(self):
        # Windows also exposes a WSL bash launcher; use Git Bash for this native
        # temporary checkout, matching the shell used by Actions' bash steps.
        bash = shutil.which("bash")
        if os.name == "nt":
            git_path = Path(shutil.which("git") or "")
            bash = str(git_path.parent.parent / "bin" / "bash.exe")
        self.assertTrue(bash and Path(bash).is_file(), "A working Bash executable is required")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True).strip()
            git("init", "--quiet")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "--quiet", "--allow-empty", "-m", "First")
            old = git("rev-parse", "HEAD")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "--quiet", "--allow-empty", "-m", "Second")
            current = git("rev-parse", "HEAD")
            env = {**os.environ, "GITHUB_WORKSPACE": root.as_posix(),
                   "GIT_TEST_ASSUME_DIFFERENT_OWNER": "1", "LC_ALL": "C",
                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
            ownership_check = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, env=env,
                capture_output=True, text=True, timeout=10,
            )
            self.assertNotEqual(ownership_check.returncode, 0)
            self.assertIn("dubious ownership", ownership_check.stderr)
            cases = [(current, True), (old, False), ("f" * 40, False),
                     ("", False), ("main", False), (current + "\n", False),
                     ("$(touch injected)", False), ("'; touch injected; #", False)]
            for target, allowed in cases:
                with self.subTest(target=target):
                    sentinel = root / "executed"
                    sentinel.unlink(missing_ok=True)
                    result = subprocess.run(
                        [str(bash), "-c", self.script + "\ntouch executed\n"],
                        cwd=root, env={**env, "TARGET_SHA": target},
                        capture_output=True, text=True, timeout=10,
                    )
                    self.assertEqual(result.returncode == 0, allowed, result.stdout + result.stderr)
                    self.assertEqual(sentinel.exists(), allowed)
                    self.assertFalse((root / "injected").exists())


@unittest.skipUnless(PWSH, "PowerShell is required; Windows CI runs these regression cases")
class WinGetPowerShellSecurityTests(unittest.TestCase):
    def run_script(self, script: str, env: dict[str, str] | None = None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script_path = root / "test.ps1"
            output = root / "github-output"
            script_path.write_text(script)
            result = subprocess.run(
                [str(PWSH), "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(script_path)],
                cwd=root,
                env={**os.environ, "GITHUB_OUTPUT": str(output), "XDG_CACHE_HOME": str(root / "cache"),
                     "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data"), **(env or {})},
                capture_output=True, text=True, timeout=30,
            )
            return result, output.read_text() if output.exists() else "", (root / "injected").exists()

    def test_manual_release_uses_validated_tag_and_workflow_commit(self):
        result, output, _ = self.run_script(workflow_script("Determine checkout ref"), {
            "MANUAL_TAG": "v2.11.3", "EVENT_NAME": "workflow_dispatch", "WORKFLOW_SHA": "a" * 40,
        })
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output, f"target_ref={'a' * 40}\nrelease_tag=v2.11.3\n")

    def test_release_event_uses_validated_tag(self):
        result, output, _ = self.run_script(workflow_script("Determine checkout ref"), {
            "EVENT_RELEASE_TAG": "v2.11.3", "EVENT_NAME": "release", "MANUAL_TAG": "",
        })
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output, "target_ref=v2.11.3\nrelease_tag=v2.11.3\n")

    def test_rejects_script_and_output_injection_before_checkout(self):
        for value in ['$(Set-Content injected yes)', 'v1.2.3\nrelease_tag=v9.9.9',
                      '"; Set-Content injected yes; #', 'v1.2.3-rc.1', 'v01.2.3', 'V1.2.3']:
            for field, event in [("MANUAL_TAG", "workflow_dispatch"), ("EVENT_RELEASE_TAG", "release")]:
                with self.subTest(value=value, field=field):
                    result, output, injected = self.run_script(workflow_script("Determine checkout ref"), {
                        "MANUAL_TAG": "", "EVENT_RELEASE_TAG": "", field: value,
                        "EVENT_NAME": event, "WORKFLOW_SHA": "a" * 40,
                    })
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(output, "")
                    self.assertFalse(injected)

    def test_download_hash_mismatch_stops_before_execution(self):
        script = '''
function Invoke-WebRequest { param($Uri, $OutFile) Set-Content $OutFile 'tampered executable' }
''' + workflow_script("Download and verify pinned wingetcreate") + '\nSet-Content injected yes\n'
        result, _, executed = self.run_script(script)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA-256 verification failed", result.stderr)
        self.assertFalse(executed)


if __name__ == "__main__":
    unittest.main()
