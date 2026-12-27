"""Source inputs for the ordinary HTTP adapter and its optional realtime feature."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path
import tempfile
import tomllib
import urllib.request

import kit_sources
from realtime import hyper_util_source

QA = Path(__file__).resolve().parent
_yaml_spec = importlib.util.spec_from_file_location("ifw_yaml_source", QA / "yaml/prepare.py")
yaml_source = importlib.util.module_from_spec(_yaml_spec)
_yaml_spec.loader.exec_module(yaml_source)

REVIEW = QA / "workspace-http/review.json"
DECODERS = QA / "workspace-http/content-decoders.json"
DECODERS_SHA256 = "2c8d0e9e578403e4c76dded9d3c633c27f5c2d9ebfbbf1068160d5f9d8c8bde7"
REALTIME = QA / "realtime/inputs.json"
HYPER_PATH = Path("../artifacts/rust/realtime-sources/hyper-util")


def sources():
    """Files required to reproduce the resolution-only sources and HTTP audit."""
    return [REVIEW, REALTIME, DECODERS, QA / "workspace_http.py", QA / "kit_sources.py",
            kit_sources.REVIEW, kit_sources.REPLACEMENT, kit_sources.KEYSYM_SOURCE, kit_sources.SAMPLES, QA / "realtime/hyper_util_source.py",
            QA / "realtime/hyper-util-connect.patch", *sorted((REVIEW.parent / "notices").iterdir())]


def decoder_packages(raw):
    if hashlib.sha256(raw).hexdigest() != DECODERS_SHA256:
        raise ValueError("Unreviewed metadata decoder archives, compiler trees or notices")
    return json.loads(raw)["packages"]


def package_reviews(persistence, transport, review):
    packages = {(p["name"], p["version"]): dict(p) for p in persistence}
    for item in [*transport["packages"], *decoder_packages(DECODERS.read_bytes())]:
        key = item["name"], item["version"]
        if key == ("hyper-util", "0.1.21"):
            if (item["archiveSha256"] != hyper_util_source.ARCHIVE_SHA
                    or item["notices"] != hyper_util_source.NOTICES):
                raise ValueError("The designated hyper-util source differs from the transport review")
            continue
        pin = packages.setdefault(key, dict(name=key[0], version=key[1], archive_sha256=item["archiveSha256"],
                                            license_selected=item["selected"], license_declared=item["declared"], notices=[]))
        if (pin["archive_sha256"] != item["archiveSha256"] or pin["license_selected"] != item["selected"]
                or pin["license_declared"] != item["declared"]):
            raise ValueError("Conflicting original HTTP archive or grant for " + key[0])
        notices = {n["path"]: n["sha256"] for n in pin["notices"]}
        for name, checksum in item["notices"].items():
            if notices.setdefault(name, checksum) != checksum:
                raise ValueError("Conflicting original HTTP notice " + name)
        pin["notices"] = [dict(path=k, sha256=v) for k, v in sorted(notices.items())]
        if "upstreamNotices" in item:
            pin["upstreamNotices"] = item["upstreamNotices"]
        if "compilerTree" in item:
            pin["filtered_tree_sha256"] = item["compilerTree"]["compilerTreeSha256"]

    for name, item in review["resolutionOnly"].items():
        key = name, item["version"]
        if key in packages:
            raise ValueError("An active archive was selected for a manifest-only projection: " + name)
        notices = item["notices"]
        metadata = {"Cargo.toml": item["manifestSha256"], **notices}
        if "implicitLibrarySha256" in item:
            metadata["src/lib.rs"] = item["implicitLibrarySha256"]
        supplemental = item.get("upstreamNotices", {})
        if not (notices or supplemental):
            raise ValueError("No original notices for locked package " + name)
        packages[key] = dict(name=name, version=key[1], archive_sha256=item["archiveSha256"],
                             license_selected=item["selected"], license_declared=item["declared"], resolution=metadata,
                             upstreamNotices=supplemental, notices=[dict(path=k, sha256=v) for k, v in notices.items()])

    for pin in packages.values():
        name = pin["name"] + "-" + pin["version"]
        native = review["transportNative"].get(name, {})
        if native:
            pin["native_sources"] = pin.get("native_sources", []) + [dict(path=k, sha256=v)
                                                                    for k, v in native.items()]
    return [packages[k] for k in sorted(packages)]


def supplemental_notices(packages):
    notices = {}
    for pin in packages:
        for entry in pin.get("upstreamNotices", {}).values():
            name = entry["file"]
            path = REVIEW.parent / "notices" / name
            if (path.parent != REVIEW.parent / "notices" or path.is_symlink()
                    or yaml_source.file_digest(path) != entry["sha256"]):
                raise ValueError("Changed reviewed upstream notice " + name)
            notices[name] = entry["sha256"]
    return notices


def retain_notices(root, notices):
    """Keep upstream-only grants next to the private Cargo source, separate from the crate originals."""
    target = root / "upstream-notices"
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            staged = Path(tmp) / "notices"
            staged.mkdir()
            for name in notices:
                shutil.copyfile(REVIEW.parent / "notices" / name, staged / name)
            try:
                staged.rename(target)
            except OSError:
                if not target.is_dir():
                    raise
    if (target.is_symlink() or any(p.is_symlink() or not p.is_file() for p in target.iterdir())
            or {p.name: yaml_source.file_digest(p) for p in target.iterdir()} != notices):
        raise ValueError("The retained upstream grant files differ from the selected originals")


def archive(cache, name, version, checksum, fetch):
    filename = f"{name}-{version}.crate"
    paths = sorted(cache.glob("*/" + filename))
    if paths:
        return paths[0]
    if not fetch:
        raise FileNotFoundError("Missing pinned offline archive " + filename)
    directory = cache / "ifw-originals"
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory) as temporary:
        path = Path(temporary) / filename
        url = f"https://static.crates.io/crates/{name}/{filename}"
        with urllib.request.urlopen(url, timeout=90) as response, path.open("xb") as out:
            while block := response.read(256 * 1024):
                if out.tell() + len(block) > 64 * 1024 * 1024:
                    raise ValueError("Oversized source archive " + filename)
                out.write(block)
        if yaml_source.file_digest(path) != checksum:
            raise ValueError("Invalid original archive " + filename)
        path.replace(directory / filename)
    return directory / filename


def prepare(packages, archive_home, vendor, fetch):
    cache = archive_home / "registry/cache"
    vendor.mkdir()

    def one(pin):
        name = pin["name"] + "-" + pin["version"]
        crate = archive(cache, pin["name"], pin["version"], pin["archive_sha256"], fetch)
        if name in kit_sources.PINS:
            # Offline kits carry the projected archive. Local caches can still hold the
            # authenticated original. Cargo retains the original registry identity.
            if pin["archive_sha256"] != kit_sources.PINS[name]:
                raise ValueError("Unexpected upstream archive identity for " + name)
            files = kit_sources.files(name, crate.read_bytes())
            changes = kit_sources.changes(name)
        else:
            files, changes = yaml_source.source_files(crate, name, pin["archive_sha256"])
        manifest = tomllib.loads(files["Cargo.toml"].decode("utf-8"))["package"]
        if (manifest["name"], manifest["version"], manifest.get("license")) != (
                pin["name"], pin["version"], pin["license_declared"]):
            raise ValueError("Original package or license declaration differs for " + name)
        if "resolution" in pin:
            # Cargo resolves dependencies for all platforms. Keep the original manifest and its grants.
            # Older manifests require their implicit lib.rs for target discovery.
            files = {p: files[p] for p in pin["resolution"]}
        hashes = {p: yaml_source.digest(b) for p, b in sorted(files.items())}
        tree = yaml_source.digest(yaml_source.canonical(hashes))
        reviewed = tree
        if name in kit_sources.PINS and "filtered_tree_sha256" in pin:
            reviewed = yaml_source.digest(yaml_source.canonical(kit_sources.baseline_hashes(name, hashes)))
        if pin.get("filtered_tree_sha256", reviewed) != reviewed or pin.get("resolution", hashes) != hashes:
            raise ValueError("Changed reviewed product directory source " + name)
        folder = vendor / name
        for member, value in files.items():
            path = folder / member
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        yaml_source.write_json(folder / ".cargo-checksum.json", {"files": hashes, "package": pin["archive_sha256"]})
        row = dict(name=name, original_archive_sha256=pin["archive_sha256"], filtered_tree_sha256=tree,
                   files=hashes, changes=changes)
        if name in kit_sources.PINS:
            row["kit_archive_sha256"] = kit_sources.DERIVED[name]
        return row

    with ThreadPoolExecutor(max_workers=4) as pool:
        observed = list(pool.map(one, packages))
    return {"format": "ifw-product-workspace-directory-v2", "packages": observed}


def hyper(workspace, archive_home, fetch):
    destination = (workspace / HYPER_PATH).resolve()
    if destination == hyper_util_source.SOURCE:
        original = hyper_util_source.original(archive_home, fetch)
    else:
        original = archive(archive_home / "registry/cache", "hyper-util", "0.1.21", hyper_util_source.ARCHIVE_SHA, fetch)
    return hyper_util_source.reconstruct(original, destination)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def graph_rows(metadata, include):
    pkgs = {p["id"]: p for p in metadata["packages"]}
    rows = []
    for n in metadata["resolve"]["nodes"]:
        p = pkgs[n["id"]]
        if (p["name"], p["version"]) in include:
            rows.append(dict(name=p["name"], version=p["version"], features=sorted(n["features"])))
    return sorted(rows, key=lambda r: (r["name"], r["version"]))


def normal_graph(cargo, target, include, selection):
    tree = cargo("tree", "--frozen", "--target", target, "--edges", "normal,build",
                 "--prefix", "none", "--format", "{p}|{f}", *selection)
    units = set()
    for line in tree.splitlines():
        if not line:
            continue
        package, features = line.removesuffix(" (*)").split("|")
        name, version = package.split(" (", 1)[0].split(" v")
        if (name, version) in include:
            units.add((name, version, tuple(sorted(filter(None, features.split(","))))))
    return [dict(name=n, version=v, features=list(fs)) for n, v, fs in sorted(units)]


def check_graphs(cargo, target, packages, review, prior):
    external = {(p["name"], p["version"]) for p in packages} | {("hyper-util", "0.1.21")}
    slim = {(p["name"], p["version"]) for p in packages if "resolution" in p}
    checked = {}
    for name, extra in (("ordinary", []), ("realtime", ["--features", "ifw-http/realtime"])):
        md = json.loads(cargo("metadata", "--frozen", "--format-version", "1", "--filter-platform", target, *extra))
        metadata = graph_rows(md, external)
        normal = normal_graph(cargo, target, external, ["--workspace", *extra])
        if any((p["name"], p["version"]) in slim for p in normal):
            raise ValueError("A resolution-only package became a compiler input for " + target)
        reviewed = review["graphs"][target][name]
        if {"metadata": fingerprint(metadata), "normalBuild": fingerprint(normal)} != reviewed:
            raise ValueError(f"Unexpected {name} metadata or normal/build features for {target}")
        checked[name] = dict(metadata=metadata, normalBuild=normal)
    # Observe the storage and YAML consumer without HTTP feature unification.
    actual = normal_graph(cargo, target, external, ["-p", "ifw-persistence"])
    if actual != prior:
        raise ValueError("Persistence lost its original reviewed normal/build graph for " + target)
    return checked
