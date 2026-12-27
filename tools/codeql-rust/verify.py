"""Bind Rust CodeQL results to the selected Git sources, target cfg and security suite."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import unquote
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
CFG_SKIPPED = {
    "x86_64-unknown-linux-gnu": {
        "apps/immich-folder-watch/src/service_default.rs",
        "apps/immich-folder-watch/src/worker/legacy_import/service.rs",
        "apps/immich-folder-watch/src/worker/legacy_import/service_windows.rs",
        "apps/immich-folder-watch/src/worker/legacy_import/windows.rs",
        "apps/immich-folder-watch/src/upgrade/windows.rs",
        "apps/immich-folder-watch/src/upgrade/windows/minor.rs",
        "apps/immich-folder-watch/src/windows_inventory.rs",
        "desktop/src/platform_windows.rs",
        "desktop/src/platform_windows/appearance.rs",
        "desktop/src/platform_windows/instance.rs",
        "desktop/src/platform_windows/tray.rs",
        "desktop-tray/src/windows.rs",
        "crates/desktop-platform-log/src/windows.rs",
        "crates/ifw-http/src/local_time/windows.rs",
        "crates/ifw-http/src/windows_settings.rs",
        "crates/ifw-persistence/src/recovery/settings_original.rs",
        "crates/ifw-persistence/src/recovery/settings_publish_windows.rs",
        "crates/ifw-persistence/src/repair_model/retired_source.rs",
        "crates/ifw-persistence/tests/recovery_set/settings_apply_windows.rs",
        "crates/ifw-persistence/tests/recovery_set/settings_original_windows.rs",
        "crates/safe-fs/src/legacy_config_path.rs",
        "crates/safe-fs/src/windows.rs",
        "crates/safe-fs/src/windows_private_directory.rs",
        "crates/safe-fs/src/watch_windows.rs",
        "crates/safe-fs/src/watch_windows_overflow_test.rs",
    },
    "x86_64-pc-windows-msvc": {
        "apps/immich-folder-watch/src/flatpak_upgrade/linux.rs",
        "apps/immich-folder-watch/src/flatpak_profile.rs",
        "apps/immich-folder-watch/src/flatpak_upgrade/handover.rs",
        "apps/immich-folder-watch/src/flatpak_upgrade/writer_update.rs",
        "apps/immich-folder-watch/src/flatpak_upgrade/origin.rs",
        "desktop/src/app/session.rs",
        "desktop/src/autostart/portal.rs",
        "desktop/src/controller/log_portal.rs",
        "desktop/src/picker/document_labels.rs",
        "desktop/src/platform_linux.rs",
        "desktop/src/platform_linux/appearance.rs",
        "desktop/src/platform_linux/appearance_style.rs",
        "desktop/src/platform_linux/menu.rs",
        "desktop/src/platform_linux/notices.rs",
        "desktop/src/platform_linux/notices/portal.rs",
        "desktop/src/platform_linux/status.rs",
        "desktop/src/session_monitor.rs",
        "desktop-tray/src/linux.rs",
        "desktop-tray/src/linux/menu.rs",
        "desktop-tray/src/linux/watcher.rs",
        "apps/immich-folder-watch/src/linux_launch_path.rs",
        "apps/immich-folder-watch/src/worker/editor/portal_history.rs",
        "crates/ifw-persistence/src/mapping_read/rebind.rs",
        "crates/ifw-persistence/src/mapping_read/rebind/tests.rs",
        "apps/immich-folder-watch/src/worker/legacy_import/linux.rs",
        "apps/immich-folder-watch/src/linux_legacy.rs",
        "apps/immich-folder-watch/src/worker/recovery/mounts.rs",
        "crates/ifw-http/src/digest_proxy.rs",
        "crates/ifw-http/src/local_time/linux.rs",
        "crates/ifw-persistence/src/initialization/displaced_wal.rs",
        "crates/ifw-persistence/src/recovery/settings_publish.rs",
        "crates/ifw-persistence/tests/recovery_set/settings_publish.rs",
        "crates/safe-fs/src/linux.rs",
        "crates/safe-fs/src/unlink_linux.rs",
        "crates/safe-fs/src/watch_linux.rs",
    },
}
# The bundle's resolved security-extended suite. Hash its sorted 20 alert IDs followed
# by the sorted 40 relative BQRS names, each with a trailing LF.
SUITE_SHA256 = "b60a8777ab8b6076087574aa3181ec5eca9248018fd1b122415ce02e2572ec31"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_coverage(stream, tracked, target):
    skipped = {"rust/" + name for name in CFG_SKIPPED[target]}
    if not skipped <= tracked:
        raise ValueError("The Rust tree is missing the reviewed target-specific sources")
    reader = csv.DictReader(stream)
    if reader.fieldnames != ["path", "status"]:
        raise ValueError("Expected path and status columns in coverage.csv")
    coverage = {}
    for row in reader:
        name, status = row["path"], row["status"]
        if None in row or name not in tracked or name in coverage:
            raise ValueError(f"Invalid or duplicate coverage row for {name!r} on {target}")
        expected = "cfg-skipped" if name in skipped else "active"
        if status != expected:
            raise ValueError(f"Rust coverage for {name} on {target}: expected {expected}, got {status!r}")
        coverage[name] = status
    missing = tracked - coverage.keys()
    if missing:
        raise ValueError(f"Missing Rust coverage on {target}: {', '.join(sorted(missing))}")
    return coverage


def verify(work, revision, target, bundle_digest):
    out = work / "results"
    tree = git("rev-parse", revision + ":rust").decode().strip()
    files = git("ls-tree", "-r", "-z", "--name-only", revision, "--", "rust", "tools/rust-qa/yaml/src")
    tracked = {name for name in files.decode().split("\0") if name.endswith(".rs")}
    with (out / "coverage.csv").open(newline="", encoding="utf-8") as stream:
        coverage = read_coverage(stream, tracked, target)
    hashes = {}
    with ZipFile(work / "db/src.zip") as archive:
        prefix = (work / "source").as_posix().lstrip("/") + "/"
        for name in sorted(tracked):
            extracted = archive.read(prefix + name)
            if extracted != git("cat-file", "blob", revision + ":" + name):
                raise ValueError(f"CodeQL archived different source bytes for {name}")
            hashes[name] = sha256(extracted)

    sarif = (out / "results.sarif").read_bytes()
    document = json.loads(sarif)
    run, = document["runs"]
    invocation, = run["invocations"]
    driver = run["tool"]["driver"]
    packs = {ext["name"]: ext["semanticVersion"].partition("+")[0] for ext in run["tool"]["extensions"]}
    if (document["version"] != "2.1.0" or driver["name"] != "CodeQL" or driver["semanticVersion"] != "2.27.5"
            or packs.get("codeql/rust-queries") != "0.1.47" or packs.get("codeql/rust-all") != "0.2.26"
            or invocation["executionSuccessful"] is not True):
        raise ValueError("The expected Rust CodeQL packs did not complete the analysis")
    rules = sorted(rule["id"] for rule in driver["rules"] if "security" in rule["properties"].get("tags", []))
    queries = sorted(path.relative_to(work / "db/results").as_posix()
                     for path in (work / "db/results/codeql/rust-queries").rglob("*.bqrs"))
    if sha256(("\n".join(rules + queries) + "\n").encode()) != SUITE_SHA256:
        raise ValueError("The pinned Rust security-extended suite did not produce all expected queries and rules")
    notifications = invocation["toolExecutionNotifications"]
    extracted_files = {
        unquote(loc["physicalLocation"]["artifactLocation"]["uri"]) for notice in notifications
        if notice.get("descriptor", {}).get("id") == "rust/diagnostics/successfully-extracted-files"
        for loc in notice["locations"]
    }
    metrics = {m["ruleId"]: m["value"] for m in run["properties"]["metricResults"]}
    if (extracted_files != tracked or metrics.get("rust/summary/number-of-successfully-extracted-files") != len(tracked)
            or metrics.get("rust/summary/number-of-files-extracted-with-errors") != 0
            or metrics.get("rust/summary/lines-of-user-code", 0) <= 0):
        raise ValueError("The Rust SARIF extraction diagnostics do not cover the Git source inventory")
    levels = Counter(notice.get("level", "warning") for notice in notifications)
    low_quality = any(n.get("descriptor", {}).get("id") == "rust/diagnostic/database-quality" for n in notifications)
    alerts = Counter(result["ruleId"] for result in run["results"])
    report = {
        "revision": revision, "rustTree": tree, "yamlSourceTree": git("rev-parse", revision + ":tools/rust-qa/yaml/src").decode().strip(), "target": target, "bundleSha256": bundle_digest,
        "cliVersion": driver["semanticVersion"], "packs": packs, "analysisCompleted": True,
        "sourceSha256": hashes, "semanticCoverage": coverage, "lowDatabaseQuality": low_quality, "executedQueries": queries,
        "securityRules": rules, "suiteSha256": SUITE_SHA256, "alerts": dict(alerts), "notificationLevels": dict(levels),
        "linesOfUserCode": metrics["rust/summary/lines-of-user-code"], "sarifSha256": sha256(sarif),
    }
    (out / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{target}: {len(tracked)} verified sources, {len(queries)} queries, "
          f"{len(rules)} security rules, {alerts.total()} alerts, {levels['error']} analysis errors")
    if alerts or levels["error"] or low_quality:
        raise SystemExit("Review the findings and diagnostics in results.sarif")


if __name__ == "__main__":
    directory, head, cfg, bundle = sys.argv[1:]
    verify(Path(directory).resolve(), head, cfg, bundle)
