"""Read the ordinary Windows source pins or derive a candidate from an authenticated selection."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
TARGET = "x86_64-pc-windows-msvc"
FILES = frozenset(("Cargo.lock", "Cargo.toml", "additional-notices.zip", "cpu-source.zip",
                   "integrated-sources.json", "project-sources.json", TARGET + ".json"))
FORMAT = "ifw-ordinary-x64-selection-v1"


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def checked_index(data):
    if (set(data) != {"format", "target", "selection", "selectionSource", "selectionReceiptSha256"}
            or data["format"] != FORMAT or data["target"] != TARGET or set(data["selection"]) != FILES
            or not re.fullmatch(r"[0-9a-f]{40}", data["selectionSource"])
            or not all(re.fullmatch(r"[0-9a-f]{64}", value)
                       for value in [data["selectionReceiptSha256"], *data["selection"].values()])):
        raise ValueError("Invalid ordinary Windows source index")
    return data


def load_index():
    return checked_index(json.loads((HERE / "source-index.json").read_bytes()))


def verify_files(directory, index):
    expected = checked_index(index)["selection"]
    if set(path.name for path in directory.iterdir()) != FILES:
        raise ValueError("Unexpected members in the ordinary Windows source selection")
    for name, value in expected.items():
        if digest(directory / name) != value:
            raise ValueError("Ordinary Windows source differs from its selection: " + name)


def derive(directory, expected_digest):
    receipt = directory / "receipt.json"
    if digest(receipt) != expected_digest:
        raise ValueError("The original ordinary selection receipt has a different digest")
    origin = json.loads(receipt.read_bytes())
    if origin["passed"] is not True or not any(line == "host: x86_64-unknown-linux-gnu" for line in origin["cargo"]):
        raise ValueError("Expected a passed native Linux x64 selection")
    prefix = TARGET + "/"
    data = checked_index(dict(format=FORMAT, target=TARGET, selectionSource=origin["source"],
                              selectionReceiptSha256=expected_digest,
                              selection={k[len(prefix):]: v for k, v in origin["files"].items() if k.startswith(prefix)}))
    verify_files(directory / TARGET, data)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", required=True, type=Path)
    parser.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(derive(args.original, args.receipt_sha256), indent=2, sort_keys=True))
