"""Recompute the local x64 WPF comparison from the original guest and native compiler archives."""
import argparse
from functools import cache
from hashlib import file_digest, sha256
import json
import math
from pathlib import Path, PurePosixPath
import re
import runpy
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
QA, ROOT = HERE.parent, HERE.parents[2]
TARGET = "x86_64-pc-windows-msvc"


@cache
def modules():
    guest = runpy.run_path(str(HERE / "performance_guest.py"))
    recorder, _, frames, _, _, _, console = guest["load_recorder"]()
    import metrics
    import scan
    return recorder, frames, metrics, scan, console


def equal(label, actual, expected):
    if actual != expected:
        raise ValueError("Different " + label)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


class GuestFiles:
    def __init__(self, archive):
        self.archive = archive
        self.members = {}
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            path = PurePosixPath(name)
            if (path.is_absolute() or ".." in path.parts or path.as_posix() != name
                    or ":" in name or name in self.members):
                raise ValueError("Ambiguous guest ZIP member")
            self.members[name] = info

    def data(self, name):
        return self.archive.read(self.members[name])

    def json(self, name):
        return json.loads(self.data(name))

    def text(self, name):
        return self.data(name).decode("utf8").replace("\r\n", "\n")

    def sha(self, name):
        with self.archive.open(self.members[name]) as stream:
            return file_digest(stream, "sha256").hexdigest()


def original_revision(value):
    if not re.fullmatch(r"[0-9a-f]{40}", value) or subprocess.run(
            ["git", "merge-base", "--is-ancestor", value, "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL).returncode:
        raise ValueError("Expected a complete original commit in this checkout's history")


def check_workload(facts):
    probe = facts["etw"]["files"]
    enabled = probe["admitted"] is True and probe["freeBytes"] >= 4 * 1024**3
    equal("file ETW admission and space", probe["scanEnabled"], enabled)
    if enabled:
        _, _, _, scan, _ = modules()
        names = sha256()
        for d in range(scan.DIRECTORIES):
            for f in range(scan.PER_DIRECTORY):
                names.update(f"d{d:04d}/f{f:04d}.jpg\n".encode("ascii"))
        expected = dict(directories=scan.DIRECTORIES, files=scan.DIRECTORIES * scan.PER_DIRECTORY,
                        fileBytes=0, orderedPathsSha256=names.hexdigest())
    else:
        expected = dict(directories=0, files=0, fileBytes=0, scanPrepared=False)
    equal("original synthetic corpus", facts["workload"], expected)


def historical_inputs(args, observer, files):
    # Both hashes are checked before importing any code from the original recording checkout.
    for path, expected in ((args.desktop, args.desktop_sha256), (args.tray, args.tray_sha256)):
        equal("original compiler ZIP SHA-256", digest(path), expected)
    original_revision(args.head)
    original_revision(observer)
    if args.observer is not None:
        equal("requested observer commit", observer, args.observer)
    subprocess.run(["git", "merge-base", "--is-ancestor", args.head, observer], cwd=ROOT, check=True)
    with TemporaryDirectory() as temp:
        checkout = Path(temp) / "original"
        subprocess.run(["git", "clone", "--quiet", "--local", "--shared", "--no-checkout", str(ROOT), checkout], check=True)
        subprocess.run(["git", "-C", checkout, "sparse-checkout", "set", "tools/rust-qa", "rust"], check=True)
        subprocess.run(["git", "-C", checkout, "-c", "core.autocrlf=false", "checkout", "--quiet", "--detach", observer], check=True)
        proof = json.loads(subprocess.check_output([sys.executable, "-IB", Path(__file__).resolve(), "_original",
            checkout, args.desktop.resolve(), args.desktop_sha256, args.tray.resolve(), args.tray_sha256, args.head, observer]))
    equal("observer source set", set(files), set(proof["observerFiles"]))
    for name in files:
        if files[name] not in proof["observerFiles"][name]:
            raise ValueError("Observer source differs from its original Git revision: " + name)
    return proof


def verify_original(checkout, desktop, desktop_sha, tray, tray_sha, head, observer):
    checkout = Path(checkout)
    original_revision(observer)
    original_revision(head)
    equal("historical observer HEAD", subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout,
          text=True).strip(), observer)
    equal("clean historical verifier", subprocess.check_output(["git", "status", "--porcelain"], cwd=checkout), b"")
    for path, expected in ((desktop, desktop_sha), (tray, tray_sha)):
        equal("historical verifier input ZIP", digest(Path(path)), expected)
    guest = runpy.run_path(str(checkout / "tools/rust-qa/windows-local/performance_guest.py"))
    _, _, _, archives, *_ = guest["load_recorder"]()
    with TemporaryDirectory() as temp:
        gui, worker, images, compiler = archives.select_pair(Path(tray), tray_sha, head, Path(temp), Path(desktop),
                                                            desktop_sha, archived_scan_observer=True)
        if images != {"gui": digest(gui), "worker": digest(worker)}:
            raise ValueError("Original compiler image digests differ")
        painter = json.loads((gui.parent / "build.json").read_bytes())["painter"]
        lifetime = painter.get("windowLifetime", "teardown")
        equal("authenticated painter window lifetime", compiler.get("windowLifetime", "teardown"), lifetime)
    # The Windows checkout may have expanded the recorded text files to CRLF.
    hashes = {}
    for name in guest["observer_sources"](observer):
        data = subprocess.check_output(["git", "cat-file", "blob", observer + ":" + name], cwd=checkout)
        hashes[name] = [sha256(data).hexdigest(), sha256(data.replace(b"\n", b"\r\n")).hexdigest()]
    return dict(compiler=compiler, images=images, observerFiles=hashes, lifetime=lifetime,
                rawTiming=b'result["windowTiming"]' in (checkout / "tools/rust-qa/windows-performance/run.py").read_bytes(),
                originalInputs=guest["observer_receipt"](history=True))


def timing(row, subject, lifetime, frequency, has_raw_timing):
    _, _, metrics, _, _ = modules()
    witness = row.get("ordinaryFrames") if subject == "rust" else None
    raw = row.get("windowTiming")
    if has_raw_timing and "startup_ms" in row["metrics"] and raw is None:
        raise ValueError("Missing native startup and visibility receipt")
    result, limits = {}, []
    if raw is not None:
        equal("native response clock", raw["frequency"], frequency)
        proc = row["controls"]["wholeProcessTree"][str(raw["pid"])]
        equal("GUI creation time", raw["creation100ns"], proc["creation100ns"])
        equal("GUI image", proc["image"].lower(), "immichfolderwatch.exe" if subject == "wpf" else "native-gui-assessment.exe")
        if witness:
            equal("initial HWND", raw["initialHwnd"], witness["initial"]["hwnd"])
            equal("startup clock", raw["startupQpc"], witness["startupQpc"])
            equal("initial GUI", raw["pid"], witness["pid"])
            equal("visibility witnesses", raw["requests"], [{k: q[k] for k in ("action", "issuedQpc", "responseQpc")} |
                  {"hwnd": q["root"]["hwnd"]} for q in witness["requests"]])
        requests = raw["requests"]
        opened = raw["initialHwnd"]
        previous = raw["startupQpc"][1]
        if not 0 < raw["startupQpc"][0] < previous or opened <= 0:
            raise ValueError("Invalid initial visible HWND timeline")
        for i, q in enumerate(requests):
            if (q["action"] != ("close", "reopen")[i % 2] or not previous < q["issuedQpc"] <= q["responseQpc"]
                    or q["hwnd"] <= 0 or (i % 2 == 0 and q["hwnd"] != opened)
                    or (subject == "rust" and lifetime == "retained" and q["hwnd"] != raw["initialHwnd"])):
                raise ValueError("Invalid native visibility request")
            previous, opened = q["responseQpc"], q["hwnd"]
    elif witness:
        raw = witness
        requests = witness["requests"]
    else:
        requests = None
    if "startup_ms" in row["metrics"]:
        if raw:
            a, b = raw["startupQpc"]
            result["startup_ms"] = (b-a)*1000/frequency
        else:
            result["startup_ms"] = row["metrics"]["startup_ms"]
            limits.append("Historical WPF startup retained the native elapsed value without its raw QPC endpoints.")
    if "idleVisibilityMs" in row:
        if requests is not None:
            equal("complete visibility request count", len(requests), 4 + 2*metrics.SWITCHES)
            if clock := row.get("presentationTiming"):
                controls, spans = clock["controls"], clock["spans"]
                if (len(controls) != 2 or any(lo != requests[i]["issuedQpc"] or hi <= requests[i]["responseQpc"]
                        for (lo,hi), i in zip(controls, (1,3)))
                        or not controls[0][1] <= spans["visible"][0] < spans["visible"][1] <= requests[2]["issuedQpc"]
                        or not requests[2]["responseQpc"] <= spans["hidden"][0] < spans["hidden"][1] <= controls[1][0]
                        or controls[1][1] > requests[4]["issuedQpc"]):
                    raise ValueError("Incomplete original calibration, visible or hidden intervals")
        else:
            limits.append("Historical WPF close and reopen retained per-request durations without their QPC endpoints.")
        for action in ("close", "reopen"):
            values = row["idleVisibilityMs"][action]
            if len(values) != metrics.SWITCHES or any(not math.isfinite(v) or v < 0 for v in values):
                raise ValueError("Invalid visibility durations")
            if requests is not None:
                equal("original HWND response durations", values,
                      [(q["responseQpc"]-q["issuedQpc"])*1000/frequency for q in requests[4:] if q["action"] == action])
            result["idle_"+action+"_p95_ms"] = metrics.p95(values)
    return result, limits


def scan_result(files, name, row, subject, frequency, lifetime):
    _, frames, metrics, reader, _ = modules()
    q = files.json(name+"-scan-requests.json")
    for k in ("guiPid", "inventoryPid"):
        equal("scan "+k, q[k], row[k])
    equal("scan frequency", q["frequency"], frequency)
    equal("all native scan requests", row["allRequests"], q["requests"])
    if ((q["guiPid"] == q["inventoryPid"]) != (subject == "wpf") or row["unchangedWorker"] is not True
            or row["inventoryCreation100ns"] <= 0 or row["completedPasses"] != 2
            or min(row["rootWindowEvents"][k] for k in ("show", "hide")) < reader.MIN_RESPONSES
            or row["decodedEtlBytes"] <= 0 or not re.fullmatch("[0-9a-f]{64}", row["decodedEtlSha256"])):
        raise ValueError("Incomplete native scan process, worker, window or ETL observations")
    for i, request in enumerate(q["requests"]):
        if (request["action"] != ("close", "reopen")[i % 2] or
                (subject == "rust" and lifetime == "retained" and request["hwnd"] != q["requests"][0]["hwnd"])):
            raise ValueError("Unexpected scanning window transition or replacement")
    file_trace = files.text(name+"-scan-files.log")
    observed = reader.coverage(file_trace, q["requests"], q["firstCompleteQpc"],
                               q["secondCompleteQpc"], frequency, q["inventoryPid"], subject)
    for k, v in observed.items():
        equal("PID-bound ETW scan "+k, row[k], v)
    check_termination(row, subject)
    log = files.text(name+"-scan.log")
    detail = dict(passes=observed["passes"], eligibleResponses=len(observed["eligibleResponses"]),
                  etlBytes=row["decodedEtlBytes"], etlSha256=row["decodedEtlSha256"])
    if subject == "rust":
        equal("scan inventory worker", re.findall(r"^INVENTORY_WORKER pid=(\d+)$", log, re.M), [str(q["inventoryPid"])])
        if reader.completion_count(log, subject, None) != 2:
            raise ValueError("Incomplete native Rust reconciliations")
        delivery = runpy.run_path(str(HERE / "performance_scan_frames.py"))["scan_delivery"]
        detail["meshDelivery"] = delivery(log, file_trace, q, observed["eligibleResponses"], lifetime, frames, metrics)
    else:
        # The native recorder polls the file logger. The archive also preserves these two
        # messages in WPF's original console format, where the event ID follows the category.
        paths = re.findall(r" ImmichFolderWatch\.Core\.Services\.FolderWatchWorker\[0\] "
                           r"Persistent reconciliation for uploadNew queued 0 changed file\(s\) from (.+)\.$", log, re.M)
        if (len(paths) < 2 or len(set(paths)) != 1 or "Initial scan failed for source" in log
                or not re.search(r"\\ifw-rw02-[0-9a-f]{32}\\files$", paths[0])):
            raise ValueError("Missing the two original WPF inventory completions")
    rates = {"scan_"+action+"_p95_ms": metrics.p95([(r["responseQpc"]-r["issuedQpc"])*1000/frequency
              for r in observed["eligibleResponses"] if r["action"] == action]) for action in ("close", "reopen")}
    equal("scan responses", rates, row["metrics"])
    return rates, detail


def check_termination(row, subject):
    expected = (
        {"method": "control-Q", "exitCode": 0}
        if subject == "rust" else
        {"method": "owned process terminated after sampling", "exitCode": 1}
    )
    equal("native process termination", row["termination"], expected)


def trial(files, subject, number, row, frequency, proof, etw):
    rec, frames, metrics, _, _ = modules()
    name = f"observations/{subject}-{number}"
    lifetime = proof["lifetime"]
    actual, limits = timing(row, subject, lifetime, frequency, proof["rawTiming"])
    observations = {}
    if "presentationTiming" in row:
        clock = row["presentationTiming"]
        equal("presentation frequency", clock["frequency"], frequency)
        equal("original present stream", files.sha(name+"-presents.log"), row["presentLogSha256"])
        trace = files.text(name+"-presents.log")
        equal("decoded present trace", trace, row["presentTrace"])
        if subject == "wpf":
            rates, detail = rec.present_counts(trace, clock["spans"], clock["controls"], frequency)
        else:
            window = row["ordinaryFrames"]
            expected_visibility = lifetime == "retained" and "observerPid" in proof
            equal("original direct HWND calibration", "visibilityControls" in window, expected_visibility)
            if expected_visibility:
                for sample in window["visibilityControls"]:
                    equal("calibration process", sample["observerPid"], proof["observerPid"])
            for k in ("frequency", "controls", "spans"):
                equal("ordinary painter timing", clock[k], window[k])
            try:
                rates, detail = frames.idle_counts(files.text(name+".log"), window, trace, lifetime=lifetime)
            except ValueError as error:
                rates, detail = {}, {"error": str(error)}
                limits.append(str(error))
            else:
                observations["painter"] = dict(generations=len(detail["generations"]), controls=detail["reopenControls"],
                    gdiCalls=detail["idleGdiCalls"], positiveGdi=detail["idlePositiveTransfers"], etw=detail["etwComplete"])
        equal("original presentation observations", detail, row["presentation"])
        actual.update(rates)
        equal("ordinary visibility cycles", row["controls"]["successfulVisibilityCycles"], metrics.SWITCHES)
        images = {"immichfolderwatch.exe"} if subject == "wpf" else {"native-gui-assessment.exe", "ifw-performance-worker.exe"}
        ledger = row["controls"]["wholeProcessTree"]
        required = {pid for pid, proc in ledger.items() if proc["image"].lower() in images}
        if (len(required) != len(images) or {ledger[pid]["image"].lower() for pid in required} != images
                or any(ledger[pid]["creation100ns"] <= 0 for pid in required)):
            raise ValueError("Missing native idle process identities")
        for state in ("visible", "hidden"):
            sample = row["idleSamples"][state]
            jobs = sample["jobSamples"]
            spans = clock["spans"][state]
            dt = (spans[1]-spans[0])/frequency
            if dt < metrics.IDLE_SECONDS or len(jobs) < 2:
                raise ValueError("Incomplete native idle interval")
            equal("idle seconds", sample["seconds"], dt)
            working = []
            for i, job in enumerate(jobs):
                members = job["workingSetBytes"]
                if (not required <= members.keys() <= ledger.keys() or job["totalProcesses"] < len(members)
                        or min(members.values()) <= 0 or job["membershipAttempts"] < 1
                        or (i and job["cpu100ns"] < jobs[i-1]["cpu100ns"])):
                    raise ValueError("Invalid per-process idle samples")
                if i:
                    working.append(sum(members.values())/1048576)
            equal("original working-set samples", working, sample["samples"])
            actual[state+"_working_set_mib"] = median(working)
            actual[state+"_cpu_one_core_pct"] = (jobs[-1]["cpu100ns"]/1e7-jobs[0]["cpu100ns"]/1e7)*100/dt
            for metric in ("working_set_mib", "cpu_one_core_pct"):
                equal("idle "+metric, actual[state+"_"+metric], sample[metric])
        check_termination(row, subject)
        if subject == "wpf":
            equal("shipping watcher", row["controls"]["realWpfWatcher"], True)
    if "idleError" in row:
        limits.append(row["idleError"])
    scan = row["scan"]
    if "metrics" in scan:
        if not etw["files"]["scanEnabled"]:
            raise ValueError("File coverage claimed without native ETW admission")
        rates, observations["scan"] = scan_result(files, name, scan, subject, frequency, lifetime)
        actual.update(rates)
    elif "error" in scan:
        limits.append(scan["error"])
    else:
        equal("unavailable file trace", scan["reason"], etw["files"]["skipReason"])
        limits.append(scan["reason"])
    equal("usable metrics", actual, row["metrics"])
    return {"metrics": actual}, observations, limits


def replay(args):
    equal("original guest ZIP SHA-256", digest(args.guest), args.guest_sha256)
    _, _, metrics, _, console = modules()
    with ZipFile(args.guest) as archive:
        files = GuestFiles(archive)
        report = files.json("observations/result.json")
        facts = files.json("observations/inputs.json")
        host = files.json("host.json")
        installed = files.json("installed.json")
        observer = facts["observerRevision"]
        proof = historical_inputs(args, observer, facts["observerFiles"])
        for k in ("compiler", "images", "originalInputs"):
            equal("authenticated "+k, facts[k], proof[k])
        for k in ("observerRevision", "compilerRevision", "host"):
            equal("measurement "+k, report[k], facts[k])
        equal("compiler revision", report["compilerRevision"], args.head)
        equal("recorder revision", host["observer"], observer)
        equal("guest compiler", host["source"], args.head)
        equal("native target", report["target"], TARGET)
        if (facts["host"]["user"].casefold() != r"ifw-qa25\ifw-test" or facts["host"]["vm"] is not True
                or host["admin"] is not False or host["principal"].casefold() != facts["host"]["user"].casefold()
                or not console(report["console"], "Default") or not console(report["returnedDesktop"], "Default")
                or report["console"]["session"] != host["session"] or report["returnedDesktop"]["session"] != host["session"]
                or report["cleanupConfirmed"] is not True):
            raise ValueError("Expected both subjects on the same standard-user QA console through cleanup")
        equal("registered WPF package", facts["installedProduct"],
              dict(DisplayName="Immich Folder Watch", DisplayVersion="3.0.4", WindowsInstaller=1))
        equal("installed MSI", installed["packageSha256"].lower(), proof["originalInputs"]["msiSha256"])
        equal("installed native WPF image", installed["exeSha256"].lower(), proof["originalInputs"]["installedExeSha256"])
        equal("original installed image", host["installed"].lower(), installed["exeSha256"].lower())
        equal("installed application path", installed["exePath"], facts["installedPath"])
        equal("original WPF path", facts["installedPath"], r"C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe")
        equal("successful WPF install", installed["installExit"], 0)
        equal("original install log", files.sha("install.log"), installed["installLogSha256"].lower())
        etw = files.json("observations/etw-admission.json")
        equal("ETW probe", facts["etw"], etw)
        if "tools/rust-qa/windows-performance/calibration_visibility.py" in proof["observerFiles"]:
            proof["observerPid"] = facts["host"]["observerPid"]
            if etw["present"]["admitted"]:
                equal("calibration observer admission", etw["present"]["output"].splitlines(),
                      ["READY", f"QPC {proof['observerPid']} {report['qpcFrequency']}", "COMPLETE"])
        check_workload(facts)
        budget = files.json("observations/reference-budget.json")
        equal("original frozen budget", files.sha("observations/reference-budget.json"), report["budgetSha256"])
        equal("original measurement inputs", files.sha("observations/inputs.json"), budget["sourceInputsSha256"])
        equal("WPF trials bound before starting candidate", sha256(json.dumps(report["trials"]["wpf"],
              sort_keys=True).encode()).hexdigest(), budget["rawTrialsSha256"])
        equal("reference parameters", [budget[k] for k in ("trials","idleSeconds","settleSeconds")],
              [metrics.TRIALS, metrics.IDLE_SECONDS, metrics.SETTLE_SECONDS])
        frozen = files.members["observations/reference-budget.json"].date_time
        if any(info.date_time > frozen for n,info in files.members.items() if n.startswith("observations/wpf-")) or any(
                info.date_time < frozen for n,info in files.members.items() if n.startswith("observations/rust-")):
            raise ValueError("The original ZIP modification times do not place the WPF budget between the two subjects")
        summaries, details = {}, {}
        for subject in ("wpf", "rust"):
            rows = report["trials"][subject]
            equal("native trial count", len(rows), metrics.TRIALS)
            values = []
            for n, row in enumerate(rows, 1):
                data, obs, limitations = trial(files, subject, n, row, report["qpcFrequency"], proof, etw)
                values.append(data)
                details[f"{subject}-{n}"] = {"observations": obs, "limitations": limitations}
            summaries[subject] = metrics.summarize(values)
        limits = metrics.budgets(summaries["wpf"])
        equal("reconstructed WPF medians", summaries["wpf"], budget["reference"])
        equal("reconstructed sealed limits", limits, budget["maximums"])
        compared = metrics.comparison(limits, summaries["rust"])
        equal("all eleven paired decisions", compared, report["comparison"])
        for flag, value in (("missing", None), ("overBudget", False)):
            equal(flag, sorted(report[flag]), sorted(k for k,v in compared.items() if v["passed"] is value))
        status = "over-budget" if report["overBudget"] else "partial" if report["missing"] else "within-limits"
        equal("recorded disposition", report["status"], status)
        equal("guest recorder exit", host["exit"], 0 if status == "within-limits" else 1)
        return dict(status=status, compiler=args.head, observer=observer, windowLifetime=proof["lifetime"],
                    guestSha256=args.guest_sha256, desktopSha256=args.desktop_sha256, traySha256=args.tray_sha256,
                    referenceBudgetSha256=report["budgetSha256"], comparison=compared, trials=details,
                    memberSha256={n:files.sha(n) for n in sorted(files.members)})


def main():
    if sys.argv[1:2] == ["_original"]:
        print(json.dumps(verify_original(*sys.argv[2:])))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("guest", "desktop", "tray"):
        parser.add_argument("--"+key, type=Path, required=True)
        parser.add_argument("--"+key+"-sha256", required=True)
    parser.add_argument("--head", required=True, help="full compiler Git revision")
    parser.add_argument("--observer", help="expected full guest observer Git revision")
    parser.add_argument("--output", type=Path)
    result = replay(args := parser.parse_args())
    encoded = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf8")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
