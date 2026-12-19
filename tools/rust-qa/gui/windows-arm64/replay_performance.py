"""Replay native HWND clock pairs, idle presentations and file-qualified DXGI calls from a hosted ARM64 archive."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys
from zipfile import Path as ZipPath, ZipFile


QA = Path(__file__).resolve().parents[2]
HOSTED = "windows-performance/native-aarch64-pc-windows-msvc/"


def check(value, message):
    if not value:
        raise ValueError(message)


def replay(original, expected):
    with original.open("rb") as stream:
        check(hashlib.file_digest(stream, "sha256").hexdigest() == expected, "The Actions artifact digest differs")
    with ZipFile(original) as archive:
        names = archive.namelist()
        check(len(names) == len(set(names)) and archive.testzip() is None, "Duplicate or corrupt archive member")
        folder = ZipPath(archive, HOSTED)
        report = json.loads((folder / "result.json").read_bytes())
        inputs = json.loads((folder / "inputs.json").read_bytes())
        frequency = report["host"]["qpcFrequency"]
        check(inputs["rendererProfile"] == "ordinary-arm64-dx12" and inputs["windowLifetime"] == "retained"
              and report["host"]["observerMachine"] == [0xaa64, 0xaa64], "Expected the ordinary native ARM64 editor")
        gui = archive.read("windows-display-inputs/canonical/native-gui-assessment.exe")
        check(hashlib.sha256(gui).hexdigest() == inputs["guiBinarySha256"], "The native editor digest differs")
        performance = runpy.run_path(str(QA / "windows-local/performance_replay.py"))
        recorder, _, _, _, _ = performance["modules"]()
        sys.path.insert(0, str(QA / "windows-warm-window"))
        from dwm_transitions import visible_frames
        from frame_latency import replay_scan

        output = dict(revision=inputs["candidateRevision"], guiSha256=inputs["guiBinarySha256"],
                      archiveSha256=expected, trials={})
        for subject in ("wpf", "rust"):
            rows = report["trials"][subject]
            check(len(rows) == 3, "Expected three complete native trials of each subject")
            trials = output["trials"][subject] = []
            for index, row in enumerate(rows, 1):
                name = f"{subject}-{index}"
                window = row["windowTiming"]
                timings, limits = performance["timing"](row, subject, "retained", frequency, True)
                check(not limits and all(row["metrics"][k] == v for k, v in timings.items()), name + ": invalid HWND timing")
                clock = row["presentationTiming"]
                idle = (folder / (name + "-presents.log")).read_bytes()
                lines = idle.decode("ascii").splitlines()
                check(clock["frequency"] == frequency and lines[:2] == ["READY", f"QPC {window['pid']} {frequency}"]
                      and hashlib.sha256(idle).hexdigest() == row["presentLogSha256"], name + ": different idle ETW clock or log")
                rates, counts = recorder.present_counts(idle.decode("ascii"), clock["spans"], clock["controls"], frequency)
                check(counts == row["presentation"] and len(rates) == 2 and all(row["metrics"][k] == v for k, v in rates.items()),
                      name + ": invalid idle presentations")
                trial = dict(startupMs=timings["startup_ms"], hwnd=window["initialHwnd"], pid=window["pid"],
                             startupQpc=window["startupQpc"], responses=len(window["requests"]), idlePresent=counts)
                trials.append(trial)
                if subject == "rust":
                    replay_scan(folder, name, row)
                    scan = row["scan"]
                    requests = json.loads((folder / (name + "-scan-requests.json")).read_bytes())
                    files = (folder / (name + "-scan-files.log")).read_text(encoding="ascii")
                    graphics = (folder / (name + "-scan-presents.log")).read_text(encoding="ascii")
                    # PID and timestamps come from the kernel observer. Its records also identify the producing thread.
                    threads = {int(line.split()[2]) for line in graphics.splitlines() if line.startswith("DXGI ")}
                    check(len(threads) == 1 and scan["editor"]["pid"] == requests["guiPid"],
                          name + ": scan GUI or presentation thread differs")
                    root = dict(hwnd=scan["editor"]["hwnd"], pid=requests["guiPid"], tid=threads.pop())
                    seen = visible_frames(scan, requests, files, graphics, root)
                    trial.update(scanRoot=root, scanPresents=scan["presentation"]["successfulPresents"],
                                 presentP95Ms=scan["presentation"]["presentP95Ms"],
                                 fileQualifiedReopens=seen["eligibleReopens"],
                                 fileQualifiedReopensWithPresent=seen["eligibleReopensWithPresent"],
                                 visibleToPresentP95Ms=seen["visibleToFirstPresentP95Ms"])
        return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True, help="Original Actions artifact SHA-256")
    args = parser.parse_args()
    print(json.dumps(replay(args.archive, args.sha256), indent=2))
