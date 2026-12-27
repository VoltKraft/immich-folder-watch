"""Reopen paired, original YAML and SQLite generations with the native product and shipping C#."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess

from evidence import sha256, write_json
from product_initialization import ROOT, RUNTIME_VERSION, comparable, standalone, state


MARKER = b"ifw-recovery-profile-v1"
FILES = {"recovery.manifest", "snapshot.db", "config.yaml"}


def marked(path):
    path.mkdir(mode=0o700)
    (path / "qa.marker").write_bytes(MARKER)
    return path


def command(arguments, env, destination, expected=0, input_bytes=None):
    with destination.open("xb") as out, destination.with_suffix(".log").open("xb") as err:
        done = subprocess.run(arguments, env=env, cwd=ROOT, input=input_bytes, stdout=out, stderr=err, timeout=120)
    if done.returncode != expected:
        raise RuntimeError(f"{destination.name} exited {done.returncode}; expected {expected}")
    return json.loads(destination.read_bytes())


def tree(path):
    return {p.name: sha256(p) for p in path.iterdir() if p.is_file()}


def inspect_generation(area, seq, external_id, writer, env, receipt, expected_state, raw):
    generation = area / "backups" / f"ifw-backup-{seq:016x}"
    if set(p.name for p in generation.iterdir()) != FILES:
        raise ValueError("The published recovery directory is incomplete or has unexpected files")
    snapshot = generation / "snapshot.db"
    if (Path(receipt["backup"]) != snapshot.relative_to(area) or state(snapshot) != expected_state or
            (generation / "config.yaml").read_bytes() != raw):
        raise ValueError("The sealed pair differs from the source generation")
    report = command([writer, "--verify-set", area, str(seq), external_id], env, area / f"verify-{seq}.json")
    tables = expected_state[2]
    layout = {"version": expected_state[0], "accounts": "sync_account_status" in tables,
              "albums": "owned_albums" in tables, "repairs": "sync_timestamp_repairs" in tables}
    if (any(receipt[k] != v or report[k] != v for k, v in layout.items()) or
            bytes(report["configSha256"]).hex() != hashlib.sha256(raw).hexdigest() or
            bytes(report["dbSha256"]).hex() != sha256(snapshot) or report["sequence"] != seq or
            bytes(report["profileId"]).hex() != external_id or report["configBytes"] != len(raw) or
            report["dbBytes"] != snapshot.stat().st_size):
        raise ValueError("The product verifier reported different file or profile identities")
    return generation


def config_verdict(area, writer, csharp, env, identity, name, category):
    raw = (area / "profile/config.yaml").read_bytes()
    report = command([*csharp, "--check-migration-config", area, "profile/config.yaml"], env, area / (name + ".json"))
    if (any(report[k] != v for k, v in identity.items()) or report["category"] != category or
            report["valid"] is not (category == "valid") or report["sha256"] != hashlib.sha256(raw).hexdigest()):
        raise ValueError("The shipping configuration verdict differs from the expected bytes, runtime or category")
    native = command([writer, "--check-scheduling"], env, area / f"native-{name}.json", input_bytes=raw)
    expected = {"parsed": False} if category == "parse" else {
        "parsed": True, "sha256": list(bytes.fromhex(report["sha256"])),
        "codePage": 1200 if raw.startswith(b"\xff\xfe") else 65001, "hadDecodingErrors": False,
        "schedulingErrors": ["retry.maxAttempts must be greater than zero."] if category == "validation" else [],
    }
    if native != expected:
        raise ValueError("The native configuration reader disagrees with the original bytes or shipping scheduling verdict")
    return report


def prepared_save(area, seq, generation, writer, csharp, env, identity):
    source = generation / "config.yaml"
    raw = source.read_bytes()
    original = hashlib.sha256(raw).hexdigest()
    root = marked(area / f"prepared-{seq}")
    attempts = 17 + seq
    preparation = root / "preparation.json"
    result = command([writer, "--prepare-config-save", str(attempts)], env, preparation, input_bytes=raw)
    data = result["yaml"].encode("utf-8")
    if (bytes(result["originalSha256"]).hex() != original or result["previousAttempts"] != 5
            or data.startswith(b"\xef\xbb\xbf") or data == raw):
        raise ValueError("Rust prepared a save from different bytes or from an unexpected editing value")
    with (root / "config.yaml").open("xb") as output:
        output.write(data)
    digest = hashlib.sha256(data).hexdigest()
    receipt = root / "shipping.json"
    observed = command([*csharp, "--read-prepared-config", root], env, receipt)
    if (observed != {**identity, "sha256": digest, "editingAttempts": attempts, "runtimeAttempts": attempts}
            or sha256(source) != original or sha256(root / "config.yaml") != digest):
        raise ValueError("The shipping reader did not recover the prepared edit or an original file changed")
    return {"original": original, "prepared": digest, "preparation": sha256(preparation), "shipping": sha256(receipt)}


def compare_runtime(profile, candidate, raw, editing, normalized, writer, csharp, env, identity):
    original = hashlib.sha256(raw).hexdigest()
    attempts = editing["attempts"]
    with (profile / "config.yaml").open("xb") as handle:
        handle.write(raw)
    reference = profile / "shipping.json"
    expected = command([*csharp, "--edit-config-paths", profile, str(attempts)], env, reference)
    if (any(expected[k] != v for k, v in identity.items()) or expected["sha256"] != original
            or expected["editing"] != editing or expected["normalized"] != normalized):
        raise ValueError("The shipping draft and its resolved runtime paths differ from the native fixture")

    preparation = candidate / "preparation.json"
    result = command([writer, "--prepare-runtime-save", profile, str(attempts)], env, preparation)
    if (result["heldSourceVerified"] is not True
            or result["views"] != {"editing": editing, "runtime": normalized} or result["previousAttempts"] != 5
            or bytes(result["originalSha256"]).hex() != original):
        raise ValueError("The Rust normalized view differs or the editing paths changed")
    data = result["yaml"].encode("utf-8")
    if data.startswith(b"\xef\xbb\xbf"):
        raise ValueError("Expected UTF-8 runtime YAML without a BOM")
    with (candidate / "config.yaml").open("xb") as handle:
        handle.write(data)
    receipt = candidate / "shipping.json"
    actual = command([*csharp, "--read-config-paths", candidate], env, receipt)
    digest = hashlib.sha256(data).hexdigest()
    if (any(actual[k] != v for k, v in identity.items()) or actual["sha256"] != digest
            or actual["editing"] != normalized or actual["normalized"] != normalized
            or actual["normalizedModel"] != expected["normalizedModel"] or actual["editingModel"] != expected["normalizedModel"]
            or sha256(profile / "config.yaml") != original
            or sha256(candidate / "config.yaml") != digest):
        raise ValueError("The shipping reader did not recover the complete normalized model in a different directory")
    return {"original": original, "prepared": digest, "reference": sha256(reference),
            "preparation": sha256(preparation), "shipping": sha256(receipt)}


def runtime_save(area, seq, generation, writer, csharp, env, identity):
    source = generation / "config.yaml"
    profile = marked(area / f"runtime-source-{seq}")
    candidate = marked(area / f"runtime-saved-{seq}")
    attempts = 17 + seq
    editing = {"sources": ["media/../Média", "second"], "logDirectory": "logs/../logs", "attempts": attempts}
    normalized = {"sources": [str(profile / "Média"), str(profile / "second")],
                  "logDirectory": str(profile / "logs"), "attempts": attempts}
    observed = compare_runtime(profile, candidate, source.read_bytes(), editing, normalized, writer, csharp, env, identity)
    if sha256(source) != observed["original"]:
        raise ValueError("Preparing a normalized save changed its sealed source")
    return observed


def windows_path_forms(profile):
    import ctypes
    from ctypes import wintypes

    # Both consumers have ROOT as their process directory. Only the NTFS alias
    # lookup below needs a real directory, created under this marked profile.
    wrapped = r"\\?" + "\\" + str(profile) + r"\literal\..\name"
    nt_name = r"\??" + "\\" + str(profile) + r"\literal\..\name"
    cases = [(ROOT.drive + "ifw-drive-relative", str(ROOT / "ifw-drive-relative")),
             (r"\ifw-root-relative", ROOT.anchor + "ifw-root-relative"),
             (wrapped, wrapped), (nt_name, nt_name)]
    directory = profile / "Folder with a long synthetic name"
    directory.mkdir()
    get_short = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
    get_short.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    get_short.restype = wintypes.DWORD
    buffer = ctypes.create_unicode_buffer(32768)
    count = get_short(str(directory), buffer, len(buffer))
    if not 0 < count < len(buffer):
        raise OSError(ctypes.get_last_error(), "Could not read the synthetic directory's short name")
    alias = Path(buffer.value).name
    distinct = alias.casefold() != directory.name.casefold()
    if distinct:
        cases.extend([(alias, str(directory)), (alias + "\\", str(directory) + "\\"),
                      (alias + r"\uncreated\leaf", str(directory / "uncreated/leaf"))])
        # The native resolver can introduce an extended prefix when an input
        # used forward slashes. This spelling still expands an actual short name.
        def device_name(path):
            name = str(path)
            return (r"\\?\UNC" + name[1:]) if name.startswith("\\\\") else (r"\\?" + "\\" + name)
        cases.append((device_name(profile / alias).replace("\\", "/"), device_name(directory)))
    return cases, distinct


def runtime_path_forms(output, writer, csharp, env, identity):
    profile = marked(output / "path-forms-source")
    candidate = marked(output / "path-forms-saved")
    absolute = str(ROOT / "unused-ifw-path")
    separator = "\\" if identity["os"] == "windows" else "/"
    # The source and saved profile are separate so a relative output cannot pass.
    cases = [("", ""), ("../parent", str(profile.parent / "parent")), ("./direct", str(profile / "direct")),
             ("inner/../child/", str(profile / "child") + separator), (absolute, absolute)]
    short_name = None
    if identity["os"] == "windows":
        extra, short_name = windows_path_forms(profile)
        cases.extend(extra)
    raw = json.dumps({"watch": {"sources": [{"path": value} for value, _ in cases]},
                      "logging": {"logDirectory": "./logs/"}}, ensure_ascii=False).encode("utf-8")
    editing = {"sources": [value for value, _ in cases], "logDirectory": "./logs/", "attempts": 23}
    normalized = {"sources": [value for _, value in cases], "logDirectory": str(profile / "logs") + separator,
                  "attempts": 23}
    return {"count": len(cases), "distinctWindowsShortName": short_name,
            **compare_runtime(profile, candidate, raw, editing, normalized, writer, csharp, env, identity)}


def compare_local_settings(profile, settings, diagnostics, option, writer, csharp, env, identity):
    profile = marked(profile)
    (profile / "Média").mkdir(mode=0o700)
    regular = profile / "ordinary-file"
    regular.write_bytes(b"synthetic regular file")
    config = profile / "config.yaml"
    raw = json.dumps(settings, ensure_ascii=False).encode("utf-8")
    config.write_bytes(raw)
    expected = [message.format_map({n: str(profile / n) for n in ("ordinary-file", "missing")})
                for message in diagnostics]
    native = command([writer, option, profile], env, profile / "rust.json")
    shipping = command([*csharp, option, profile], env, profile / "shipping.json")
    digest = hashlib.sha256(raw).digest()
    if (native != {"originalSha256": list(digest), "messages": expected}
            or shipping != {**identity, "sha256": digest.hex(), "messages": expected}
            or config.read_bytes() != raw or (profile / "qa.marker").read_bytes() != MARKER
            or regular.read_bytes() != b"synthetic regular file" or any((profile / "Média").iterdir())
            or (profile / "missing").exists()):
        raise ValueError("Local settings validation differs for " + profile.name)
    return {"yaml": digest.hex(), "rust": sha256(profile / "rust.json"),
            "shipping": sha256(profile / "shipping.json"), "messages": len(expected)}


def watch_source_validation(output, writer, csharp, env, identity):
    area = output / "watch-source-validation"
    area.mkdir(mode=0o700)
    required = "watch.sources must contain at least one source."
    cases = {
        "empty": ({}, [required]),
        "only-null": ({"sources": [None]}, [required]),
        "inherit": ({"extensions": ["JPG"], "sources": [None, {"path": "Média", "extensions": [" "]}]}, []),
        "override": ({"sources": [{"path": "Média", "extensions": [".png"]}]}, []),
        "no-extensions": ({"sources": [{"path": "Média"}]}, ["watch.sources[0].extensions must contain at least one file extension."]),
        "mixed": ({"sources": [None, {"path": "  "}, {"path": "ordinary-file"}, {"path": "missing", "extensions": ["png"]}]},
                  ["watch.sources[0].path is required.", "watch.sources[0].extensions must contain at least one file extension.",
                   "watch.sources[1].path does not exist: {ordinary-file}", "watch.sources[1].extensions must contain at least one file extension.",
                   "watch.sources[2].path does not exist: {missing}"]),
    }
    records = {}
    for name, (watch, diagnostics) in cases.items():
        settings = {"immich": {"serverApiUrl": "https://example.invalid/api", "apiKey": "synthetic"}, "watch": watch}
        records[name] = compare_local_settings(area / name, settings, diagnostics, "--check-watch-sources",
                                               writer, csharp, env, identity)
    return records


def local_settings_validation(output, writer, csharp, env, identity):
    area = output / "local-settings-validation"
    area.mkdir(mode=0o700)
    scheme = "immich.serverApiUrl must use HTTPS (or explicitly permitted HTTP)."
    http = ("immich.serverApiUrl must use HTTPS. To explicitly accept unencrypted API keys and media, "
            "set immich.allowInsecureHttp: true in config.yaml.")
    components = "immich.serverApiUrl must not contain user credentials, a query, or a fragment."
    api = "immich.serverApiUrl must include '/api' at the end of the path."
    log = "logging.level is required."

    def settings(url, key="synthetic", insecure=False, **sections):
        return {"immich": {"serverApiUrl": url, "apiKey": key, "allowInsecureHttp": insecure},
                "watch": {"extensions": ["JPG"], "sources": [{"path": "Média"}]}, **sections}

    cases = {
        "valid-https": (settings(" https://example.invalid/api ", "replace_with_immich_api_key"), []),
        "http-opted-in": (settings("HTTP://example.invalid:8080/prefix/API///", "  synthetic clé  ", True), []),
        "missing-url": (settings("  "), ["immich.serverApiUrl is required."]),
        "relative-url": (settings("example.invalid/api"), ["immich.serverApiUrl must be a valid absolute URL."]),
        "ftp": (settings("ftp://example.invalid/api", insecure=True), [scheme]),
        "http-before-components": (settings("http://fixture@example.invalid/other?marker"), [http]),
        "permitted-http-query": (settings("http://example.invalid/api?marker", insecure=True), [components]),
        "credentials": (settings("https://fixture@example.invalid/api"), [components]),
        "fragment": (settings("https://example.invalid/api#marker"), [components]),
        "wrong-api-path": (settings("https://example.invalid/api/media"), [api]),
        "escaped-api": (settings("https://[2001:db8::1]:443/files/../%61pi/", "synthetic-key-02"), []),
        "path-and-blank-key": (settings("https://example.invalid/other", "\u00a0", watch={"sources": [{"path": "missing"}]},
                                        retry={"maxAttempts": 0}, logging={"target": "file", "level": " "}),
                               [api, "immich.apiKey is required.", "watch.sources[0].path does not exist: {missing}",
                                "watch.sources[0].extensions must contain at least one file extension.",
                                "retry.maxAttempts must be greater than zero.", log]),
        "ordered-errors": (settings("http://example.invalid/api", " REPLACE_WITH_IMMICH_API_KEY ",
                                    watch={"sources": [None, {"path": " "}, {"path": "ordinary-file"},
                                                       {"path": "missing", "extensions": [".png"]}],
                                           "batchIntervalSeconds": 0, "maxBatchSize": -3, "fileReadyTimeoutSeconds": 0},
                                    retry={"maxAttempts": -1, "baseDelayMilliseconds": 0}, logging={"level": " "}),
                           [http, "immich.apiKey must be replaced with a real Immich API key.",
                            "watch.sources[0].path is required.",
                            "watch.sources[0].extensions must contain at least one file extension.",
                            "watch.sources[1].path does not exist: {ordinary-file}",
                            "watch.sources[1].extensions must contain at least one file extension.",
                            "watch.sources[2].path does not exist: {missing}",
                            "watch.batchIntervalSeconds must be greater than zero.",
                            "watch.maxBatchSize must be greater than zero.",
                            "watch.fileReadyTimeoutSeconds must be greater than zero.",
                            "retry.maxAttempts must be greater than zero.",
                            "retry.baseDelayMilliseconds must be greater than zero.", log]),
        "news-uri": (settings("news:synthetic-group"), [scheme]),
    }
    return {name: compare_local_settings(area / name, config, messages, "--check-local-settings",
                                         writer, csharp, env, identity)
            for name, (config, messages) in cases.items()}


def check_approval(area, seq, yaml, encoding, signature, writer, args, csharp, env, identity):
    config = area / "profile/config.yaml"
    original = config.read_bytes()
    approved = config_verdict(area, writer, csharp, env, identity, f"approved-{seq}", "valid")
    if seq == 1:
        alternate = yaml.replace("# Genération 1", "# Genération 9")
    else:
        alternate = yaml.replace('language: " EN "', 'language: " DE "')
    replacement = signature + alternate.encode(encoding)
    if len(replacement) != len(original) or replacement == original:
        raise ValueError("Expected a different configuration of the same byte length")
    stage = area / f"alternate-{seq}.original"
    stage.write_bytes(replacement)
    pending = config.with_suffix(".pending")
    shutil.copyfile(stage, pending)
    pending.replace(config)
    config_verdict(area, writer, csharp, env, identity, f"alternate-{seq}", "valid")
    db_before = {p.name: sha256(p) for p in config.parent.glob("sync-state.db*")}
    backups = area / "backups"
    prior = {p.name: tree(p) for p in backups.iterdir()}
    result = command([*args, approved["sha256"]], env, area / f"stale-{seq}.json", expected=3)
    db_after = {p.name: sha256(p) for p in config.parent.glob("sync-state.db*")}
    after = {p.name: tree(p) for p in backups.iterdir()}
    if (result != {"refused": "configApprovalMismatch", "sourceUnchanged": True, "backupPublished": False} or
            db_after != db_before or config.read_bytes() != replacement or after != prior):
        raise ValueError("A stale approval changed its source or reserved a recovery generation")
    write_json(area / f"stale-source-{seq}.json", {
        "databaseBefore": db_before, "databaseAfter": db_after, "backupsBefore": prior, "backupsAfter": after,
    })
    pending.write_bytes(original)
    pending.replace(config)
    return approved["sha256"]


def invalid_configs(area, fixtures, writer, csharp, env, identity):
    original = (fixtures / "config/legacy.input.yaml").read_text(encoding="utf-8")
    config = area / "profile/config.yaml"
    for category, value in (("validation", "0"), ("parse", "not-an-integer")):
        config.write_text(original + f"\nretry:\n  maxAttempts: {value}\n", encoding="utf-8")
        shutil.copyfile(config, area / f"invalid-{category}.original")
        config_verdict(area, writer, csharp, env, identity, "invalid-" + category, category)


def publish(area, seq, mode, external_id, writer, env, fixtures, csharp, identity):
    profile = area / "profile"
    source = profile / "sync-state.db"
    language = "DE" if seq == 1 else "EN"
    yaml = (fixtures / "config/legacy.input.yaml").read_text(encoding="utf-8").replace('" DE "', f'" {language} "')
    yaml += f"# Genération {seq}\r\nfutureSettings: [ 001, null ]\r\n"
    signature, encoding = (b"\xef\xbb\xbf", "utf-8") if seq == 1 else (b"\xff\xfe", "utf-16-le")
    raw = signature + yaml.encode(encoding)
    (profile / "config.yaml").write_bytes(raw)
    (area / f"config-{seq}.original").write_bytes(raw)
    before = area / f"before-{seq}.db"
    journal = "wal" if (mode == "sensitive") == (seq == 1) else "delete"
    size = 1700 + seq
    with closing(sqlite3.connect(source)) as keeper:
        if keeper.execute(f"PRAGMA journal_mode={journal}").fetchone() != (journal,):
            raise ValueError("Could not establish source journal")
        if journal == "wal":
            keeper.execute("PRAGMA wal_autocheckpoint=0")
            keeper.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        base_hash = sha256(source)
        changed = keeper.execute("UPDATE sync_entries SET file_size=?, last_synchronized_at_utc=? "
                                 "WHERE relative_path='download.bin'", (size, f"204{seq}-01-01T00:00:00.0000001+00:00"))
        if changed.rowcount != 1:
            raise ValueError("Missing synthetic transfer mapping")
        keeper.commit()
        with closing(sqlite3.connect(before)) as dest:
            keeper.backup(dest)
        expected_state = state(before)
        if journal == "wal":
            if sha256(source) != base_hash or Path(str(source) + "-wal").stat().st_size <= 32:
                raise ValueError("The committed mapping was not isolated in the WAL")
            for suffix in ("", "-wal"):
                shutil.copyfile(str(source) + suffix, area / f"before-{seq}.raw{suffix}")
        args = [writer, "--profile-set", area, journal, str(seq), external_id]
        approved = check_approval(area, seq, yaml, encoding, signature, writer, args, csharp, env, identity)
        receipt = command([*args, approved], env, area / f"init-{seq}.json")
    shutil.copyfile(standalone(source), area / f"after-{seq}.db")
    return inspect_generation(area, seq, external_id, writer, env, receipt, expected_state, raw), language, size, journal


def restore_and_read(area, generation, seq, mode, writer, external_id, csharp, env, expected, language, size):
    result = command([writer, "--restore-set", area, str(seq), external_id], env, area / f"restore-{seq}.json")
    restored = area / "restored" / f"ifw-restored-{seq:016x}"
    if (Path(result["restored"]) != restored.relative_to(area) or
            tree(restored) != {"config.yaml": sha256(generation / "config.yaml"), "sync-state.db": sha256(generation / "snapshot.db")}):
        raise ValueError("Rust did not restore both original files")
    shutil.copytree(restored, area / f"restored-original-{seq}")
    (restored / "qa.marker").write_bytes(MARKER)
    result = command([*csharp, "--read-recovery-profile", restored, mode], env, restored / "shipping.json")
    if (any(result[k] != v for k, v in expected.items()) or result["language"] != language or
            result["sources"] != 2 or result["entries"] != 3 or result["bytes"] != size or
            result["history"] != "2041-01-01T00:00:00.0000001+00:00" or
            sha256(restored / "config.yaml") != sha256(generation / "config.yaml") or
            comparable(state(restored / "sync-state.db")) != comparable(state(area / f"after-{seq}.db"))):
        raise ValueError("The shipping readers did not recover the product's original configuration and state")
    return sha256(restored / "shipping.json")


def refusals(area, writer, env, external_id, other_profile):
    # Work only on independent copies. Retain every damaged pair with the actual verifier's response.
    name = "ifw-backup-0000000000000001"
    source = area / "backups" / name
    newer = area / "backups/ifw-backup-0000000000000002"
    failures = {}
    for case in ("mixed-config", "mixed-database", "mixed-manifest", "no-manifest", "extra-byte", "sidecar", "wrong-profile"):
        trial = marked(area / case)
        (trial / "restored").mkdir(mode=0o700)
        directory = trial / "backups" / name
        directory.parent.mkdir(mode=0o700)
        shutil.copytree(source, directory)
        expected_id = external_id
        if case in ("mixed-config", "mixed-database", "mixed-manifest"):
            file = {"mixed-config": "config.yaml", "mixed-database": "snapshot.db", "mixed-manifest": "recovery.manifest"}[case]
            shutil.copyfile(newer / file, directory / file)
        elif case == "no-manifest":
            (directory / "recovery.manifest").unlink()
        elif case == "extra-byte":
            with (directory / "recovery.manifest").open("ab") as file:
                file.write(b"\x00")
        elif case == "sidecar":
            (directory / "snapshot.db-wal").write_bytes(b"retained synthetic sidecar")
        else:
            expected_id = other_profile
        original = tree(directory)
        refused = command([writer, "--verify-set", trial, "1", expected_id], env, trial / "refusal.json", expected=3)
        restore = command([writer, "--restore-set", trial, "1", expected_id], env, trial / "restore-refusal.json", expected=3)
        if not refused.get("refused") or not restore.get("refused") or any((trial / "restored").iterdir()) or tree(directory) != original:
            raise ValueError("Incomplete or mixed recovery pair was not preserved after refusal")
        failures[case] = sha256(trial / "refusal.json")
    return failures


def run(output, writer, assembly, dotnet, env, os_name, arch):
    output = output.resolve()
    if not output.is_relative_to((ROOT / "artifacts/rust").resolve()):
        raise ValueError("Expected a private recovery trial below repository artifacts/rust")
    output.mkdir(mode=0o700)
    fixtures = ROOT / "rust/tests/fixtures/legacy" / os_name
    csharp = [dotnet, "exec", "--fx-version", RUNTIME_VERSION, "--roll-forward", "Disable", assembly]
    programs = output / "programs"
    programs.mkdir(mode=0o700)
    core = assembly.with_name("ImmichFolderWatch.Core.dll")
    for path in (writer, assembly, core):
        shutil.copyfile(path, programs / path.name)
        if sha256(path) != sha256(programs / path.name):
            raise ValueError("Retained recovery program differs")
    identity = {"os": os_name, "arch": arch, "runtime": RUNTIME_VERSION, "assembly": sha256(assembly), "core": sha256(core)}
    report = {}
    profile_ids = {key: hashlib.sha256((os_name + "/synthetic/" + key).encode()).hexdigest()
                   for key in ("sensitive", "insensitive")}
    for mode, external_id in profile_ids.items():
        area = marked(output / mode)
        profile = area / "profile"
        profile.mkdir(mode=0o700)
        for name in ("Média", "second"):
            (profile / name).mkdir(mode=0o700)
        (area / "backups").mkdir(mode=0o700)
        (area / "restored").mkdir(mode=0o700)
        with closing(sqlite3.connect(profile / "sync-state.db")) as source:
            source.executescript((fixtures / f"sqlite/{mode}.sql").read_text(encoding="utf-8"))
            source.executescript("DROP TABLE sync_account_status; PRAGMA user_version=0; "
                                 "UPDATE sync_entries SET rowid=-17 WHERE relative_path='download.bin';")
        invalid_configs(area, fixtures, writer, csharp, env, identity)
        generations = {}
        for seq in (1, 2):
            generation, language, size, journal = publish(area, seq, mode, external_id, writer, env, fixtures, csharp, identity)
            original = tree(generation)
            readback = restore_and_read(area, generation, seq, mode, writer, external_id, csharp, env, identity, language, size)
            saved = prepared_save(area, seq, generation, writer, csharp, env, identity)
            normalized = runtime_save(area, seq, generation, writer, csharp, env, identity)
            generations[str(seq)] = {"runtimeSave": normalized, "files": original, "journal": journal, "shipping": readback, "preparedSave": saved,
                                     "approval": sha256(area / f"approved-{seq}.json"),
                                     "staleApproval": sha256(area / f"stale-{seq}.json"),
                                     "alternateApproval": sha256(area / f"alternate-{seq}.json"),
                                     "staleSource": sha256(area / f"stale-source-{seq}.json"),
                                     "before": sha256(area / f"before-{seq}.db"), "after": sha256(area / f"after-{seq}.db")}
        other_profile = next(value for value in profile_ids.values() if value != external_id)
        failures = refusals(area, writer, env, external_id, other_profile)
        for seq, record in generations.items():
            if tree(area / "backups" / f"ifw-backup-{int(seq):016x}") != record["files"]:
                raise ValueError("An original generation changed during restart or refusal")
        native_names = ("invalid-parse", "invalid-validation", "approved-1", "alternate-1", "approved-2", "alternate-2")
        report[mode] = {"profileId": external_id, "generations": generations, "refusals": failures,
                        "nativeConfig": {name: sha256(area / f"native-{name}.json") for name in native_names},
                        "invalidConfigs": {k: sha256(area / f"invalid-{k}.json") for k in ("parse", "validation")}}
    path_forms = runtime_path_forms(output, writer, csharp, env, identity)
    sources = watch_source_validation(output, writer, csharp, env, identity)
    settings = local_settings_validation(output, writer, csharp, env, identity)
    result = {**identity, "writer": sha256(writer), "profiles": report, "runtimePathForms": path_forms,
              "watchSourceValidation": sources, "localSettingsValidation": settings}
    write_json(output / "result.json", result)
    return {"writer": result["writer"], "assembly": identity["assembly"], "core": identity["core"],
            "generations": 4, "refusals": 14, "staleApprovals": 4, "invalidConfigs": 4, "nativeConfigReads": 12, "preparedConfigSaves": 4, "runtimeConfigSaves": 4,
            "runtimePathForms": path_forms["count"], "watchSourceCases": len(sources), "localSettingsCases": len(settings),
            "receipt": sha256(output / "result.json")}
