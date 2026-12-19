"""Observe the ordinary GUI's first Shell menu and editor under the isolated Windows x64 test account."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import replay

QA, ROOT = replay.QA, replay.ROOT
sys.path.insert(0, str(QA / "windows-local"))
import window_quit_guest
from replay import check_editor, check_reference, local_tray, tray_menu

launcher = tray_menu.launcher
sha = local_tray.file_sha


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def net_reference(dotnet, reference, env, case, output):
    with output.open("xb") as stdout, output.with_suffix(".stderr").open("xb") as stderr:
        subprocess.run([dotnet, reference / "LanguageReference.dll", case], cwd=output.parent, env=env,
                       stdout=stdout, stderr=stderr, check=True, timeout=25)
    return replay.read(output)


@contextmanager
def owned_product(api, local, result):
    """Own a new directory only on the dedicated account, removing just our individually verified files."""
    expected = Path(r"C:\Users\ifw-test\AppData\Local")
    if local != expected or local.resolve(strict=True) != expected:
        raise ValueError("The dedicated VM account's LocalAppData path differs")
    product = local / "Immich Folder Watch"
    result["profileRemoved"] = False
    with launcher.recorder.pin_path(api, local, True):
        product.mkdir()  # An existing shipping profile, including an empty directory, ends the trial.
        identity = product.stat()
        try:
            with launcher.recorder.pin_path(api, product, True):
                yield product
        finally:
            if not os.path.samestat(identity, product.stat()):
                raise ValueError("The original synthetic account directory was replaced")
            product.rmdir()  # Never recursively clean the account profile.
            result["profileRemoved"] = not os.path.lexists(product)


@contextmanager
def known_preference(product, case, folder, row, key):
    config = product / "config.yaml"
    if os.path.lexists(config):
        raise FileExistsError("The new language fixture is no longer empty")
    proof = row[key] = {"path": str(config)}
    saved = None
    if case != "auto":
        data = replay.preference(case)
        with config.open("xb") as stream:
            stream.write(data)
        saved = config.stat()
        (folder / (key + ".yaml")).write_bytes(config.read_bytes())
    proof["before"] = None if saved is None else sha(config)
    try:
        yield
    finally:
        if saved is None:
            if os.path.lexists(config):
                raise ValueError("An unexpected settings file appeared in the empty-profile case")
            proof["after"] = None
        else:
            if not os.path.samestat(saved, config.stat()) or config.read_bytes() != data:
                raise ValueError("The original synthetic language document changed")
            proof["after"] = sha(config)
            config.unlink()


def observe_case(case, args, api, desk, gui, images, product, folder, system):
    folder.mkdir()
    row = {"caseProfile": {}}
    with launcher.staged_profile(row["caseProfile"], api, gui, images, local_temp=Path(tempfile.gettempdir())) as (exe, trial, env):
        env.pop("IFW_QA_LANGUAGE_PROFILE", None)
        env.update(IFW_QA_WINDOWS_TRAY="1", IFW_QA_MSAA_ICON="1")
        staged = Path(env["LOCALAPPDATA"])
        isolated = staged / "Immich Folder Watch"
        isolated.mkdir()
        row["inventoryLocal"] = str(staged)
        code = replay.case_preference(case, system)
        if case == "redirected":
            selected, alternate = isolated, product
        else:
            # Preserve the normal user's folder resolution for both the .NET process and the GUI.
            # The isolated worker keeps its explicit synthetic inventory config, token and loopback peer.
            env.update(USERPROFILE=os.environ["USERPROFILE"], LOCALAPPDATA=os.environ["LOCALAPPDATA"])
            selected, alternate = product, isolated
        reference = net_reference(args.dotnet, args.reference, env, code, folder / "dotnet.json")
        language = check_reference(reference, code, selected.parent)
        others = "de" if language == "en" else "en"

        def first_editor(pid, hwnd):
            ps = Path(launcher.system_console_path(api.kernel)).parent / "WindowsPowerShell/v1.0/powershell.exe"
            path = folder / "editor.json"
            with path.open("xb") as stdout, (folder / "editor.stderr").open("xb") as stderr:
                subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Sta", "-ExecutionPolicy", "Bypass",
                                "-File", HERE / "editor.ps1", "-SubjectPid", str(pid), "-Window", str(hwnd)],
                               cwd=trial, env=env, stdout=stdout, stderr=stderr, check=True, timeout=25)
            check_editor(replay.read(path), pid, hwnd, language)

        try:
            with (known_preference(selected, code, folder, row, "selected"),
                  known_preference(alternate, others, folder, row, "alternate")):
                tray_menu.select_actions(api, desk, exe, trial, env, folder, row, first_editor=first_editor)
        finally:
            write(folder / "menu.json", row)
    write(folder / "menu.json", row)  # Include confirmed removal of the staged GUI and worker.


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for option in ("archive", "dotnet", "reference", "output"):
        p.add_argument("--" + option, required=True, type=Path)
    p.add_argument("--archive-sha256", required=True)
    p.add_argument("--desktop", type=Path, help="original ordinary x64 desktop compiler ZIP")
    p.add_argument("--desktop-sha256")
    p.add_argument("--head", required=True)
    args = p.parse_args()
    if os.name != "nt":
        p.error("Select the disposable Windows x64 Explorer console")
    api, desk = launcher.recorder.Win32(), launcher.Desktop()
    identity = window_quit_guest.host_identity(launcher, desk, "Default")
    if args.dotnet.name.casefold() != "dotnet.exe" or sha(args.dotnet) != replay.DOTNET:
        p.error("Select the pinned .NET 10.0.12 Windows x64 host")
    args.archive, args.dotnet, args.reference = [path.resolve(strict=True) for path in (args.archive, args.dotnet, args.reference)]
    if (args.desktop is None) != (args.desktop_sha256 is None):
        p.error("Supply --desktop and --desktop-sha256 together")
    if args.desktop is not None:
        args.desktop = args.desktop.resolve(strict=True)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = dict(status="failed", host=identity, desktop=desk.context(), head=args.head,
                  observerRevision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  archiveSha256=args.archive_sha256, dotnetSha256=sha(args.dotnet),
                  oracle=replay.verify_oracle(args.reference))
    try:
        if any(image.casefold() == "immichfolderwatch.exe" for _, image in api.processes().values()):
            raise ValueError("The shipping application must be closed on the disposable guest")
        verify = runpy.run_path(str(QA / "windows-services/service_sources.py"))["verify_checkout"]
        report["sources"] = verify(ROOT, [*replay.SOURCES, replay.PAIR_SOURCE], report["observerRevision"])
        with ZipFile(out / "observers.zip", "x", compression=ZIP_DEFLATED) as kit:
            for name in report["sources"]:
                kit.write(ROOT / name, name)
        with tempfile.TemporaryDirectory(prefix="ifw-shell-language-") as staging:
            gui, worker, images, receipts = window_quit_guest.select_pair(args.archive, args.archive_sha256, args.head,
                                                                          Path(staging), args.desktop, args.desktop_sha256)
            shutil.copyfile(worker, gui.with_name(worker.name))
            report.update(receipts, images=images)
            original = net_reference(args.dotnet, args.reference, os.environ.copy(), "auto", out / "account.json")
            check_reference(original, "auto")
            with owned_product(api, Path(original["knownFolder"]), report) as product:
                for case in replay.CASES:
                    observe_case(case, args, api, desk, gui, images, product, out / case, original["resolved"])
        report["status"] = "passed"
        report["evidence"] = {p.relative_to(out).as_posix(): sha(p) for p in out.rglob("*") if p.is_file()}
        write(out / "result.json", report)
        replay.verify(out, args.archive, args.archive_sha256, args.head, args.reference, args.desktop, args.desktop_sha256)
    except Exception as error:
        report.update(status="failed", error=str(error))
        raise
    finally:
        report["evidence"] = {p.relative_to(out).as_posix(): sha(p) for p in out.rglob("*") if p.is_file() and p != out / "result.json"}
        write(out / "result.json", report)


if __name__ == "__main__":
    main()
