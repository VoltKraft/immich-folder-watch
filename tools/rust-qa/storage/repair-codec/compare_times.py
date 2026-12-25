"""Compare Rust repair timestamp scalars with the shipping store's Linux observations."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


MAP = Path(__file__).resolve().parents[2] / "legacy/casing/unicode-15.1.0.tsv"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(reference, probe):
    cases = json.loads(reference.read_bytes())["timestampCases"]
    comparisons = []
    for case in cases:
        comparisons.append((case["name"], "UTC", case["input"], 0, case["utc"]))
        if "newYork" in case:
            # The second oracle process uses New York. The fixture's local
            # calendar dates are in February 2024, when its offset was -05:00.
            if not case["input"].startswith("2024-02-29"):
                raise ValueError("Provide an independent local offset for the new New York fixture date")
            comparisons.append((case["name"], "America/New_York", case["input"], -300, case["newYork"]))
    if not comparisons or not any(zone == "America/New_York" for _, zone, *_ in comparisons):
        raise ValueError("Expected timestamp observations in both reference zones")
    requests = "".join(f"repair-time\t{value}\t{offset}\n" for _, _, value, offset, _ in comparisons)
    output = subprocess.run([probe, MAP], input=requests, text=True, capture_output=True, check=True,
                            timeout=30).stdout.splitlines()
    for (name, zone, _, _, expected), line in zip(comparisons, output, strict=True):
        fields = line.split("\t")
        if expected is None and fields == ["err"]:
            continue
        if expected is None or len(fields) != 6 or fields[0] != "ok" or fields[-1] != expected:
            raise ValueError(f"{name} in {zone}: expected {expected!r}, Rust returned {line!r}")
    return {"rustExecutableSha256": sha256(probe), "shippingReferenceSha256": sha256(reference),
            "utc": len(cases), "newYork": len(comparisons) - len(cases)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.reference, args.probe.resolve(strict=True))
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(f"Rust matched {result['utc']} UTC and {result['newYork']} New York timestamp observations.")


if __name__ == "__main__":
    main()
