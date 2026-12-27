"""The semantic coverage gate must observe opposite target configurations."""
import io
import unittest

from verify import read_coverage


WINDOWS_PATH = "rust/crates/safe-fs/src/legacy_config_path.rs"
SHARED_PATH = "rust/crates/ifw-persistence/src/config_yaml/sources.rs"
WINDOWS_ONLY = {
    "rust/apps/immich-folder-watch/src/service_default.rs",
    "rust/apps/immich-folder-watch/src/worker/legacy_import/service.rs",
    "rust/apps/immich-folder-watch/src/worker/legacy_import/service_windows.rs",
    "rust/apps/immich-folder-watch/src/worker/legacy_import/windows.rs",
    "rust/apps/immich-folder-watch/src/upgrade/windows.rs",
    "rust/apps/immich-folder-watch/src/upgrade/windows/minor.rs",
    "rust/apps/immich-folder-watch/src/windows_inventory.rs",
    "rust/desktop/src/platform_windows.rs",
    "rust/desktop/src/platform_windows/appearance.rs",
    "rust/desktop/src/platform_windows/instance.rs",
    "rust/desktop/src/platform_windows/tray.rs",
    "rust/desktop-tray/src/windows.rs",
    WINDOWS_PATH,
    "rust/crates/safe-fs/src/windows.rs",
    "rust/crates/safe-fs/src/windows_private_directory.rs",
    "rust/crates/safe-fs/src/watch_windows.rs",
    "rust/crates/safe-fs/src/watch_windows_overflow_test.rs",
    "rust/crates/desktop-platform-log/src/windows.rs",
    "rust/crates/ifw-http/src/local_time/windows.rs",
    "rust/crates/ifw-http/src/windows_settings.rs",
    "rust/crates/ifw-persistence/src/recovery/settings_original.rs",
    "rust/crates/ifw-persistence/src/recovery/settings_publish_windows.rs",
    "rust/crates/ifw-persistence/src/repair_model/retired_source.rs",
    "rust/crates/ifw-persistence/tests/recovery_set/settings_apply_windows.rs",
    "rust/crates/ifw-persistence/tests/recovery_set/settings_original_windows.rs",
}
LINUX_ONLY = {
    "rust/apps/immich-folder-watch/src/flatpak_upgrade/linux.rs",
    "rust/apps/immich-folder-watch/src/flatpak_profile.rs",
    "rust/apps/immich-folder-watch/src/flatpak_upgrade/handover.rs",
    "rust/apps/immich-folder-watch/src/flatpak_upgrade/writer_update.rs",
    "rust/apps/immich-folder-watch/src/flatpak_upgrade/origin.rs",
    "rust/desktop/src/app/session.rs",
    "rust/desktop/src/autostart/portal.rs",
    "rust/desktop/src/controller/log_portal.rs",
    "rust/desktop/src/picker/document_labels.rs",
    "rust/desktop/src/platform_linux.rs",
    "rust/desktop/src/platform_linux/appearance.rs",
    "rust/desktop/src/platform_linux/appearance_style.rs",
    "rust/desktop/src/platform_linux/menu.rs",
    "rust/desktop/src/platform_linux/notices.rs",
    "rust/desktop/src/platform_linux/notices/portal.rs",
    "rust/desktop/src/platform_linux/status.rs",
    "rust/desktop/src/session_monitor.rs",
    "rust/desktop-tray/src/linux.rs",
    "rust/desktop-tray/src/linux/menu.rs",
    "rust/desktop-tray/src/linux/watcher.rs",
    "rust/apps/immich-folder-watch/src/linux_launch_path.rs",
    "rust/apps/immich-folder-watch/src/worker/editor/portal_history.rs",
    "rust/crates/ifw-persistence/src/mapping_read/rebind.rs",
    "rust/crates/ifw-persistence/src/mapping_read/rebind/tests.rs",
    "rust/apps/immich-folder-watch/src/worker/legacy_import/linux.rs",
    "rust/apps/immich-folder-watch/src/linux_legacy.rs",
    "rust/apps/immich-folder-watch/src/worker/recovery/mounts.rs",
    "rust/crates/ifw-http/src/digest_proxy.rs",
    "rust/crates/ifw-http/src/local_time/linux.rs",
    "rust/crates/ifw-persistence/src/initialization/displaced_wal.rs",
    "rust/crates/ifw-persistence/src/recovery/settings_publish.rs",
    "rust/crates/ifw-persistence/tests/recovery_set/settings_publish.rs",
    "rust/crates/safe-fs/src/linux.rs",
    "rust/crates/safe-fs/src/unlink_linux.rs",
    "rust/crates/safe-fs/src/watch_linux.rs",
}
TRACKED = WINDOWS_ONLY | LINUX_ONLY | {
    SHARED_PATH,
    # Both integration test crate roots have active coverage rows even
    # when the target excludes their Linux-only test bodies.
    "rust/apps/immich-folder-watch/tests/default_profile.rs",
    "rust/crates/ifw-persistence/tests/source_rebind.rs",
    "rust/desktop-tray/src/lib.rs",
    "rust/crates/ifw-http/src/local_time.rs",
    "rust/desktop/src/appearance.rs",
    "rust/desktop/src/app.rs",
    "rust/desktop/src/controller.rs",
    "rust/desktop/src/main.rs",
    "rust/apps/immich-folder-watch/src/storage_session/published_restart_tests.rs",
    "rust/apps/immich-folder-watch/src/worker/legacy_import/successor.rs",
    "rust/apps/immich-folder-watch/src/worker/legacy_import/service_copy.rs",
    "rust/crates/safe-fs/src/unlink_windows.rs",
}


class SemanticCoverageTests(unittest.TestCase):
    def test_each_target_must_analyze_its_own_code(self):
        for target, skipped in (("x86_64-unknown-linux-gnu", WINDOWS_ONLY),
                                ("x86_64-pc-windows-msvc", LINUX_ONLY)):
            with self.subTest(target=target):
                rows = {name: "cfg-skipped" if name in skipped else "active" for name in TRACKED}
                header = "path,status\n"
                csv_rows = [f"{name},{status}\n" for name, status in rows.items()]
                report = header + "".join(csv_rows)
                self.assertEqual(read_coverage(io.StringIO(report), TRACKED, target), rows)

                for name in TRACKED:
                    other = "active" if name in skipped else "cfg-skipped"
                    with self.subTest(path=name), self.assertRaises(ValueError):
                        read_coverage(io.StringIO(report.replace(f"{name},{rows[name]}", f"{name},{other}")), TRACKED, target)

                opposite = "active" if WINDOWS_PATH in skipped else "cfg-skipped"
                for invalid in (
                    report.replace(f"{WINDOWS_PATH},{rows[WINDOWS_PATH]}", f"{WINDOWS_PATH},{opposite}"),
                    report.replace(f"{SHARED_PATH},active", f"{SHARED_PATH},cfg-skipped"),
                    report.replace(f"{SHARED_PATH},active", f"{SHARED_PATH},unresolved"),
                    report.replace(f"{SHARED_PATH},active\n", ""),
                    report + f"{SHARED_PATH},active\n",
                    report + "untracked.rs,active\n",
                ):
                    with self.assertRaises(ValueError):
                        read_coverage(io.StringIO(invalid), TRACKED, target)
