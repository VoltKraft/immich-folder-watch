"""Exercise successive imports and an interrupted publication in a private Linux namespace."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile


DATA_HOME = Path("private/missing/nested/data")
PARENT_LINKS = (".local", ".local/share", "private", "private/missing",
                "private/missing/nested", str(DATA_HOME))


def contents(root):
    return {p.relative_to(root): (p.stat().st_ino, p.stat().st_mtime_ns,
                                  p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


def flush_error(probe, directory, witness):
    return {"LD_PRELOAD": str(probe), "LC_ALL": "C",
            "IFW_TEST_FLUSH_DIRECTORY": str(directory), "IFW_TEST_FLUSH_WITNESS": str(witness)}


def case(worker, flush_probe, parent_link=None, *, manual=False, upgrade_to=None,
         root_only_from=None, stage_flush=False):
    with tempfile.TemporaryDirectory() as temporary:
        home = Path(temporary)
        env = dict(os.environ, HOME=temporary)
        for name in ("XDG_RUNTIME_DIR", "XDG_DATA_HOME", "XDG_CONFIG_HOME",
                     "FLATPAK_SYSTEM_DIR", "FLATPAK_USER_DIR", "FLATPAK_CONFIG_DIR"):
            directory = home / name.lower()
            directory.mkdir(mode=0o700)
            env[name] = str(directory)
            if name == "FLATPAK_SYSTEM_DIR":
                subprocess.run(["ostree", f"--repo={directory}/repo", "init", "--mode=bare-user-only"], check=True)

        def run(*args, expected=True, inject=None):
            test_env = env if inject is None else {**env, **inject}
            result = subprocess.run([worker, *args], env=test_env, capture_output=True, timeout=60)
            assert (result.returncode == 0) == expected, (args, result.stderr)
            if not expected:
                assert not result.stdout, args
            return json.loads(result.stdout if expected else result.stderr)

        def offer():
            return run("select-profile", "--offer-import")["importOffer"]

        def confirm(proposal, expected=True, inject=None):
            return run("--profile", proposal["destination"], "import-legacy", shipping,
                       "--expect-offer", proposal["token"], expected=expected, inject=inject)

        def check_parked_root(previous, pending, stage):
            root = home / "parked-predecessor"
            copy = home / "parked-stage"
            alias = home / "sibling-parent"
            alias.symlink_to(pending.parent, target_is_directory=True)
            previous.rename(root)
            try:
                # With only the predecessor missing the sibling still vetoes
                # the child. Then take the sibling offline as well.
                run("--profile", pending / "child", "describe", expected=False)
                stage.rename(copy)
                try:
                    run("--profile", pending.with_name("immich-folder-watch-imported-77"), "describe")
                    prior = contents(home)
                    for options in ((), ("--offer-import",), ("--background",)):
                        run("select-profile", *options, expected=False)
                    for reserved in (pending, stage):
                        run("--profile", reserved / "child", "describe", expected=False)
                        run("--profile", alias / reserved.name / "child", "describe",
                            inject=alternate_env, expected=False)
                    assert not pending.exists() and not stage.exists() and contents(home) == prior
                    check_reserved_settings(previous, pending, stage, already_parked=True)
                finally:
                    copy.rename(stage)
            finally:
                root.rename(previous)
                alias.unlink()

        def check_offline_previous(step, original_offer, previous, pending, stage):
            # The fence lives in active. If that directory is unavailable,
            # the staged receipt still names both paths.
            for name in ("backups", "active"):
                parked = home / ("parked-" + name)
                (previous / name).rename(parked)
                try:
                    sibling = pending.with_name(pending.name + "-independent-" + name)
                    run("--profile", sibling, "describe")
                    # A link unrelated to the stage must not make all other
                    # suggested names in this data directory unavailable.
                    unrelated = pending.with_name("unrelated-link-" + name)
                    unrelated.symlink_to(sibling, target_is_directory=True)
                    # Another suggested name is not part of this receipt.
                    run("--profile", pending.with_name("immich-folder-watch-imported-42"), "describe")
                    alias = home / ("storage-alias-" + name)
                    alias.symlink_to(pending.parent, target_is_directory=True)
                    before = contents(home)
                    confirm(step, expected=False)
                    for reserved in (pending, stage):
                        run("--profile", reserved / "child", "describe", expected=False)
                        run("--profile", alias / reserved.name / "child", "describe",
                            inject={"XDG_DATA_HOME": str(home / "other-data")}, expected=False)
                        assert contents(home) == before, (name, reserved)
                    if name == "active":
                        with tempfile.TemporaryDirectory(dir=home) as busy:
                            directory = Path(busy)
                            target = directory / pending.name
                            args = ("--profile", target / "child", "describe")
                            link = directory / stage.name
                            link.symlink_to(sibling, target_is_directory=True)
                            linked = contents(home)
                            run(*args, expected=False)
                            assert not target.exists() and contents(home) == linked
                            link.unlink()
                            for index in range(4097):
                                (directory / str(index)).touch()
                            assert "enumeration limit" in run(*args, expected=False)["error"]
                            assert not target.exists()
                            run("--profile", directory / "independent", "describe")
                finally:
                    parked.rename(previous / name)

            # A remounted path may already contain an empty directory or a
            # stale copy made before the retirement marker was published.
            active = previous / "active"
            parked = home / "original-active"
            active.rename(parked)
            try:
                # The root receipt must still exclude both names when neither
                # the active folder nor the prepared copy is mounted.
                unavailable = home / "unavailable-stage"
                stage.rename(unavailable)
                try:
                    prior = contents(home)
                    for reserved in (pending, stage):
                        run("--profile", reserved / "child", "describe", expected=False)
                    run("select-profile", "--offer-import", expected=False)
                    assert contents(home) == prior
                finally:
                    unavailable.rename(stage)
                for copied in (False, True):
                    if copied:
                        shutil.copytree(parked, active, ignore=shutil.ignore_patterns("settings-transactions"))
                    else:
                        active.mkdir(mode=0o700)
                    before = contents(home)
                    for reserved in (pending, stage):
                        run("--profile", reserved / "child", "describe", expected=False)
                        assert contents(home) == before, (copied, reserved)
                    confirm(step, expected=False)
                    assert contents(home) == before
                    if copied:
                        # The original consent did not include a retirement fence.
                        # A stale copy must not recreate it or permit another stage.
                        run("select-profile", "--offer-import", expected=False)
                        confirm(original_offer, expected=False)
                        run("select-profile", "--offer-import", inject=alternate_env, expected=False)
                        confirm(alternate_offer, expected=False, inject=alternate_env)
                        assert contents(home) == before
                        pending.mkdir(mode=0o700)
                        occupied = contents(home)
                        run("select-profile", "--offer-import", expected=False)
                        assert contents(home) == occupied
                        pending.rmdir()
                    shutil.rmtree(active)
            finally:
                if active.exists():
                    shutil.rmtree(active)
                parked.rename(active)

        def check_disconnected(missing, previous, pending, stage, recovery, label):
            held = home / "temporarily-disconnected"
            index = registry / "pending-v1" / ("successor-" + current["selection"] + ".json")
            reserved = json.loads(index.read_bytes())["successor"]
            assert reserved["destination"] == str(pending) and reserved["stagingName"] == stage.name
            assert not (registry / index.name).exists()
            missing.rename(held)
            try:
                if label == "changed-claim":
                    other = json.loads(held.read_bytes())
                    other["stagingName"] = "ifw-import-99-99"
                    missing.write_text(json.dumps(other), encoding="utf-8")
                sibling = pending.with_name(pending.name + "-independent")
                description = run("--profile", sibling, "describe")
                before = contents(home)
                for options in ((), ("--offer-import",), ("--background",)):
                    run("select-profile", *options, expected=False)
                for directory in (previous, pending, stage):
                    run("--profile", directory / "child", "describe", expected=False)
                run("--profile", pending, "import-legacy", shipping, expected=False)
                confirm(recovery, expected=False)
                assert run("--profile", sibling, "describe")["profileId"] == description["profileId"]
                assert not pending.exists() and contents(home) == before, label
                check_reserved_settings(previous, pending, stage, disconnected=label)
            finally:
                held.replace(missing)
            assert offer() == recovery
            disconnected.append(label)

        def check_reserved_settings(previous, pending, stage, *, already_parked=False, disconnected=None):
            suffix = "-" + disconnected if disconnected else "-without-root" if already_parked else ""
            park_active = not (already_parked or disconnected)
            parked = home / "temporarily-offline"
            alias = home / ("media-alias" + suffix)
            alias.symlink_to(pending.parent, target_is_directory=True)
            private = home / ("independent-settings" + suffix)
            args = [worker, "--profile", private]
            isolated = dict(env, XDG_DATA_HOME=str(home / "other-user-storage"))
            media = pending.with_name(pending.name + "-photos" + suffix)
            media.mkdir()
            admitted = []
            if park_active:
                (previous / "active").rename(parked)
            try:
                for kind, path in (("source", pending / "pictures"), ("source", alias / pending.name),
                                   ("source", stage / "active"), ("source", pending.parent),
                                   ("logs", pending / "logs"), ("logs", alias / stage.name / "logs"),
                                   ("logs", previous / "logs"), ("sibling", media)):
                    draft = json.loads(subprocess.check_output([*args, "describe"], env=isolated, timeout=30))
                    draft["serverUrl"] = "https://127.0.0.1/api"
                    source = path if kind == "source" else media
                    logs = path if kind == "logs" else media.with_name("independent-logs")
                    draft["sources"] = [dict(path=str(source), mode="uploadAll", extensions=[".yaml"],
                                             includeSubdirectories=True, deleteAfterUpload=True)]
                    draft["logging"].update(target="file", logDirectory=str(logs))
                    before = contents(home)
                    result = subprocess.run([*args, "save"], env=isolated, input=json.dumps(draft).encode(),
                                            capture_output=True, timeout=30)
                    if kind == "sibling":
                        assert result.returncode == 0, result.stderr
                    elif result.returncode == 0:
                        admitted.append((kind, path.relative_to(home)))
                    else:
                        assert not result.stdout and contents(home) == before, (kind, path)
                assert not admitted, admitted
                if not park_active:
                    return
                refused = []
                with tempfile.TemporaryDirectory(dir=home) as photos:
                    for counts in ((4097,), (2000, 2000, 2000)):
                        draft = json.loads(subprocess.check_output([*args, "describe"], env=isolated, timeout=30))
                        draft["sources"] = []
                        for index, count in enumerate(counts):
                            folder = Path(photos) / f"album-{index}-{count}"
                            folder.mkdir()
                            for number in range(count):
                                (folder / f"synthetic-{number}.jpg").write_bytes(b"synthetic")
                            draft["sources"].append(dict(path=str(folder), mode="uploadAll", extensions=[".jpg"]))
                        result = subprocess.run([*args, "save"], env=isolated, input=json.dumps(draft).encode(),
                                                capture_output=True, timeout=30)
                        if result.returncode:
                            refused.append((counts, result.stderr))
                assert not refused, refused
            finally:
                if park_active:
                    parked.rename(previous / "active")

        shipping = home / ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"
        shipping.mkdir(parents=True, mode=0o700)
        yaml = shipping / "config.yaml"
        yaml.write_text("logging: {target: file}\n", encoding="utf-8")
        registry = home / ".local/share/immich-folder-watch-imports"
        if root_only_from or stage_flush:
            candidate = worker
            if root_only_from:
                # This Linux package recorded the reservation only in the
                # predecessor root and active tree, before pending-v1 existed.
                worker = root_only_from
                assert hashlib.sha256(worker.read_bytes()).hexdigest() == (
                    "9a5250a9b738069a5f55a15469993cd474b1b17b43575a2b8e16cf3acde4c01a")
            first = confirm(offer())
            yaml.write_text("localization: {language: de}\n", encoding="utf-8")
            first = confirm(offer())
            yaml.write_text("localization: {language: en}\n", encoding="utf-8")
            previous = Path(first["importedProfile"]["destination"])
            env["XDG_DATA_HOME"] = str(home / "new-storage")
            proposal = offer()
            pending = Path(proposal["destination"])
            active = previous / "active"
            fence = active / "settings-transactions"
            reservation = previous / "pending-successor-v1.json"
            index = registry / "pending-v1"
            injection = (flush_error(flush_probe, active, fence) if root_only_from else
                         flush_error(flush_probe, pending.parent, index))
            donor = contents(shipping)
            error = confirm(proposal, expected=False, inject=injection)["error"]
            assert "os error 5" in error, error
            stage, = pending.parent.glob("ifw-import-*")
            assert not pending.exists() and contents(shipping) == donor
            assert not (registry / ("successor-" + first["selection"] + ".json")).exists()
            identity = stage.stat().st_ino
            worker = candidate
            if root_only_from:
                assert not index.exists() and fence.is_file() and reservation.is_file()
                assert len(list(registry.glob("successor-*.json"))) == 1
                # With the registry still connected, either surviving local
                # record must protect both names even when the copy is offline.
                for damaged in (reservation, fence):
                    offline = home / "offline-copy"
                    saved = home / "saved-record"
                    stage.rename(offline)
                    damaged.rename(saved)
                    try:
                        damaged.write_bytes(b"{")
                        before = contents(home)
                        for reserved in (pending, stage):
                            run("--profile", reserved / "child", "describe", expected=False)
                        run("select-profile", "--offer-import", expected=False)
                        assert not pending.exists() and contents(home) == before
                        check_reserved_settings(previous, pending, stage,
                                                disconnected="broken-" + damaged.name)
                    finally:
                        saved.replace(damaged)
                        offline.rename(stage)
                claim = registry / "installed-profile-v1.json"
                held = home / "original-claim"
                claim.rename(held)
                try:
                    for absent in (None, reservation, active):
                        parked = home / "parked"
                        if absent:
                            absent.rename(parked)
                        try:
                            before = contents(home)
                            for reserved in (pending, stage):
                                run("--profile", reserved / "child", "describe", expected=False)
                            run("select-profile", "--offer-import", expected=False)
                            assert not pending.exists() and contents(home) == before
                        finally:
                            if absent:
                                parked.rename(absent)
                    check_reserved_settings(previous, pending, stage, disconnected="root-only")
                finally:
                    held.rename(claim)
                recovery = offer()
                assert recovery["resume"] and recovery["destination"] == str(pending)
                confirm(recovery)
                assert pending.stat().st_ino == identity and not stage.exists()
                assert contents(shipping) == donor
                return dict(missingClaim=True, retainedRootAndFence=True, retainedRootOnly=True,
                            retainedFenceOnly=True, protectedSettings=True, resumedOriginalStage=True,
                            damagedRootWithOfflineStage=True, damagedFenceWithOfflineStage=True)

            assert not (index / ("successor-" + first["selection"] + ".json")).exists()
            assert not fence.exists() and not reservation.exists()
            receipt = stage / "legacy-import.json"
            assert json.loads(receipt.read_bytes())["destination"] == str(pending)
            preserved = contents(stage)
            held = home / "interrupted-receipt"
            marker = stage / "prototype-v1"
            saved_marker = home / "interrupted-marker"
            for incomplete in (False, True):
                if incomplete:
                    marker.rename(saved_marker)
                    receipt.rename(held)
                try:
                    before = contents(home)
                    refusal = run("select-profile", "--offer-import", expected=False)["error"]
                    assert refusal.splitlines()[:2] == [
                        "An unregistered copy interrupted the profile switch.", str(stage)], refusal
                    assert "Keep the copy." in refusal and "private location" in refusal
                    confirm(proposal, expected=False)
                    run("--profile", pending / "child", "describe", expected=False)
                    assert not pending.exists() and contents(home) == before
                    claim = registry / "installed-profile-v1.json"
                    held_claim = home / "original-claim"
                    claim.rename(held_claim)
                    try:
                        without_claim = contents(home)
                        for reserved in (pending, stage):
                            run("--profile", reserved / "child", "describe", expected=False)
                        assert not pending.exists() and contents(home) == without_claim
                        check_reserved_settings(previous, pending, stage,
                                                disconnected="stage-incomplete-" + str(incomplete))
                    finally:
                        held_claim.rename(claim)
                finally:
                    if incomplete:
                        held.rename(receipt)
                        saved_marker.rename(marker)
            private = home / "private-recovery"
            private.mkdir(mode=0o700)
            recovered = private / stage.name
            stage.rename(recovered)
            assert recovered.stat().st_ino == identity
            stage.symlink_to(recovered, target_is_directory=True)
            try:
                refusal = run("select-profile", "--offer-import", expected=False)["error"]
                assert "unreadable or unsafe staging directory" in refusal and str(stage) not in refusal
            finally:
                stage.unlink()
            reviewed = offer()
            assert not reviewed["resume"] and reviewed["destination"] == str(pending)
            assert reviewed["token"] != proposal["token"]
            confirm(proposal, expected=False)
            confirm(reviewed)
            assert pending.stat().st_ino != identity and contents(recovered) == preserved
            assert contents(shipping) == donor and run("select-profile")["path"] == str(pending)
            return dict(refusedParentFlush=True, refusedBeforeReceipt=True, identifiedExactStage=True,
                        refusedDisconnectedStageAndDestination=True,
                        refusedLinkedStageWithoutMoveAdvice=True,
                        preservedPrivateCopy=True, reviewedNewOffer=True)
        if manual:
            original = home / "existing private profile"
            ordinary = ("--profile", original, "describe")
            initial = run(*ordinary)
            destination = original / "chosen private copy"
            args = ("--profile", destination, "import-legacy", shipping)
            before = contents(shipping)
            redirected = home / "unrelated"
            redirected.mkdir(mode=0o700)
            local = home / ".local"
            local.symlink_to(redirected, target_is_directory=True)
            run(*args, expected=False)
            assert not contents(redirected) and not destination.exists()
            local.unlink()
            if flush_probe:
                witness = registry / "first-import-v1.json"
                claim = registry / "installed-profile-v1.json"
                for attempt in (1, 2):
                    error = run(*args, expected=False, inject=flush_error(flush_probe, registry, witness))
                    assert "os error 5" in error["error"], error
                    assert witness.read_bytes() == claim.read_bytes() and not destination.exists()
                    stage = destination.with_name(json.loads(claim.read_bytes())["stagingName"])
                    if attempt == 1:
                        identity = stage.stat().st_ino
                    assert stage.stat().st_ino == identity and contents(shipping) == before
            first = run(*args)
            assert first["alreadyImported"] == bool(flush_probe)
            if flush_probe:
                assert destination.stat().st_ino == identity
            assert json.loads((registry / "installed-profile-v1.json").read_bytes()) == first["importedProfile"]
            assert run(*args) == dict(first, alreadyImported=True)
            selected = run("select-profile")
            assert selected["path"] == str(destination)
            reopened = run(*ordinary)
            assert reopened["profileId"] == initial["profileId"]
            assert reopened["revision"] == initial["revision"]
            assert contents(shipping) == before
            if flush_probe:
                yaml.write_text("localization: {language: de}\n", encoding="utf-8")
                proposal = offer()
                index = registry / "pending-v1"
                for _ in range(2):
                    error = confirm(proposal, expected=False, inject=flush_error(flush_probe, registry, index))
                    assert "os error 5" in error["error"], error
                    assert index.is_dir() and not list(index.iterdir())
                    parent = Path(proposal["destination"]).parent
                    assert not list(parent.glob("ifw-import-*"))
                    assert offer() == proposal
                assert confirm(proposal)["importedProfile"]["previousSelection"] == selected["selection"]
            return dict(refusedLinkedRegistry=True, createdMissingRegistry=True, reopenedChosenCopy=True,
                        reopenedOrdinaryParent=True, preservedParentIdAndSettings=True,
                        firstRegistrationFlushRefusals=2 if flush_probe else 0,
                        indexParentFlushRefusals=2 if flush_probe else 0)

        if parent_link:
            data = home / DATA_HOME
            env["XDG_DATA_HOME"] = str(data)
            witness = home / parent_link
            before = contents(shipping)
            assert not witness.exists() and not registry.exists()
            destination = data / "immich-folder-watch-imported"
            for attempt in (1, 2):
                # The first mkdir may survive a failed flush. Renew consent with
                # the now visible parent and require the very same flush again.
                proposal = offer()
                assert not proposal["resume"] and Path(proposal["destination"]) == destination
                error = confirm(proposal, expected=False,
                                inject=flush_error(flush_probe, witness.parent, witness))["error"]
                assert "os error 5" in error, (parent_link, attempt, error)
                assert witness.is_dir() and not destination.exists()
                assert not list(data.glob("ifw-import-*"))
                assert contents(shipping) == before
                # Reserving the writer may create the empty lock, never a claim.
                assert set(contents(registry)) <= {Path("writer.lock")}
            accepted = confirm(offer())
            assert not accepted["alreadyImported"]
            claim = registry / "installed-profile-v1.json"
            assert json.loads(claim.read_bytes()) == accepted["importedProfile"]
            assert run("select-profile", "--background")["path"] == str(destination)
            assert (destination / "active/config.yaml").read_bytes() == yaml.read_bytes()
            assert contents(shipping) == before
            return dict(refusals=2, confirmedAfterRetry=True)

        if flush_probe:
            data = home / "first/data"
            profile = data / "profile"
            marker = profile / "prototype-v1"
            describe = ("--profile", profile, "describe")
            injection = flush_error(flush_probe, data.parent, data)
            assert not data.parent.exists()
            for attempt in (1, 2):
                error = run(*describe, expected=False, inject=injection)["error"]
                assert "os error 5" in error, (attempt, error)
                assert data.is_dir() and not marker.exists() and not registry.exists()
            # A rename may be visible even when the last directory flush failed.
            # The next process must repeat the barrier before admitting the profile.
            marker_fault = flush_error(flush_probe, profile, marker)
            for attempt in (1, 2):
                error = run(*describe, expected=False, inject=marker_fault)["error"]
                assert "os error 5" in error, (attempt, error)
                assert marker.is_file() and not registry.exists()
                if attempt == 1:
                    published = contents(profile)
                else:
                    assert contents(profile) == published
            original = run(*describe)
            assert contents(profile) == published
            saved = contents(profile)
            # An existing profile needs no further bootstrap, even if an
            # unrelated flush of its grandparent would still fail.
            assert run(*describe, inject=injection)["revision"] == original["revision"]
            assert contents(profile) == saved

        first = offer()
        current = confirm(first)
        previous = Path(first["destination"])
        first_claim = (registry / "installed-profile-v1.json").read_bytes()
        if flush_probe and not upgrade_to:
            # Recreate the first private copy just before the original claim.
            stage = previous.with_name(current["importedProfile"]["stagingName"])
            claim = registry / "installed-profile-v1.json"
            held = home / "initial-claim"
            previous.rename(stage)
            claim.rename(held)
            witness = registry / "first-import-v1.json"
            saved_witness = home / "first-registration"
            assert witness.read_bytes() == held.read_bytes()
            witness.rename(saved_witness)
            try:
                before = contents(home)
                refusal = run("select-profile", "--offer-import", expected=False)["error"]
                assert refusal.splitlines()[:2] == [
                    "An unregistered copy interrupted the profile switch.", str(stage)], refusal
                confirm(first, expected=False)
                for destination in (previous, stage / "nested", previous.with_name("manual")):
                    run("--profile", destination, "import-legacy", shipping, expected=False)
                for reserved in (previous, stage):
                    run("--profile", reserved / "child", "describe", expected=False)
                assert not previous.exists() and contents(home) == before
            finally:
                saved_witness.rename(witness)
                held.rename(claim)
                stage.rename(previous)
            assert run("select-profile")["selection"] == current["selection"]
        generations = []
        links = []
        disconnected = []
        failed_flushes = []
        for edit in ("in-place", "replaced-directory"):
            if edit == "replaced-directory":
                if upgrade_to:
                    assert "activeId" not in current["importedProfile"]
                    worker = upgrade_to
                    assert run("select-profile")["selection"] == current["selection"]
                shipping.rename(home / "retained-dotnet")
                shipping.mkdir(mode=0o700)
            language = "de" if edit == "in-place" else "en"
            yaml.write_text("localization: {language: " + language + "}\n", encoding="utf-8")
            if edit == "in-place":
                forbidden = previous / "nested-data"
                env["XDG_DATA_HOME"] = str(forbidden / "new")
                confirm(offer(), expected=False)
                assert not forbidden.exists(), "Confirmation wrote inside the retained Rust profile"
                data_home = home / "new-user-storage" / "data"
                env["XDG_DATA_HOME"] = str(data_home)
                assert not data_home.parent.exists()
            proposal = offer()
            assert not proposal["resume"] and Path(proposal["previousDestination"]) == previous
            pending = Path(proposal["destination"])
            run("--profile", pending, "import-legacy", shipping, expected=False)
            old_config = (previous / "active/config.yaml").read_bytes()
            assert yaml.read_bytes() != old_config
            with (previous / "active/writer.lock").open("rb") as held:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                assert "Stop the previous Rust watcher" in confirm(proposal, expected=False)["error"]
                assert not pending.exists() and not (previous / "active/settings-transactions").exists()
            if edit == "in-place":
                assert pending.parent == data_home and not data_home.parent.exists()
            if flush_probe and edit == "replaced-directory":
                alternate_env = {"XDG_DATA_HOME": str(home / "another-data")}
                alternate_offer = run("select-profile", "--offer-import", inject=alternate_env)["importOffer"]
                assert Path(alternate_offer["destination"]).parent == home / "another-data"
                # Exercise the actual fsync calls before and after the visible
                # registry link, then after publication of the final directory.
                active = previous / "active"
                fence = active / "settings-transactions"
                linked = registry / ("successor-" + current["selection"] + ".json")
                step = proposal
                reservation = previous / "pending-successor-v1.json"
                for attempt in range(2):
                    error = confirm(step, expected=False,
                                    inject=flush_error(flush_probe, previous, reservation))["error"]
                    assert "os error 5" in error, error
                    saved = json.loads(reservation.read_bytes())
                    prepared = pending.with_name(saved["successor"]["stagingName"])
                    assert not linked.exists() and not fence.exists() and prepared.is_dir()
                    if not attempt:
                        preparation_id = (reservation.stat().st_ino, prepared.stat().st_ino)
                    assert (reservation.stat().st_ino, prepared.stat().st_ino) == preparation_id
                    step = offer()
                    assert step["resume"] and step["destination"] == str(pending)
                    before = contents(home)
                    assert run("select-profile", "--offer-import", inject=alternate_env)["importOffer"] == step
                    confirm(alternate_offer, expected=False, inject=alternate_env)
                    confirm(proposal, expected=False)
                    run("--profile", previous, "describe", expected=False)
                    run("--profile", pending / "child", "describe", expected=False)
                    assert contents(home) == before
                for label, directory, witness in (("retirement", active, fence),
                                                  ("registry", registry, linked),
                                                  ("destination", pending.parent, pending)):
                    injection = flush_error(flush_probe, directory, witness)
                    error = confirm(step, expected=False, inject=injection)["error"]
                    assert "os error 5" in error, (label, error)
                    successor = json.loads(fence.read_bytes())["successor"]
                    assert (registry / "installed-profile-v1.json").read_bytes() == first_claim
                    assert successor["previousSelection"] == current["selection"]
                    assert (previous / "active/config.yaml").read_bytes() == old_config
                    if label == "retirement":
                        assert not linked.exists()
                    else:
                        assert json.loads(linked.read_bytes()) == successor
                    stage = pending.with_name(successor["stagingName"])
                    if label == "destination":
                        assert not stage.exists() and pending.stat().st_ino == stage_id
                        assert run("select-profile", "--background")["path"] == str(pending)
                    else:
                        assert not pending.exists() and stage.is_dir()
                        if label == "retirement":
                            stage_id = stage.stat().st_ino
                        assert stage.stat().st_ino == stage_id
                        step = offer()
                        assert step["resume"] and step["destination"] == str(pending)
                        before = contents(home)
                        for reserved in (pending, stage):
                            run("--profile", reserved / "child", "describe", expected=False)
                            assert contents(home) == before, (label, reserved)
                        if label == "retirement":
                            check_disconnected(links[0], previous, pending, stage, step, "missing-intermediate")
                            check_parked_root(previous, pending, stage)
                            check_offline_previous(step, proposal, previous, pending, stage)
                            # Simulate a pre-reservation build and an in-place restore
                            # that lost the fence without changing the directory ID.
                            parked_fence = home / "parked-fence"
                            parked_receipt = home / "parked-reservation"
                            indexed = registry / "pending-v1" / linked.name
                            assert indexed.read_bytes() == reservation.read_bytes()
                            parked_index = home / "parked-index"
                            fence.rename(parked_fence)
                            reservation.rename(parked_receipt)
                            indexed.rename(parked_index)
                            try:
                                prior = contents(home)
                                run("select-profile", "--offer-import", expected=False)
                                confirm(proposal, expected=False)
                                run("select-profile", "--offer-import", inject=alternate_env, expected=False)
                                confirm(alternate_offer, expected=False, inject=alternate_env)
                                run("--profile", pending / "child", "describe", expected=False)
                                assert contents(home) == prior
                            finally:
                                parked_index.rename(indexed)
                                parked_receipt.rename(reservation)
                                parked_fence.rename(fence)
                        assert offer() == step
                    failed_flushes.append(label)
                accepted = run("--profile", pending, "import-legacy", shipping)
                assert accepted["alreadyImported"]
                accepted["selection"] = run("select-profile")["selection"]
            else:
                accepted = confirm(proposal)
            record = accepted["importedProfile"]
            assert record["previousSelection"] == current["selection"]
            assert Path(record["destination"]) == pending
            for options in ((), ("--background",)):
                assert run("select-profile", *options)["path"] == str(pending)
            run("--profile", previous, "describe", expected=False)
            run("--profile", previous, "--expect-profile", current["selection"], "select-profile",
                "--background", expected=False)
            assert (pending / "active/config.yaml").read_bytes() == yaml.read_bytes()
            link = registry / ("successor-" + record["previousSelection"] + ".json")
            links.append(link)
            assert json.loads(link.read_bytes()) == record
            if edit == "in-place":
                # Reconstruct the on-disk states directly before and after the
                # no-replace registry publication, keeping both original file IDs.
                stage = pending.with_name(record["stagingName"])
                before = contents(home)
                run("--profile", pending / "ordinary", "describe", expected=False)
                assert contents(home) == before
                pending.rename(stage)
                resume = offer()
                assert resume["resume"]
                before = contents(home)
                for reserved in (pending, stage):
                    run("--profile", reserved / "ordinary", "describe", expected=False)
                    assert contents(home) == before, reserved
                run("--profile", pending.with_name(pending.name + "-sibling"), "describe")
                assert offer() == resume and json.loads(link.read_bytes()) == record
                stage_id = stage.stat().st_ino
                resumed = confirm(resume)
                assert resumed["alreadyImported"] and resumed["importedProfile"] == record
                assert pending.stat().st_ino == stage_id and not stage.exists()
                pending.rename(stage)
                kept = home / "observed-registry-link"
                link.rename(kept)
                recovery = offer()
                assert recovery["resume"] and recovery["previousDestination"] == str(previous)
                if not upgrade_to:
                    for label in ("missing-claim", "changed-claim"):
                        check_disconnected(registry / "installed-profile-v1.json", previous, pending,
                                           stage, recovery, label)
                    # A damaged slot must not hide the intact root reservation
                    # and retirement marker from explicit profile selection.
                    index = registry / "pending-v1" / link.name
                    intact = home / "observed-reservation"
                    index.rename(intact)
                    try:
                        index.write_bytes(b"{")
                        before = contents(home)
                        for reserved in (pending, stage):
                            run("--profile", reserved / "child", "describe", expected=False)
                        assert contents(home) == before
                    finally:
                        intact.replace(index)
                    assert offer() == recovery
                    disconnected.append("damaged-slot")
                check_reserved_settings(previous, pending, stage)
                assert offer() == recovery
                confirm(proposal, expected=False)
                assert confirm(recovery)["importedProfile"] == record
                assert json.loads(link.read_bytes()) == json.loads(kept.read_bytes())
            assert (registry / "installed-profile-v1.json").read_bytes() == first_claim
            assert (previous / "active/config.yaml").read_bytes() == old_config
            generations.append(dict(donorEdit=edit, selection=accepted["selection"],
                                    formerSelection=current["selection"]))
            previous, current = pending, accepted
        ordinary = home / "independent-rust"
        run("--profile", ordinary, "describe")

        for missing in (registry / "installed-profile-v1.json", *links):
            held = home / "temporary-missing-registration"
            missing.rename(held)
            before = contents(home)
            for options in ((), ("--offer-import",), ("--background",)):
                run("select-profile", *options, expected=False)
            run("--profile", home / "unapproved-import", "import-legacy", shipping, expected=False)
            assert contents(home) == before, "A refused launch or import changed the private account"
            run("--profile", ordinary, "describe")
            held.rename(missing)
            assert run("select-profile", "--background")["path"] == str(previous)
        releases = []
        for release in ("desktop-pipe-closed", "worker-exited"):
            selected = run("select-profile")
            args = ("--profile", selected["path"], "--expect-profile", selected["selection"],
                    "retired-login-profile")
            expected = run(*args)
            assert expected["previous"] is not None
            with subprocess.Popen([worker, *args, "--hold"], env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) as held:
                try:
                    assert select.select([held.stdout], [], [], 30)[0], "No held login proof"
                    assert json.loads(held.stdout.readline()) == {**expected, "held": True}
                    yaml.write_text(f"# newer .NET settings: {release}\nlogging: {{target: file}}\n",
                                    encoding="utf-8")
                    proposal = offer()
                    assert proposal["previousDestination"] == selected["path"]
                    if release == "desktop-pipe-closed":
                        original = Path(first["destination"])
                        parked = home / "offline-first-import"
                        original.rename(parked)
                        try:
                            before = contents(home)
                            other = run("select-profile", "--offer-import",
                                        inject={"XDG_DATA_HOME": str(original.parent)})["importOffer"]
                            assert Path(other["destination"]) == original.with_name(original.name + "-2"), other
                            assert not original.exists() and contents(home) == before
                        finally:
                            parked.rename(original)
                    confirm(proposal, expected=False)
                    assert not Path(proposal["destination"]).exists()
                    assert not (Path(selected["path"]) / "active/settings-transactions").exists()
                    if release == "desktop-pipe-closed":
                        held.stdin.close()
                        assert held.wait(timeout=10) == 0
                    else:
                        held.kill()
                        assert held.wait(timeout=10) != 0
                finally:
                    if held.poll() is None:
                        held.kill()
            if flush_probe and release == "desktop-pipe-closed":
                # The registry reservation may survive before the first
                # predecessor write. Never issue another fresh offer.
                prior = Path(selected["path"])
                indexed = registry / "pending-v1" / ("successor-" + selected["selection"] + ".json")
                for attempt in range(2):
                    error = confirm(proposal, expected=False,
                                    inject=flush_error(flush_probe, indexed.parent, indexed))["error"]
                    assert "os error 5" in error, error
                    assert not (prior / "pending-successor-v1.json").exists()
                    assert not (prior / "active/settings-transactions").exists()
                    entry = json.loads(indexed.read_bytes())
                    prepared = Path(proposal["destination"]).with_name(entry["successor"]["stagingName"])
                    if not attempt:
                        bound = (indexed.stat().st_ino, prepared.stat().st_ino)
                    assert (indexed.stat().st_ino, prepared.stat().st_ino) == bound
                    run("--profile", prior, "describe", expected=False)
                    run("--profile", Path(proposal["destination"]) / "child", "describe", expected=False)
                    proposal = offer()
                    assert proposal["resume"] and proposal["destination"] == entry["successor"]["destination"]
                    assert run("select-profile", "--offer-import", inject=alternate_env)["importOffer"] == proposal
            next_import = confirm(proposal)
            assert next_import["importedProfile"]["previousSelection"] == selected["selection"]
            run(*args, expected=False)
            releases.append(release)
        return dict(generations=generations, rejectedSuccessorFlushes=failed_flushes,
                    refusedDisconnectedReservations=disconnected,
                    refusedChildWhileRootAndStageOffline=bool(flush_probe), skippedOfflineRetainedName=True,
                    refusedPendingSourcesAndLogs=True, independentSettingsSaved=True,
                    independentMediaCounts=[[4097], [2000, 2000, 2000]],
                    confirmedLoginRemovalBlockedImportUntil=releases,
                    refusedClaimedAndStagedChildren=True, independentSiblingStarted=True,
                    previousWriterRefused=True, previousTokenRefused=True,
                    earlierProfilePreserved=True, resumedBeforeRegistryLink=True,
                    createdReviewedMissingParent=True, refusedParentInsideFormerProfile=True,
                    firstUnregisteredCopyPreserved=bool(flush_probe and not upgrade_to),
                    disconnectedRootAndIntermediateRefused=True, missingPublishedLinkRefused=True)


def first_copy(worker, default, *, control=False):
    """Leave a real first import at its private name just before the registry claim."""
    with tempfile.TemporaryDirectory() as temporary:
        home = Path(temporary)
        env = dict(os.environ, HOME=temporary)
        for key in ("XDG_RUNTIME_DIR", "XDG_DATA_HOME", "XDG_CONFIG_HOME",
                    "FLATPAK_SYSTEM_DIR", "FLATPAK_USER_DIR", "FLATPAK_CONFIG_DIR"):
            directory = home / key.lower()
            directory.mkdir(mode=0o700)
            env[key] = str(directory)
        subprocess.run(["ostree", f"--repo={env['FLATPAK_SYSTEM_DIR']}/repo", "init", "--mode=bare-user-only"],
                       check=True)
        shipping = home / ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"
        shipping.mkdir(parents=True, mode=0o700)
        (shipping / "config.yaml").write_text("logging: {target: file}\n", encoding="utf-8")
        parent = Path(env["XDG_DATA_HOME"]) if default else home / "ordinary parent"
        destination = parent / ("immich-folder-watch-prototype" if default else "personal copy")
        claim = home / ".local/share/immich-folder-watch-imports/installed-profile-v1.json"

        def run(*args, refusal=False):
            result = subprocess.run([worker, *args], env=env, capture_output=True, timeout=30)
            assert (result.returncode != 0) == refusal, (args, result.stderr)
            if refusal:
                assert not result.stdout and json.loads(result.stderr)["error"]
                return
            return json.loads(result.stdout)

        if not default:
            ordinary = run("--profile", parent, "describe")
        args = [] if default else ["--profile", destination]
        registered = run(*args, "import-legacy", shipping)["importedProfile"]
        assert registered["destination"] == str(destination) and json.loads(claim.read_bytes()) == registered
        donor = contents(shipping)
        stage = parent / registered["stagingName"]
        destination.rename(stage)
        held = home / "held-claim"
        claim.rename(held)
        witness = claim.with_name("first-import-v1.json")
        if not control:
            assert witness.read_bytes() == held.read_bytes()
            witness.rename(home / "held-witness")
        original = contents(stage)
        snapshot = contents(home)
        opening = ["describe"] if default else ["--profile", destination / "child", "describe"]
        run(*opening, refusal=not control)
        assert contents(shipping) == donor and contents(stage) == original
        if control:
            assert ((destination if default else destination / "child") / "prototype-v1").is_file()
            return dict(occupiedDestination=True, donorAndStagePreserved=True)
        if default:
            for options in ((), ("--background",), ("--offer-import",)):
                run("select-profile", *options, refusal=True)
            run("--profile", destination, "--expect-profile", "default", "describe", refusal=True)
        for path in (destination, destination / "child", stage / "child"):
            run("--profile", path, "describe", refusal=True)
        run(*args, "import-legacy", shipping, refusal=True)
        assert not destination.exists() and contents(home) == snapshot
        if not default:
            assert run("--profile", parent, "describe")["profileId"] == ordinary["profileId"]
        run("--profile", parent / "independent sibling", "describe")
        assert not destination.exists() and contents(stage) == original
        held.rename(claim)
        assert run(*args, "import-legacy", shipping)["alreadyImported"]
        assert not stage.exists() and contents(destination) == original and contents(shipping) == donor
        return dict(occupiedDestination=False, donorAndStagePreserved=True,
                    independentSiblingOpened=True, originalPublished=True)


def trial(worker, flush_probe=None, upgrade_from=None, root_only_from=None):
    result = case(worker, flush_probe)
    result["manualImport"] = case(worker, flush_probe, manual=True)
    result["interruptedManual"] = first_copy(worker, False)
    result["interruptedDefault"] = first_copy(worker, True)
    if flush_probe:
        result["unregisteredStage"] = case(worker, flush_probe, stage_flush=True)
        if root_only_from:
            result["rootOnlyReceipt"] = case(worker, flush_probe, root_only_from=root_only_from)
        if upgrade_from:
            result["olderReceipt"] = case(upgrade_from, flush_probe, upgrade_to=worker)
        result["reservedBothPathsWithoutPreviousBackups"] = True
        result["reservedBothPathsWithoutPreviousActive"] = True
        result["reservedBothPathsWithEmptyAndCopiedActive"] = True
        result["copiedActiveRefusedFreshOfferAndOriginalConsent"] = True
        result["copiedActiveRefusedChangedDataHomeAndEarlierConsent"] = True
        result["reservationFlushRefusals"] = 2
        result["registryReservationFlushRefusals"] = 2
        result["legacyStageRefusedAfterInPlaceRestore"] = True
        result["reservedWithActiveAndStageOffline"] = True
        result["independentSuggestedNameBesideLink"] = True
        result["ordinaryBootstrap"] = dict(refusals=2, markerFlushRefusals=2, reopenedExisting=True)
        result["parentFlushes"] = {name: case(worker, flush_probe, name) for name in PARENT_LINKS}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--flush-probe", type=Path,
                        help="shared library built from the adjacent import_flush.c")
    parser.add_argument("--upgrade-from", type=Path, help="repeat with a worker predating active directory IDs")
    parser.add_argument("--root-only-from", type=Path, help="also interrupt the Linux 0bbaf0d7 worker before publication")
    args = parser.parse_args()
    if (args.upgrade_from or args.root_only_from) and not args.flush_probe:
        parser.error("upgrade trials require --flush-probe")
    print(json.dumps(trial(args.worker.resolve(), args.flush_probe and args.flush_probe.resolve(strict=True),
                           args.upgrade_from and args.upgrade_from.resolve(strict=True),
                           args.root_only_from and args.root_only_from.resolve(strict=True)), indent=2))
