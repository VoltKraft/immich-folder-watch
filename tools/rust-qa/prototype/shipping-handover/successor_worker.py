"""Exercise successive imports and an interrupted publication in a private Linux namespace."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import select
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


def case(worker, flush_probe, parent_link=None, *, manual=False):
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

        shipping = home / ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"
        shipping.mkdir(parents=True, mode=0o700)
        yaml = shipping / "config.yaml"
        yaml.write_text("logging: {target: file}\n", encoding="utf-8")
        registry = home / ".local/share/immich-folder-watch-imports"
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
            first = run(*args)
            assert not first["alreadyImported"]
            assert json.loads((registry / "installed-profile-v1.json").read_bytes()) == first["importedProfile"]
            assert run(*args) == dict(first, alreadyImported=True)
            assert run("select-profile")["path"] == str(destination)
            assert run(*ordinary)["revision"] == initial["revision"]
            assert contents(shipping) == before
            return dict(refusedLinkedRegistry=True, createdMissingRegistry=True, reopenedChosenCopy=True,
                        reopenedOrdinaryParent=True)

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
        generations = []
        links = []
        failed_flushes = []
        for edit in ("in-place", "replaced-directory"):
            if edit == "replaced-directory":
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
                # Exercise the actual fsync calls before and after the visible
                # registry link, then after publication of the final directory.
                active = previous / "active"
                fence = active / "settings-transactions"
                linked = registry / ("successor-" + current["selection"] + ".json")
                step = proposal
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
            next_import = confirm(proposal)
            assert next_import["importedProfile"]["previousSelection"] == selected["selection"]
            run(*args, expected=False)
            releases.append(release)
        return dict(generations=generations, rejectedSuccessorFlushes=failed_flushes,
                    confirmedLoginRemovalBlockedImportUntil=releases,
                    refusedClaimedAndStagedChildren=True, independentSiblingStarted=True,
                    previousWriterRefused=True, previousTokenRefused=True,
                    earlierProfilePreserved=True, resumedBeforeRegistryLink=True,
                    createdReviewedMissingParent=True, refusedParentInsideFormerProfile=True,
                    disconnectedRootAndIntermediateRefused=True, missingPublishedLinkRefused=True)


def trial(worker, flush_probe=None):
    result = case(worker, flush_probe)
    result["manualImport"] = case(worker, flush_probe, manual=True)
    if flush_probe:
        result["ordinaryBootstrap"] = dict(refusals=2, markerFlushRefusals=2, reopenedExisting=True)
        result["parentFlushes"] = {name: case(worker, flush_probe, name) for name in PARENT_LINKS}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--flush-probe", type=Path,
                        help="shared library built from the adjacent import_flush.c")
    args = parser.parse_args()
    print(json.dumps(trial(args.worker.resolve(), args.flush_probe and args.flush_probe.resolve(strict=True)), indent=2))
