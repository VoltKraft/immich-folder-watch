"""Bind selected source licenses, notices, assets and native input hashes to the combined graph."""
from collections import Counter
from pathlib import Path

from sources import HYPER_KEY, HYPER_ROOT, QA, ROOT, read, sha256, source_profile
import source_notices
import unix_adapter
from sources import kit_sources

KIT_NOTICE = "rust/audit/notices/reduced-sources.md"
KIT_CREDITS = {
    "vello_common": "rust/audit/notices/vello-credits.txt",
    "pxfm": "rust/audit/notices/pxfm-credits.txt",
    "x11rb": "rust/audit/notices/x11rb-credits.txt",
    "xkeysym": "rust/audit/notices/xkeysym-credits.txt",
    "egui-wgpu": "rust/audit/notices/samples-8.md",
    "read-fonts": "rust/audit/notices/samples-8.md",
}
KIT_REVIEW = "tools/rust-qa/kit-sources.json"

FIAT_AUTHORS = "rust/audit/notices/ring-0.17.14-fiat-AUTHORS"
FIAT_AUTHORS_SHA256 = "ad74c036a6afaedc418fed65f171c877c2f74a4c70938a03930aa11c98a20508"

# Ports and adaptations verified against the original crate. Keep the upstream
# documents separate from Cargo's own license files and source excerpts.
UPSTREAM_NOTICES = {
    "fastrand": (
        "2.5.0", "da7c62ceae207dd37ea5b845da6a0696c799f85e97da1ab5b7910be3c1c80223",
        "src/lib.rs",
        "858da6a3831589762ec2214df3f8e8b09a1262708fb08072f1cf13c1260d6ce1",
        {
            "rust/audit/notices/fastrand-2.5.0-StackOverflow-credit":
                "f14768feb6f9718bc996b64cf74d4616bc5ef2bb9c3181f46b22f26e71a464a0",
        },
    ),
    "renderdoc-sys": (
        "1.1.0", "19b30a45b0cd0bcca8037f3d0dc3421eaf95327a17cad11964fb8179b4fc4832",
        "src/lib.rs",
        "27061b90744045b7b8015908adf213647aba6c0aba01bc1581d38fbc6ea25785",
        {
            "rust/audit/notices/renderdoc-sys-1.1.0-RenderDoc-header":
                "1410e9b8095eb672d8999a5bd8cc8f60512d90ce7d325c289d4629ac38ee00f8",
        },
    ),
    "skrifa": (
        "0.44.0", "819ab7d62b1d3e72d9d9dea5650bac30424f9111364bb94928dbf5ecad1baa68",
        "src/outline/glyf/hint/math.rs",
        "02d8165c3419c8269b7ea579a590b18b32aaf144d3d3d36583002e73f3fdfb73",
        {
            "rust/audit/notices/skrifa-0.44.0-FreeType-FTL.TXT":
                "08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1",
            "rust/audit/notices/skrifa-0.44.0-FreeType-GPLv2.TXT":
                "c4120c6752c910c299e3bd9cb3a46ff262c268303ca2069b61f92f10a5656c18",
            "rust/audit/notices/skrifa-0.44.0-FreeType-LICENSE.TXT":
                "2e3bbb7d7c5c396368dd0853a790ec29ce5b8647163dde42a0493fb0d6556b2b",
            "rust/audit/notices/skrifa-0.44.0-FreeType-ftcalc-header":
                "ff65c1261169323df839fcf50947f202d99a27f10c241497cecb8d498e45e738",
        },
    ),
    "wl-clipboard-rs": (
        "0.9.5", "959c7ac3b8afde864f7a7448ac16f29b2b83350b7eccbf77fb781c3999aa6848",
        "src/utils.rs",
        "24f9ef43e7b3f5adc374720edd5639ff34779b0f60373e08f290ac17d688d39e",
        {
            "rust/audit/notices/wl-clipboard-rs-0.9.5-wl-clipboard-header":
                "05be744c90dabf2c29564f71d17c98cc9c30f9910d60b6ff199ee547666c6c6d",
        },
    ),
    # NOTICES.md already includes the MIT terms but omits the credited source header.
    "cfg_aliases": (
        "0.2.2", "f079e83a288787bcd14a6aea84cee5c87a67c5a3e660c30f557a3d24761b3527",
        "NOTICES.md",
        "1e2b7ade3fb228130408b9990cae6a7618eb314c75aa0b164bfe485d9d9756ee",
        {
            "rust/audit/notices/cfg_aliases-0.2.2-Tectonic-header":
                "9b91ad9c3919a71788ecd6f56a7376b46f34790c2f6d5b7be9f08c73e8854582",
        },
    ),
    # neon.rs cites main. Preserve a documented comparison from before the port.
    "simd-adler32": (
        "0.3.10", "3a219298ac11a56ea9a6d2120044824d6f01aeb034955e7af7bc16858527deea",
        "src/imp/neon.rs",
        "41a418417214ca11634d93d38824fbb51edfa7e77b874aba7f36c4e89665c2e3",
        {
            "rust/audit/notices/simd-adler32-0.3.10-Chromium-header":
                "08a959077fe4d731c9571891fe49d3f6adc2b3581ead46a2f5752520bd97d645",
            "rust/audit/notices/simd-adler32-0.3.10-Chromium-BSD":
                "368cca1106be99d39ecd32a38d8305585d802a475effb66380b91ffc9bcf709b",
        },
    ),
    "zmij": (
        "1.0.23", "29666d0abbfad1e3dc4dcf6144730dd3a3ab225bbbdac83319345b1b44ccfc1b",
        "README.md",
        "2ea276e5dbe105bd56dfdcf400746d07a70a20cf5f47e76d544054a78cd7e6a6",
        {
            "rust/audit/notices/zmij-1.0.23-vitaut-MIT":
                "a69b36adb8d116376bcd580772fa45f08fffecc17833cb9822532f4e4f5ec372",
        },
    ),
    "tinystr": (
        "0.8.5", "abc840c238154d58f9e86b2792261edfde565a17696e1cda1a449de27979801a",
        "tests/serde.rs",
        "cf8cee82f731928375888d1b5e7e5e50368d3e16ce372fced230c9b1ee2a7451",
        {
            "rust/audit/notices/tinystr-0.8.5-earlier-tinystr-MIT":
                "23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3",
        },
    ),
    "tracing-core": (
        "0.1.36", "db97caf9d906fbde555dd62fa95ddba9eecfd14cb388e4f491a66d74cd5fb79a",
        "src/lazy.rs",
        "318e3558e4446abf26294287167c0788e343044a28072f9217bd985929809087",
        {
            "rust/audit/notices/tracing-core-0.1.36-once_cell-MIT":
                "23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3",
            "rust/audit/notices/tracing-core-0.1.36-once_cell-credit":
                "b1fd612ac88ce639f8eb64fe91078f35bd7826bd4abf9ad6eb6b339adb7a252a",
        },
    ),
    "wayland-scanner": (
        "0.31.11", "338e30461b3a2b67d70eb30a6d89f8e0c93a833e07d2ae89085cd070c4a00ac0",
        "src/token.rs",
        "5449879cee3381190c1f187080c50153b6aef4bb11c97e8c046fc3b4027effa5",
        {
            "rust/audit/notices/wayland-scanner-0.31.11-syn-MIT":
                "23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3",
            "rust/audit/notices/wayland-scanner-0.31.11-syn-credit":
                "ecbccd5e438a06b7493e7615ac9d8eada97cfe5a5f288753b7147eb5e927c4c5",
        },
    ),
    "tower": (
        "0.5.3", "ebe5ef63511595f1344e2d5cfa636d973292adc0eec1f0ad45fae9f0851ab1d4",
        "src/load/peak_ewma.rs",
        "24a5e76918466916009a981393383835bdf51081199705529e35a3f2c773222e",
        {
            "rust/audit/notices/tower-0.5.3-finagle-NOTICE":
                "834671219aab8f95be5f5dfd6db3891a6b256c133c68bd065c417e1f358d4086",
            "rust/audit/notices/tower-0.5.3-finagle-LICENSE":
                "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
        },
    ),
    "winit": (
        "0.30.13", "a6755fa58a9f8350bd1e472d4c3fcc25f824ec358933bba33306d0b63df5978d",
        "src/platform_impl/web/cursor.rs",
        "4c44bb489893ffa0ce6f72e3949d4f6ec208ef0848ab76e2f2491d49227dd63b",
        {
            "rust/audit/notices/winit-0.30.13-softbuffer-MIT":
                "0463bfa47d6d763d8c824333efb0e6d6df3946c13c3b077c78ed9f23ca50d0f2",
        },
    ),
    # The XKB_STATE_* documentation matches the original C header.
    "xkbcommon-dl": (
        "0.4.2", "d039de8032a9a8856a6be89cea3e5d12fdd82306ab7c94d74e6deab2460651c5",
        "src/lib.rs",
        "0b41b9c6b2989bb8bcdfff879685edafc50d860d888d0462d209831013a7754a",
        {
            "rust/audit/notices/xkbcommon-dl-0.4.2-libxkbcommon-header":
                "c380681f5f27fa42b14f41feaab3c7afee541365e5ba1c640752d7877a027246",
        },
    ),
}


def upstream_notices(row, files):
    name = row["name"]
    if name not in UPSTREAM_NOTICES:
        return {}
    version, archive, citation, expected, notices = UPSTREAM_NOTICES[name]
    if (row["version"] != version or row["archiveSha256"] != archive
            or not files or files.get(citation) != expected
            or any(sha256(ROOT / path) != digest for path, digest in notices.items())):
        raise ValueError(f"Changed upstream attribution requires review for {name}")
    return notices


def fiat_supplement(row, files):
    """Bind the omitted authors list to the exact reviewed crate and its vendored Fiat sources."""
    import hashlib
    fields = sorted((p, digest) for p, digest in files.items() if p.startswith("third_party/fiat/"))
    listing = "".join(f"{digest}  {path}\n" for path, digest in fields).encode()
    if (row["version"] != "0.17.14"
            or row["archiveSha256"] != "a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7"
            or len(fields) != 10
            or hashlib.sha256(listing).hexdigest() != "d77f26a8085301aa31b271d64d6995758003b141f32c26cd43bfa5bc6b4f31cf"
            or sha256(ROOT / FIAT_AUTHORS) != FIAT_AUTHORS_SHA256):
        raise ValueError("Changed ring or Fiat attribution requires review")
    return {FIAT_AUTHORS: FIAT_AUTHORS_SHA256}

# Exact alternatives in the reviewed GUI archives. Preserve cumulative terms and file-level additions.
GUI_BRANCH = {
    **dict.fromkeys(("MIT", "MIT OR Apache-2.0", "Apache-2.0 OR MIT", "MIT/Apache-2.0", "Apache-2.0/MIT",
                     "0BSD OR MIT OR Apache-2.0", "BSD-2-Clause OR Apache-2.0 OR MIT",
                     "MIT OR Apache-2.0 OR Zlib", "MIT OR Zlib OR Apache-2.0", "Zlib OR Apache-2.0 OR MIT",
                     "Unlicense OR MIT", "Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT"), "MIT"),
    "Apache-2.0": "Apache-2.0", "Apache-2.0 OR GPL-2.0-only": "Apache-2.0",
    "Apache-2.0 AND MIT": "Apache-2.0 AND MIT", "BSD-3-Clause OR Apache-2.0": "BSD-3-Clause",
    "(MIT OR Apache-2.0) AND Unicode-3.0": "MIT AND Unicode-3.0", "ISC": "ISC",
    "BSL-1.0": "BSL-1.0", "Zlib": "Zlib",
}


def supplements(name):
    catalog = "rust/audit/notices/"
    if name in {"egui", "epaint", "eframe", "egui-winit", "egui-wgpu", "ecolor", "emath"}:
        return [catalog + "egui-MIT", catalog + "egui-Apache-2.0"]
    if name.startswith("accesskit"):
        return [catalog + filename for filename in ("accesskit-MIT", "accesskit-Apache-2.0", "accesskit-Chromium-BSD")]
    if name in {"unicode-general-category", "harfrust"}:
        return ["tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt"]
    if name.startswith("vello_"):
        return [catalog + "tiny-skia-BSD"]
    return {"clipboard-win": [catalog + "clipboard-win-BSL-1.0"], "profiling": [catalog + "profiling-MIT"],
            "spirv": [catalog + "SPIRV-Headers", catalog + "rspirv-Apache-2.0"],
            "wayland-protocols-plasma": [catalog + "weston-1.5.0-COPYING"]}.get(name, [])


def inventory(rows, vendor, staged, text):
    prior = {}
    for spike in ("yaml", "storage", "realtime"):
        for sample in read(QA / spike / "inputs.json")["packages"]:
            key = sample["name"], sample["version"]
            prior.setdefault(key, []).append(sample)
    font_manifest = {f["path"]: f for f in read(ROOT / "rust/audit/gui-inputs.json")["files"]
                     if Path(f["path"]).suffix in {".ttf", ".otf"}}
    fonts = {Path(k).name: {"sha256": f["sha256"], "source": f["source"]} for k, f in font_manifest.items()}
    fonts.update({name: {"sha256": row["sha256"], "source": row["url"]} for name, row in text["fonts"].items()})
    if len(fonts) != 5:
        raise ValueError("The reviewed desktop profile must contain five explicit font inputs")
    for row in rows:
        name, version = row["name"], row["version"]
        prefix = name + "-" + version
        files = read(vendor / prefix / ".cargo-checksum.json")["files"] if row["source"] else None
        compiler_root = HYPER_ROOT if (name, version) == HYPER_KEY else source_profile.SOURCES / name
        originals = prior.get((name, version), [])
        selects = set()
        for sample in originals:
            if sample.get("archiveSha256", sample.get("archive_sha256")) != row["archiveSha256"]:
                raise ValueError(f"Unreviewed archive {prefix}")
            supplied = sample["notices"]
            if isinstance(supplied, list):
                supplied = {item["path"]: item["sha256"] for item in supplied}
            for path, checksum in supplied.items():
                actual = files.get(path) if files is not None else sha256(compiler_root / path)
                if actual != checksum or row["notices"].setdefault(path, checksum) != checksum:
                    raise ValueError(f"Changed source notice in {prefix}/{path}")
            selects.add(sample.get("selected", sample.get("license_selected")))
        if originals and len(selects) != 1:
            raise ValueError(f"Conflicting prior license selection in {prefix}")
        row["selected"] = next(iter(selects)) if selects else GUI_BRANCH[row["declared"]]
        row["supplementalNotices"] = {path: sha256(ROOT / path) for path in supplements(name)}
        row["supplementalNotices"].update(upstream_notices(row, files))
        if name == "ring":
            row["supplementalNotices"].update(fiat_supplement(row, files))
        if not row["notices"] and not row["supplementalNotices"]:
            raise ValueError(f"Missing original or supplemental notice for {prefix}")
        if name in text["trees"]:
            row["compilerTree"] = text["trees"][name]
        else:
            row["originalCrate"] = f"https://static.crates.io/crates/{name}/{prefix}.crate"
            row["compilerTree"] = staged[prefix]
        if prefix in kit_sources.PINS:
            if (row["archiveSha256"] != kit_sources.PINS[prefix]
                    or row["compilerTree"]["transformations"] != kit_sources.changes(prefix)):
                raise ValueError("Unexpected kit changes for " + prefix)
            row["sourceProjection"] = {"archiveSha256": kit_sources.DERIVED[prefix],
                                       "reviewSha256": sha256(ROOT / KIT_REVIEW)}
            if name in KIT_CREDITS:
                path = KIT_CREDITS[name]
                row["supplementalNotices"][path] = sha256(ROOT / path)
            for path in (KIT_NOTICE, KIT_REVIEW):
                row["supplementalNotices"][path] = sha256(ROOT / path)
        if prefix == unix_adapter.CRATE:
            row["registryCorrection"] = unix_adapter.correction(row["compilerTree"], row["supplementalNotices"])
        if prefix == unix_adapter.ATSPI:
            row["registryCorrection"] = unix_adapter.atspi_correction(row["compilerTree"], row["notices"])
        for field in ("native", "shaders", "fonts"):
            row[field] = {p: files[p] if files is not None else sha256(compiler_root / p) for p in row[field]}
        if row["fonts"]:
            raise ValueError(f"Unexpected font payload in selected source {prefix}")
        for sample in originals:
            if "assets" in sample:
                row["reviewedArchiveAssets"] = sample["assets"]
        if name == "md-5":
            # The selector dispatches only LoongArch to its assembly module.
            # On both reviewed Linux targets the regular Rust compression module is compiled.
            selected = {"src/compress.rs": "8df5241a891c79944a2da03d1ade5a3065d8028d5ea2f959977726b8c00f68c0",
                        "src/compress/soft.rs": "6f1a40ee3c35d867cef9104f1e913b32547ef3d080f4a92dec513ef63f3af9c0"}
            vcs = read(vendor / prefix / ".cargo_vcs_info.json")
            if (version != "0.11.0" or any(files[path] != digest for path, digest in selected.items())
                    or vcs != {"git": {"sha1": "b5051e5a5e7dc86a6c27c1ec7a390744ebcfb97a"}, "path_in_vcs": "md5"}):
                raise ValueError("Changed md-5 compression dispatch or upstream revision requires review")
            row["compressionSourceByTarget"] = {target: {"files": selected, "upstream": vcs} for target in
                                                ("aarch64-unknown-linux-gnu", "x86_64-unknown-linux-gnu")}
    record = {"packages": rows, "fonts": fonts, "originalNoticeFiles": {
            **{"rust/" + f["path"]: f["sha256"] for f in read(ROOT / "rust/audit/gui-inputs.json")["files"]
               if Path(f["path"]).suffix not in {".ttf", ".otf"}},
            **{path: sha256(ROOT / path) for path in KIT_CREDITS.values()},
            KIT_NOTICE: sha256(ROOT / KIT_NOTICE), KIT_REVIEW: sha256(ROOT / KIT_REVIEW),
            **text["noticeFiles"], FIAT_AUTHORS: FIAT_AUTHORS_SHA256,
            **{path: digest for *_, notices in UPSTREAM_NOTICES.values() for path, digest in notices.items()}}}
    archives = [vendor.parent.parent / "cache" / vendor.name]
    source_notices.complete_inventory(record, archives, read(Path(__file__).with_name("source-credits.json")))
    # The archived inventories still retain their original README credit.
    if {row["name"] for row in rows} & {"zbus-lockstep", "zbus-lockstep-macros", "zbus_xml"}:
        raise ValueError("Unexpected validation dependencies in the production graph")
    adapter = next(row for row in rows if row["name"] == "accesskit_unix")
    for change in adapter["compilerTree"]["transformations"]:
        name = change["path"]
        original = adapter["sourceAttributions"][name]
        data = (vendor / unix_adapter.CRATE / name).read_bytes()
        if (original["sha256"] != change["before"] or source_notices.sha(data) != change["after"]
                or source_notices.ranges(data, ".rs") != original["ranges"]):
            raise ValueError(f"Changed source attribution in {unix_adapter.CRATE}/{name}")
    return record


def totals(record):
    rows = record["packages"]
    native = {name: sum(len(p[name]) for p in rows) for name in ("native", "shaders", "notices", "protocols")
              if name != "protocols"}
    native["protocols"] = sum(len(p.get("protocols", {})) for p in rows)
    native["sourceAttributionFiles"] = sum(len(p.get("sourceAttributions", {})) for p in rows)
    native["sourceAttributionBlocks"] = len({b["sha256"] for p in rows for f in p.get("sourceAttributions", {}).values()
                                            for b in f["ranges"]})
    by_name = Counter(p["name"] for p in rows)
    return {"activeExternalPackages": len(rows), "registryPackages": sum(bool(p["source"]) for p in rows),
            "buildScriptOrMacroPackages": sum(bool(p["buildScriptsAndMacros"]) for p in rows),
            "multiVersion": {name: sorted(p["version"] for p in rows if p["name"] == name)
                             for name, count in sorted(by_name.items()) if count > 1},
            "fonts": len(record["fonts"]), "supplementalNoticeFiles": len(record["originalNoticeFiles"]), **native}
