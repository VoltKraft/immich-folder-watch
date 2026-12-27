"""Join original CPU/GDI returns to independently observed active-scan reopens."""
from bisect import bisect_left
from operator import itemgetter


def file_clock(file_trace, frequency):
    # coverage() has verified the original two per-PID sweeps and their sorted batches.
    batches = [line.split() for line in file_trace.splitlines() if line.startswith("B 0 ")]
    starts = [int(row[2]) for row in batches]
    ends = [int(row[3]) for row in batches]

    def near(tick):
        i = bisect_left(ends, tick)
        if i == len(ends) or tick < starts[0]:
            return False
        before = starts[i] if starts[i] <= tick else ends[i-1]
        return max(tick - before, ends[i] - tick) * 2 <= frequency

    return near


def renderer_root(lines, reader, pid, hwnd):
    first = next((line for line in lines if line.startswith("CPU_FRAME ")), None)
    root = dict(pid=pid, hwnd=hwnd)
    if first is not None:
        native = reader.CPU.fullmatch(first)
        if not native:
            raise ValueError("Malformed original CPU frame")
        root.update(tid=int(native[4]), width=int(native[9]), height=int(native[10]))
        if not all(value > 0 for value in root.values()):
            raise ValueError("Invalid reported scan painter identity or extent")
    return root


def scan_delivery(log, file_trace, meta, eligible, lifetime, frames, metrics):
    requests, pid, hz = meta["requests"], meta["guiPid"], meta["frequency"]
    if (not requests or any(q["action"] != ("close", "reopen")[i % 2]
            or (i > 0 and i % 2 == 0 and q["hwnd"] != requests[i-1]["hwnd"]) for i, q in enumerate(requests))):
        raise ValueError("The visible scan window differed from the next closing root")
    near = file_clock(file_trace, hz)
    if eligible != [q for q in requests if near(q["issuedQpc"]) and near(q["responseQpc"])]:
        raise ValueError("Different file activity around the original HWND requests")
    groups = frames.segments(log)
    reader = frames.measured_reader()
    opens = [requests[0], *requests[1::2]]
    observations = []
    if lifetime == "retained":
        reader.check_device_lifetime(log.splitlines())
        if len(groups) != 1 or any(q["hwnd"] != requests[0]["hwnd"] for q in requests):
            raise ValueError("Replaced retained scan window or device")
        if groups[0].count(frames.MODE) != 1 or groups[0].count(frames.ADAPTER) != 1:
            raise ValueError("Missing the retained WARP painter on the original scan device")
        root = renderer_root(groups[0], reader, pid, requests[0]["hwnd"])
        series, _ = reader.frames(log, root, hz)
        painted = [series.complete] * len(opens)
        observations.append(root)
    elif lifetime == "teardown":
        if len(groups) != len(opens):
            raise ValueError("Different numbers of observed scan windows and graphics generations")
        painted = []
        for i, (lines, q) in enumerate(zip(groups, opens, strict=True)):
            root = renderer_root(lines, reader, pid, q["hwnd"])
            transfers = frames.transfers(lines, i+1, root)
            close = requests[2*i] if 2*i < len(requests) else None
            if any((i and lo < q["issuedQpc"]) or (close and hi > close["responseQpc"])
                   for lo, hi, _, _ in transfers):
                raise ValueError("Scan transfer outside the original lifetime of its HWND")
            painted.append([(lo, hi) for lo, hi, mesh, _ in transfers if mesh])
            if transfers:
                observations.append(root)
    else:
        raise ValueError("Unknown ordinary window lifetime")

    eligible_opens = {q["issuedQpc"] for q in eligible if q["action"] == "reopen"}
    records = []
    for i, opened in enumerate(opens[1:], 1):
        issued, shown = opened["issuedQpc"], opened["responseQpc"]
        if issued not in eligible_opens or 2*i >= len(requests):
            continue
        close = requests[2*i]["issuedQpc"]
        stream = painted[i]
        begin = bisect_left(stream, issued, key=itemgetter(0))
        end = bisect_left(stream, close, key=itemgetter(0), lo=begin)
        visible = [(lo, hi) for lo, hi in stream[begin:end] if hi < close]
        qualified = [(lo, hi) for lo, hi in visible if near(lo) and near(hi)]
        first = visible[0] if visible and visible[0] in qualified else None
        after = next(((lo, hi) for lo, hi in visible if lo >= shown), None)
        records.append(dict(issuedQpc=issued, visibleQpc=shown, nextCloseIssuedQpc=close, hwnd=opened["hwnd"],
                            fullTransfersBeforeNextClose=len(visible), fileQualifiedFullTransfers=len(qualified),
                            fullTransfers=len(qualified), first=first, firstAfterVisible=after if after in qualified else None))

    def delays(key):
        values = [(r[key][1] - r["issuedQpc"])*1000/hz for r in records if r[key]]
        return dict(count=len(values), p95Ms=metrics.p95(values) if values else None)

    file_qualified = sum(r["fileQualifiedFullTransfers"] for r in records)
    # Historical fullTransfers and fullMeshTransfers both counted only file-qualified transfers.
    return dict(eligibleReopens=len(eligible_opens), withNextClose=len(records),
                fullMeshTransfersBeforeNextClose=sum(r["fullTransfersBeforeNextClose"] for r in records),
                fileQualifiedFullMeshTransfers=file_qualified, fullMeshTransfers=file_qualified,
                firstTransferAfterRequest=delays("first"), firstTransferAfterObservedVisible=delays("firstAfterVisible"),
                firstTransferStartedBeforeVisible=sum(1 for r in records if r["first"] and r["first"][0] < r["visibleQpc"]),
                generations=len(groups), reportedThreadIds=sorted({root["tid"] for root in observations}),
                reportedExtents=sorted({(root["width"],root["height"]) for root in observations}), windows=records)
