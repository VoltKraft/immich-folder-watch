"""Make an offline test DVD from the two native x64 compiler archives for one revision."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
TARGET = "x86_64-pc-windows-msvc"
PRIOR_OVERLAP_REVISION = "57ffd9e0365849b1852ed12283357402487cbd60"
PRIOR_OVERLAP_ARCHIVE = "07a2be93f9061ecf21950ed77a61e2cd711618c9c5bb347ea5909be83fd347c6"
BOOTSTRAP = r"""
$ErrorActionPreference='Stop'
$port=[IO.Ports.SerialPort]::new('COM1',115200,'None',8,'One')
$port.Encoding=[Text.UTF8Encoding]::new($false)
$port.Open()
try {
    $py="$env:LOCALAPPDATA\IFW-QA\tools-db1f126\python\python.exe"
    $expected='7c2fc2b303a4ee3cc14cc17b47bc6e8bca98c78792edd123b846a560da44b203'
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $py).Hash.ToLowerInvariant() -cne $expected) {throw 'Unexpected guest Python'}
    $start=[Diagnostics.ProcessStartInfo]::new()
    $start.FileName=$py
    $start.Arguments='-X utf8 -IB "'+(Join-Path $PSScriptRoot 'windows_guest.py')+'"'
    $start.UseShellExecute=$false
    $start.RedirectStandardOutput=$true
    $start.RedirectStandardError=$true
    $start.StandardOutputEncoding=[Text.Encoding]::UTF8
    $start.StandardErrorEncoding=[Text.Encoding]::UTF8
    $process=[Diagnostics.Process]::Start($start)
    try {
        $output=$process.StandardOutput.ReadToEndAsync()
        $errors=$process.StandardError.ReadToEndAsync()
        $process.WaitForExit()
        $stdout=$output.GetAwaiter().GetResult()
        $stderr=$errors.GetAwaiter().GetResult()
        if ($process.ExitCode -ne 0 -or $stderr) {throw "Guest Python exited $($process.ExitCode). $stderr"}
        $obj=$stdout | ConvertFrom-Json
    } finally {$process.Dispose()}
    $status=if ($null -eq $obj.failedSteps) {'passed'} else {'failed'}
    $port.WriteLine('IFW-PROTOTYPE '+(@{status=$status;result=$obj}|ConvertTo-Json -Depth 15 -Compress))
} catch {
    $port.WriteLine('IFW-PROTOTYPE '+(@{status='failed';error=$_.Exception.Message}|ConvertTo-Json -Compress))
} finally {$port.Dispose()}
"""


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract(archive, archive_hash, revision, output, gui):
    name = "immich-folder-watch.exe" if gui else "immich-folder-watch-worker.exe"
    if digest(archive) != archive_hash:
        raise ValueError(f"Artifact SHA-256 mismatch for {name}")
    with zipfile.ZipFile(archive) as compiled:
        receipt_name = "compiler.json" if gui else "build.json"
        if any(compiled.namelist().count(n) != 1 for n in [name, receipt_name]):
            raise ValueError(f"Missing or ambiguous compiler contents in {archive.name}")
        if compiled.getinfo(receipt_name).file_size > 1024 * 1024 or compiled.getinfo(name).file_size > 200 * 1024**2:
            raise ValueError("Oversized compiler input")
        receipt = json.loads(compiled.read(receipt_name).decode("utf-8-sig"))
        if receipt["revision"] != revision or receipt["target"] != TARGET:
            raise ValueError(f"Wrong compiler revision or architecture for {name}")
        with compiled.open(name) as source, (output / name).open("xb") as binary:
            shutil.copyfileobj(source, binary)
    expected = receipt["executableSha256" if gui else "sha256"]
    if digest(output / name) != expected:
        raise ValueError(f"Compiler receipt mismatch for {name}")
    with (output / name).open("rb") as binary:
        header = binary.read(64)
        if len(header) < 64 or header[:2] != b"MZ":
            raise ValueError("Missing PE header")
        binary.seek(struct.unpack_from("<I", header, 0x3C)[0])
        if binary.read(6) != b"PE\x00\x00\x64\x86":
            raise ValueError("Expected a native x86-64 Windows executable")
    return name, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--revision")
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--worker-sha256")
    parser.add_argument("--gui", type=Path)
    parser.add_argument("--gui-sha256")
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--direct-proxy", action="store_true", help="Temporarily select the direct route in the isolated guest")
    parser.add_argument("--flat-only", action="store_true", help="Run the single-album flow on earlier compiler revisions")
    parser.add_argument("--tray", action="store_true", help="Exercise the retained editor from the real Windows notification area")
    parser.add_argument("--live-apply", action="store_true", help="Observe a normally opened watcher across refused and accepted source edits")
    parser.add_argument("--connection-tools", action="store_true", help="Extend the live editor test with draft checks, permissions and opening file logs")
    parser.add_argument("--native-worker", action="store_true", help="Exercise native file notifications, reachability and remote album unassignment")
    parser.add_argument("--watch-timing", action="store_true", help="Exercise idle album polling and uploadNew arrivals before Stop or EOF")
    parser.add_argument("--inspect-legacy", action="store_true", help="Inspect a synthetic profile alongside an active SQLite writer")
    parser.add_argument("--system-proxy", action="store_true", help="Check Windows default discovery and the diagnostic for a configured PAC")
    parser.add_argument("--file-moves", action="store_true", help="Exercise local and remote moves on revisions with identity-based reconciliation")
    parser.add_argument("--large-folder-moves", action="store_true", help="Exercise 257-photo renames and restart of the pending upload queue")
    parser.add_argument("--large-folder-deletion", choices=("trash", "preserve"),
                        help="Check a local deletion beyond 256 photos against the expected remote result")
    parser.add_argument("--large-album-unassign", choices=("recover", "preserve"),
                        help="Remove an active photo from the album and check the local recovery copy")
    parser.add_argument("--mixed-mode-deletion", choices=("trash", "preserve"),
                        help="Remove a mirrored file with two separate upload inboxes in the same profile")
    parser.add_argument("--duplicate-names", choices=("select", "refuse"),
                        help="Check competing originals with one local name and the saved mapping after restart")
    parser.add_argument("--duplicate-album-titles", choices=("isolate", "block"),
                        help="Check two albums competing for one subdirectory alongside independent downloads")
    parser.add_argument("--download-order", action="store_true", help="Exercise transfer order and batch limits across sync sources")
    parser.add_argument("--download-retry", choices=("old", "fixed"), help="Exercise missing originals across two sync sources with a one-file batch")
    parser.add_argument("--desktop-only", action="store_true", help="Repeat desktop observations on the same verified compiler pair")
    parser.add_argument("--file-error", action="store_true", help="Compare a native file error in the overview and saved log")
    parser.add_argument("--folder-default", choices=("old", "fixed"), help="Add an upload folder and verify its subfolder scope")
    parser.add_argument("--filter-entry", choices=("old", "fixed"), help="Edit delimited filters and verify the actual uploaded originals")
    parser.add_argument("--source-album", choices=("old", "fixed"), help="Verify the initial album for a new upload source in the ordinary editor")
    parser.add_argument("--overlapping-uploads", choices=("old", "fixed"), help="Verify which overlapping source uploads and maps the original")
    parser.add_argument("--overlap-history-worker", type=Path, help="Create overlapping mapping history using the original 57ffd9e worker archive")
    parser.add_argument("--unicode-filters", choices=("old", "fixed"), help="Check Unicode wildcard exclusions from a shipping profile")
    parser.add_argument("--settings-races", action="store_true", help="Exercise changes to the stored YAML during checked Apply")
    parser.add_argument("--desktop-services", action="store_true", help="Verify login startup and observe an actual shell notification")
    parser.add_argument("--menu-only", action="store_true", help="Repeat only the physical Explorer menu observations")
    a = parser.parse_args()
    large_album = a.large_folder_deletion or a.large_album_unassign
    album_fixtures = large_album or a.mixed_mode_deletion
    watch_cycle = album_fixtures or a.duplicate_names or a.duplicate_album_titles
    selection = [a.revision, a.worker, a.worker_sha256]
    if (a.preflight and any([*selection, a.gui, a.gui_sha256]) or
            not a.preflight and (not all(selection) or not re.fullmatch("[0-9a-f]{40}", a.revision))
            or bool(a.gui) != bool(a.gui_sha256) or (a.tray or a.live_apply or a.file_error or a.folder_default or a.filter_entry or a.source_album) and not a.gui
            or a.system_proxy and (a.direct_proxy or a.preflight) or a.desktop_only and not a.gui
            or a.connection_tools and not a.live_apply or a.native_worker and (a.preflight or a.desktop_only)
            or a.desktop_services and not a.tray or a.menu_only and not (a.tray and a.desktop_only)
            or (a.mixed_mode_deletion or a.duplicate_names or a.duplicate_album_titles) and a.preflight
            or (a.unicode_filters or a.overlapping_uploads) and a.preflight
            or a.overlap_history_worker and a.overlapping_uploads != "fixed"
            or (a.large_folder_moves or large_album or a.watch_timing or a.inspect_legacy or a.download_retry)
            and (a.preflight or a.desktop_only)):
        parser.error("Choose preflight or supply a worker revision, archive and digest; the GUI archive/digest are optional")
    a.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=a.output, prefix="disc-") as temporary:
        disc = Path(temporary)
        record = {"mode": "preflight" if a.preflight else "prototype", "files": {}, "directProxy": a.direct_proxy,
                  "flatOnly": a.flat_only, "tray": a.tray, "systemProxy": a.system_proxy, "fileMoves": a.file_moves,
                  "desktopOnly": a.desktop_only, "fileError": a.file_error, "settingsRaces": a.settings_races, "desktopServices": a.desktop_services,
                  "downloadOrder": a.download_order, "liveApply": a.live_apply,
                  "downloadRetry": a.download_retry,
                  "connectionTools": a.connection_tools, "nativeWorker": a.native_worker,
                  "largeFolderMoves": a.large_folder_moves, "menuOnly": a.menu_only,
                  "largeFolderDeletion": a.large_folder_deletion,
                  "largeAlbumUnassign": a.large_album_unassign,
                  "mixedModeDeletion": a.mixed_mode_deletion,
                  "duplicateNames": a.duplicate_names,
                  "duplicateAlbumTitles": a.duplicate_album_titles,
                  "unicodeFilters": a.unicode_filters, "folderDefault": a.folder_default, "filterEntry": a.filter_entry,
                  "overlappingUploads": a.overlapping_uploads, "sourceAlbum": a.source_album,
                  "watchTiming": a.watch_timing, "inspectLegacy": a.inspect_legacy}
        if not a.preflight:
            pairs = [(a.worker, a.worker_sha256, False)]
            if a.gui:
                pairs.append((a.gui, a.gui_sha256, True))
            for archive, checksum, gui in pairs:
                name, expected = extract(archive, checksum, a.revision, disc, gui)
                record["files"][name] = expected
            record.update(revision=a.revision, workerArchive=a.worker_sha256, guiArchive=a.gui_sha256)
        if a.overlap_history_worker:
            previous = disc / "previous"
            previous.mkdir()
            name, expected = extract(a.overlap_history_worker, PRIOR_OVERLAP_ARCHIVE, PRIOR_OVERLAP_REVISION, previous, False)
            record["files"]["previous/" + name] = expected
            record["overlapHistoryRevision"] = PRIOR_OVERLAP_REVISION
        for script in ["worker_flow.py", "sync_flow.py", "windows_guest.py",
                       *(["windows_tray.py"] if a.tray else []),
                       *(["windows_editor.py"] if a.tray or a.live_apply or a.file_error or a.folder_default or a.filter_entry or a.source_album or a.gui and (watch_cycle or a.overlapping_uploads) else []),
                       *(["windows_file_error.py"] if a.file_error else []),
                       *(["windows_folder_default.py", "windows_folder_default.ps1"] if a.folder_default else []),
                       *(["windows_filter_entry.py", "windows_filter_entry.ps1"] if a.filter_entry else []),
                       *(["overlapping_uploads.py"] if a.overlapping_uploads or a.source_album else []),
                       *(["windows_source_album.py", "windows_source_album.ps1"] if a.source_album else []),
                       *(["windows_overlapping_uploads.py"] if a.gui and a.overlapping_uploads else []),
                       *(["overlapping_upload_history.py"] if a.overlap_history_worker else []),
                       *(["unicode_filters.py"] if a.unicode_filters else []),
                       *(["windows_live_apply.py", "windows_live_apply.ps1"] if a.live_apply else []),
                       *(["file_moves.py"] if a.file_moves else []), *(["settings_races.py"] if a.settings_races else []),
                       *(["download_order.py"] if a.download_order or a.download_retry or a.duplicate_names or a.duplicate_album_titles else []),
                       *(["download_retry.py"] if a.download_retry else []),
                       *(["duplicate_names.py"] if a.duplicate_names or a.duplicate_album_titles else []),
                       *(["windows_duplicate_names.py"] if a.duplicate_names else []),
                       *(["duplicate_album_titles.py"] if a.duplicate_album_titles else []),
                       *(["album_title_ownership.py"] if a.duplicate_album_titles == "isolate" else []),
                       *(["windows_album_titles.py"] if a.duplicate_album_titles and a.gui else []),
                       *(["duplicate_names_membership.py"] if a.duplicate_names == "select" else []),
                       *(["overlap_delete.py"] if a.download_order or a.native_worker or a.large_album_unassign else []),
                       *(["album_unassign.py"] if a.native_worker or a.large_album_unassign else []),
                       *(["large_album_unassign.py"] if a.large_album_unassign else []),
                       *(["mixed_mode_delete.py"] if a.mixed_mode_deletion else []),
                       *(["windows_mixed_mode.py"] if a.gui and a.mixed_mode_deletion else []),
                       *(["large_folder_deletion.py"] if album_fixtures else []),
                       *(["windows_delete_name.py"] if large_album else []),
                       *(["large_folder_moves.py"] if a.large_folder_moves or album_fixtures else []),
                       *(["upload_new_stop.py"] if a.large_folder_moves or album_fixtures or a.watch_timing or
                         a.duplicate_names == "select" or a.duplicate_album_titles == "isolate" else []),
                       *(["native_watch.py"] if a.native_worker or a.watch_timing else []),
                       *(["connection_status.py", "operation_progress.py"] if a.native_worker else []),
                       *(["remote_poll.py", "upload_new_final_inventory.py"] if a.watch_timing else []),
                       *(["inspect_legacy.py"] if a.inspect_legacy else [])]:
            shutil.copyfile(HERE / script, disc / script)
            record["files"][script] = digest(disc / script)
        if a.unicode_filters:
            relative = "dotnet/filter-profile.yaml"
            target = disc / relative
            target.parent.mkdir()
            # The shipping Windows MSI writes this file with CRLF.
            target.write_bytes((HERE / relative).read_text(encoding="utf-8").replace("\n", "\r\n").encode())
            expected = "6711ca3b5e976b29765cd688bd89db28c65621b90cd224611c5fe28423d240c1"
            if digest(target) != expected:
                raise ValueError("The filter fixture differs from the Windows 3.0.4 YAML writer")
            record["files"][relative] = expected
        if a.gui and (watch_cycle or a.file_error or a.folder_default or a.filter_entry or a.source_album or a.overlapping_uploads):
            helpers = [HERE / "shipping-handover/windows/launch_controls.ps1"]
            if watch_cycle:
                helpers.append(HERE / "windows_watch_cycle.ps1")
            if large_album:
                helpers.append(HERE / "windows_large_deletion.py")
            for helper in helpers:
                shutil.copyfile(helper, disc / helper.name)
                record["files"][helper.name] = digest(disc / helper.name)
        if a.direct_proxy or a.system_proxy:
            for script in ["windows_system_fixture.py", "verify.py"]:
                shutil.copyfile(HERE.parent / "realtime" / script, disc / script)
                record["files"][script] = digest(disc / script)
        (disc / "inputs.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        (disc / "run.ps1").write_text(BOOTSTRAP, encoding="ascii")
        (disc / "run.cmd").write_bytes(b'@powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0run.ps1"\r\n')
        path = a.output / "inputs.iso"
        subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-iso-level", "3", "-J", "-R",
                        "-V", "IFWPROTOTYPE", "-o", path.resolve(), disc], check=True)
    record["dvdSha256"] = digest(path)
    (a.output / "inputs.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
