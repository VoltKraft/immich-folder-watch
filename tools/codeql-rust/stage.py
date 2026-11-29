"""Point both extracted Cargo manifests at the verified directory outside the analysis source tree."""
import json
from pathlib import Path
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[2]


def configure(source):
    path = source / "rust/.cargo/config.toml"
    original = (ROOT / "rust/.cargo/config.toml").read_bytes()
    if path.read_bytes() != original:
        raise ValueError("Staged workspace Cargo configuration differs from the selected checkout")
    text = original.decode()
    inputs = tomllib.loads(text)
    # Both third-party sources have already been authenticated by workspace_sources.py.
    for field, relative in (("directory", inputs["source"]["reviewed-workspace"]["directory"]),
                            ("path", inputs["patch"]["crates-io"]["hyper-util"]["path"])):
        absolute = (ROOT / "rust" / relative).resolve(strict=True)
        if absolute.is_relative_to(source.resolve()):
            raise ValueError("Keep third-party compiler sources outside the first-party extraction")
        location = field + " = " + json.dumps(relative)
        if text.count(location) != 1:
            raise ValueError("Cannot relocate reviewed compiler source: " + relative)
        text = text.replace(location, field + " = " + json.dumps(absolute.as_posix()))
    # The extractor starts at the repository root and discovers both independent manifests.
    for output in (path, source / ".cargo/config.toml"):
        output.parent.mkdir(exist_ok=True)
        output.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    configure(Path(sys.argv[1]))
