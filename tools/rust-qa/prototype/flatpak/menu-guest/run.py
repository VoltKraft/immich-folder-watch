"""Reproduce the live GNOME grid check inside a fresh, NIC-less x64 cloud guest."""
import argparse
import ctypes
from datetime import datetime, timedelta
import hashlib
import re
import threading
from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import platform
import pwd
import runpy
import shutil
import socket
import subprocess
import sys
import tempfile
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fedora
import relay
from media import CURRENT_MEDIUM, MEDIA_NAMES, PRIVATE_MEDIA, PRIVATE_MEDIUM, medium_directory, private_root
from media import HERE, QA, ROOT, CHECKS, REVISION, BUNDLE, BUILD, MEDIA, XKB, check_launchers, desktop_inputs, require, sha, verify_medium, entries

FEDORA = MEDIA.parent/"fedora-cloud"
SLOT = runpy.run_path(str(QA / "windows-local/guest_slot.py"))
INPUTS = CHECKS / "flatpak-menu-repair-01/inputs.json"
INPUT_SHA = "cc55d16ed83a042c0b39756ef91c714c36bf20fa0e24bd3153472e295dd440a5"
# The desktop image stays at REVISION. The new portal trial needs the
# matching host observer because the installed GNOME runner changed.
PORTAL_REVISION = "37a79e7706d19b9ec4c5e167e1f9dca2fa01c917"
CREDITS_REVISION = "2d37d9187c717f32d2100b5fd269165bedfc8515"
RETRY_REVISION = "58d546665ad7dd1b74c445563b025ea3dc1974db"
CONFIRM_REVISION = "f6ca516cc64acf0c6591f03946548c9c3cc12851"
DRIVE_REVISION = "83b43f00850439d494ff33454609e686cacbaa27"
REMOVAL_REVISION = "ebfbe9f5d7c3e378711365d47216f0a448ed8cdc"
PEER_REVISION = "9bd98eb0b94a4d401a4d246d66b240247d0b6395"
TRAY_REVISION = "3c272064d2a18d5d96035da5ce9e27a22b87c46b"
RENDER_REVISION = "eb9e9adba31ff29759aae2d7de31d744235dcedb"
REDRAW_REVISION = "89770be31685d810e66b12843d9d9a5d41d1a5ae"
RETAINED_REVISION = "586c6c36fd6116e6927dae12b23f188ab5b7ae96"
HIDDEN_REVISION = "bc7b7918849bf5d16f182fd3b583315599b774b5"
DISCONNECT_REVISION = "d0e8d92e854256ad7416fcade700aa41049c9293"
LOCAL_REVISION = "20c5c34db724969e0a8f744ecb28a091fcebbca8"
RECOVERY_REVISION = "107e3955b6c62560ca9f5c94031367e427d46303"
MAPPING_REVISION = "38ed921dfec50b5d487bc96c90ce2124aba99f7a"
BUSY_REVISION = "0e2739813656741a71b6a1222638ae322f29e89a"
INCOMPLETE_REVISION = "98cc6afe2fbe5bb306585a733a246aff424912af"
BATCH_REVISION = "44fb4fa42b348de1486359c37bc80fbe2d0d8920"
PROFILE_REVISION = "d20952e97b6760df008c3c2ed99d5b7e6c6dc17d"
WAL_REVISION = "45924d7e08441ee5e244d18eb462d8bd6001cc9c"
SEPARATION_REVISION = "04b07ae3bc045409d0c16af98aebc5d40e0700a6"
PUBLICATION_REVISION = "1e7ddbf0afe509286597cd4ccfcfa2b820c5948f"
REGISTRATION_REVISION = "239ac522b75e520faef213caf4c8eb60f67006d4"
STATUS_REVISION = "55eead6822509b025979cf925052a50540d51928"
HANDOFF_REVISION = "089b679d0bf7d2ad8dd049741880dc111fb9be71"
CURRENT_REVISIONS = (WAL_REVISION, SEPARATION_REVISION, HANDOFF_REVISION, PUBLICATION_REVISION,
                     REGISTRATION_REVISION, STATUS_REVISION)
PRIVATE_REVISIONS = (LOCAL_REVISION, RECOVERY_REVISION, MAPPING_REVISION, BUSY_REVISION,
                     INCOMPLETE_REVISION, BATCH_REVISION, PROFILE_REVISION, *CURRENT_REVISIONS)
# The live host trial used the extended GNOME startup timeout from this revision.
LOCAL_DRIVER = "0a77dce020dacd7389b5f6ec2570b6cfeb3e86ec"
CURRENT_MEDIA_SHA = "d7ce72b841b99d1ded35d637d93f712e226b29144499de0b8cea6a964796e0cc"
LOCAL_MEDIA_SHA = "1ef7a6eb98e948252ae89e63c2353bf970f47bb059f9300e53faef7a54de865e"
PACKAGES = {
    STATUS_REVISION: (
        "38ff8700d94a658a57d88940c9cdeeb866b5436e68415d14a4dabbde7aaf9244",
        "86b15ce8456c415ec9ce179b4798575a55acef9116d062942a43b02a29655ebd",
    ),
    REGISTRATION_REVISION: (
        "ad0e1ba100b2184bbf78953d86345ccfd6ddadd39d0fac10fad0b82fba03ebf5",
        "4c0d17fd05ff5f035cebbda1bffbf0889cd31955a4ae0f5516ccb46751562380",
    ),
    PUBLICATION_REVISION: (
        "c0cf755f47faf840b36c6adf2a3d893adad2e81b43a8f0e5cb723c36a07fb6f3",
        "e8e9f0e226cddcb8226bc686e7c361250bcaf9d345b3574fa752841d4c00deae",
    ),
    HANDOFF_REVISION: (
        "0aed1385cc5fae3f2f7c1f4e49d5dbbf2fee143a9ba10df72daa5e70720b2189",
        "c796e22f12b890ab6da0a8f6f2bd825989dbd8184a06eeaa5afa61b2eaed4eff",
    ),
    SEPARATION_REVISION: (
        "ba46fdeef65debe76a582370570ad069eca91208024680a32eaf67f1d9364392",
        "202b11be7f6b26f6540cbac5a792bbafb9bdd2abadaa47e2a8d44d3bc2c1a56c",
    ),
    WAL_REVISION: (
        "5750c9cb6c01f948c4671de1e0a7bd4f78b46c875a9ae5501c3ba5a47217350c",
        "c403835e2f5bee44488d0386c7dc5babe84bd76fd5c1c826e07c2373f2a99b86",
    ),
    PROFILE_REVISION: (
        "a161b116b74745e420a8c8ad80f0032f750bf228d5c5fdc6fcd5939e36345fab",
        "5942339a694ebc90b5c6e230133ff76c721d582259fc36e87d7d8eccb205d4d8",
    ),
    BATCH_REVISION: (
        "b3d5c20a79b2e87faac10a1e3fd206b36ac462e9bf8081a8b9c433c964fbcd3e",
        "66c60b206f866aee0ca0cf153835fa45f4c2422ac5d2b2739c0a30f95425bc55",
    ),
    INCOMPLETE_REVISION: (
        "f5c554605924cf7855d2de4beaec1bedfdcc27dd628ecd26cd953dc388dde551",
        "a3f2fdc8bb60d5c2ae78c6c99bccd41a4cb7bf67e47f71fe4da5c7a239986169",
    ),
    BUSY_REVISION: (
        "3e53db6a1307c5372fb606771a672e2da00611632c5135a3004b7fefac71e30d",
        "2cc7864612de6bfad5a55b233047117986f40d421962c346e9147c09876f9084",
    ),
    MAPPING_REVISION: (
        "352a93a04d903f338c4c876633385ffc3fdb4390374f4a53c29e444799a31ca6",
        "a5d6b178a79cfac1afac05922807e3f92890c4e4cd84f3fcbaffa8c9f7c9f27a",
    ),
    RECOVERY_REVISION: (
        "7054084b8b7d60676cb7c7621ce9ae8558ec262db4d46d11c80a3c5e99b3a62b",
        "ddf79d6c0ec4ecb031603ad774d40ad88ce2cf0163353e5c209fb27369bbb793",
    ),
    LOCAL_REVISION: (
        "134bbc3c23d712c298475984c16972da8429f0f7796e403581e1960b9f1873c4",
        "7e9804301ef77e32668bd184e74543f151357af35c12c1d1e313eb2f14ff5ff9",
    ),
    DISCONNECT_REVISION: (
        "65861ad5375a15c2aecf4c24438c3d318ad7dc0e3b14b8faed4ab0c4f721271d",
        "901894dee7d810ea50956e7ac067c9cad2e831df682a213dff36c8594f913686",
    ),
    HIDDEN_REVISION: (
        "cc5c8eee059b59d09da2bab17a72aa97dcecde3e2adbf35a49a3d356832742e4",
        "4995a48b062c7880dadcc7ece278826844e58f95347ef6420580d6874bd2de76",
    ),
    RETAINED_REVISION: (
        "a24eddf0c125b466a3595870ad182304a87951ccf1bc097c8e49b4623cb0c00a",
        "109fe2dc509fb0b064e728aabed3bbbc07df78118bdafec7d4732a0a5a1a7cf5",
    ),
    REDRAW_REVISION: (
        "8aba8aef78978f4244235ebf47afdab60578cf74c5cd33d64b6be4bf31575ff4",
        "11e087397a5dee920ad2e72d7bda12496cd3a54a400a78dc53b0f5e66a7a8b19",
    ),
    RENDER_REVISION: (
        "b74248c3550fde93495b2f869e1a281279855bfe68538c7275237465e8dce956",
        "786bf3aa3e51e227794e4310d49fed4b24869d0da6ad7f21b21e30816d71feb3",
    ),
    TRAY_REVISION: (
        "ab0b803642ecd09863986cc2b8e782e6ea7baf34f71a976b8b974b600ebbd0dd",
        "c986b9c5be19860a5c799966e1b8216ef3b8a8ef95b108f18c4928e2251c125e",
    ),
    PEER_REVISION: (
        "d7ec15333aa0ea4922c304344bef553783ed40388aa1c7c2daf4cf7efd36b40d",
        "33138f18d7e00dbf49358a9382c5a4da5b3a6b2f1b5ddff7a0dd18c08175b0fa",
    ),
    REMOVAL_REVISION: (
        "d0727a07d506483719e52c58b9136f4f9cee516208000e7de3016bdb46433075",
        "4b8ba518b789b3592da2c7de0bed3cd8d10baff822da46dc4ac85824afdd8d99",
    ),
    DRIVE_REVISION: (
        "b3ce3368b7c9ee54e671ac7334424a13ea739cb1d6deaf81bae7a6d14f74674c",
        "5c3983b6cfd3ef3c54283f111354ffbf949dfd05be4f5f3752de1e6a979c2902",
    ),
    CONFIRM_REVISION: (
        "64b972dc27566d31a062bb48de714d2e8dd0de9ea9c45c150c6a27f9ba3e97a4",
        "f8f4189f1a2ff18108021f8ec43ff3c882bda5335933bb2c4a75dec5b70432be",
    ),
    RETRY_REVISION: (
        "0a175819189bd61180213a3d06e48a42d0605ee731a833aa2cbef74eeee3bdb9",
        "70ef3344104743a5e5e8087f913aebbfcc97b3326fcbe356bf20866d66773096",
    ),
    CREDITS_REVISION: (
        "dba173105b91727cd51cce5dbf31b2037e9c5e5afc424178aef29235ba06e651",
        "e705f5ed44373066984a2ce57a2a9ef064f02e45ae51cd75d50e7df975b4c128",
    ),
    PORTAL_REVISION: (
        "dc16809abfe2344be8dba563477bff70ec3c55d60d1e05242f1ef1bc6719dc46",
        "88dfca748d62c38f08cf8f831767fcfb07e56fb8f4aeae07e77291db49a01774",
    ),
    REVISION: (INPUT_SHA, BUILD),
    "bb98cf11ca2b64e9f710f77fe8d7f1dbee013170": (
        "6673478e50ba184f5f952aa28dd0dcc449325ff178c6812be82780c7bce763c3",
        "ee892033564135b742b8831c0f374ade1af5578aa8ece319e9518a1a21213cdb",
    ),
}
DRIVERS = """performance/linux.py performance/session.py performance/x11.py performance/observations.py
portal-dialog/flatpak_fixture.py portal-dialog/runtime_pin.py prototype/flatpak/gnome_trial.py
prototype/flatpak/menu_grid.js prototype/flatpak/menu_repair.py prototype/worker_flow.py
prototype/gnome_desktop.py prototype/sync_flow.py prototype/immich_server.py
prototype/first_profile_start.py prototype/gnome_named_mirror.py""".split()


def driver_revision(revision):
    require(revision in PACKAGES, "Select a reviewed x64 menu package")
    if revision in CURRENT_REVISIONS:
        return revision
    if revision in PRIVATE_REVISIONS:
        return LOCAL_DRIVER
    matched = (PORTAL_REVISION, CREDITS_REVISION, RETRY_REVISION, CONFIRM_REVISION,
               DRIVE_REVISION, REMOVAL_REVISION, PEER_REVISION, TRAY_REVISION, RENDER_REVISION,
               REDRAW_REVISION, RETAINED_REVISION, HIDDEN_REVISION, DISCONNECT_REVISION)
    return revision if revision in matched else REVISION


def source(name, revision=REVISION):
    return subprocess.check_output(["git", "--no-replace-objects", "show",
                                    f"{driver_revision(revision)}:tools/rust-qa/{name}"], cwd=ROOT)


def checks(revision):
    require(revision in PACKAGES, "Select a reviewed x64 menu package")
    if revision in PRIVATE_REVISIONS:
        return private_root()/"checks"
    if revision == DISCONNECT_REVISION:
        collection = "local-1217"
    elif revision in (DRIVE_REVISION, REMOVAL_REVISION, PEER_REVISION, TRAY_REVISION, RENDER_REVISION,
                    REDRAW_REVISION, RETAINED_REVISION, HIDDEN_REVISION):
        collection = "local-1216"
    elif revision in (PORTAL_REVISION, CREDITS_REVISION, RETRY_REVISION, CONFIRM_REVISION):
        collection = "local-1215"
    else:
        collection = "local-1214"
    return CHECKS.parents[2]/revision/collection/"checks"


def package_inputs(revision):
    """Authenticate the selected live host record before using any deployment details."""
    directory = checks(revision)
    if revision in PRIVATE_REVISIONS:
        original = directory/"menu-live2/inputs.json"
        bundle = directory.parent/"flatpak"/BUNDLE.name
    else:
        original = directory/INPUTS.relative_to(CHECKS)
        bundle = directory.parent/BUNDLE.relative_to(CHECKS.parent)
    expected, build = PACKAGES[revision]
    data = original.read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, "Review the original live menu inputs")
    inputs = json.loads(data)
    pin, = inputs["bundles"]
    require(inputs["mode"] == "menu-repair" and pin["coldMenu"] is False
            and pin["revision"] == revision and pin["name"] == bundle.name
            and sha(bundle.with_name("build.json")) == pin["receiptSha256"] == build
            and sha(bundle) == pin["sha256"], "Unexpected menu package")
    return inputs, original, bundle


def compile_keymaps(directory, library):
    class Names(ctypes.Structure):
        _fields_ = [(name, ctypes.c_char_p) for name in ("rules", "model", "layout", "variant", "options")]

    lib = ctypes.CDLL(str(library))
    ptr = ctypes.c_void_p
    lib.xkb_context_new.argtypes = [ctypes.c_int]
    lib.xkb_context_new.restype = ptr
    lib.xkb_context_include_path_append.argtypes = [ptr, ctypes.c_char_p]
    lib.xkb_keymap_new_from_names.argtypes = [ptr, ctypes.POINTER(Names), ctypes.c_int]
    lib.xkb_keymap_new_from_names.restype = ptr
    for unref in (lib.xkb_context_unref, lib.xkb_keymap_unref):
        unref.argtypes = [ptr]
        unref.restype = None
    # XKB_CONTEXT_NO_DEFAULT_INCLUDES | XKB_CONTEXT_NO_ENVIRONMENT_NAMES
    context = lib.xkb_context_new(1 | 2)
    require(context, "Cannot create isolated XKB context")
    try:
        require(lib.xkb_context_include_path_append(context, os.fsencode(directory)), "Missing XKB root")
        for model in (b"pc105", b"pc105+inet"):
            for layout in (b"us", b"de"):
                names = Names(b"evdev", model, layout, b"", b"")
                keymap = lib.xkb_keymap_new_from_names(context, ctypes.byref(names), 0)
                require(keymap, f"Cannot compile guest evdev keymap for {model} {layout}")
                lib.xkb_keymap_unref(keymap)
    finally:
        lib.xkb_context_unref(context)


def verify_desktop(directory, medium):
    files = json.loads((medium/"rpm.json").read_bytes())["files"]
    desktop_inputs(files)
    check_launchers(directory)
    library = Path("/usr/lib64/libxkbcommon.so.0").resolve(strict=True)
    require(sha(library) == files[str(library)][1], "Different local XKB implementation")
    xkb = directory/XKB[1:]
    require((directory/"usr/share/X11/xkb").resolve(strict=True) == xkb, "Unresolved XKB link")
    for path in entries(xkb):
        require(path.resolve(strict=True).is_relative_to(xkb), "External XKB input")
    compile_keymaps(xkb, library)


def verify_inputs(media_hash, consume=None, *, revision=REVISION, medium_name=MEDIA.name):
    if revision in PRIVATE_REVISIONS or medium_name in PRIVATE_MEDIA:
        expected = ((CURRENT_MEDIUM, CURRENT_MEDIA_SHA) if revision in CURRENT_REVISIONS
                    else (PRIVATE_MEDIUM, LOCAL_MEDIA_SHA))
        require(revision in PRIVATE_REVISIONS and (medium_name, media_hash) == expected,
                "Select the reviewed private desktop medium and application together")
    medium = medium_directory(medium_name)
    require(medium.resolve(strict=True) == medium and not (medium/"media.json").is_symlink()
            and sha(medium/"media.json") == media_hash, "Select the reviewed local media receipt")
    record = json.loads((medium/"media.json").read_bytes())
    require(record.get("fullCheck", {}).get("strict") is True, "Missing full image comparison")
    inputs, _, _ = package_inputs(revision)
    require(record["revision"] == REVISION and record["runtime"] == inputs["runtime"],
            "Unexpected desktop media or runtime")
    def checked_tree(root):
        verify_desktop(root, medium)
        if consume is not None:
            consume(root)

    verify_medium(medium, record, checked_tree)
    return record


def seed(directory, trial, media, revision=REVISION):
    pins, original, bundle = package_inputs(revision)
    directory.mkdir()
    (directory/"trial-id").write_text(trial+"\n")
    (directory/"guest-kind").write_text("fedora-cloud\n")
    (directory/"meta-data").write_text(f"instance-id: iid-{trial}\nlocal-hostname: ifw-menu\n")
    (directory/"network-config").write_text("version: 2\nethernets: {}\n")
    (directory/"user-data").write_text(f"""#cloud-config
{fedora.USERS}
ssh_pwauth: false
runcmd:
  - [ mkdir, -p, /mnt/ifw ]
  - [ mount, -o, ro, LABEL=cidata, /mnt/ifw ]
  - [ bash, /mnt/ifw/boot.sh ]
power_state:
  mode: poweroff
  delay: now
  timeout: 60
""")
    for filename in ("boot.sh", "guest.py", "relay.py", "fedora.py"):
        shutil.copyfile(HERE/filename, directory/filename)
    shutil.copyfile(original, directory/"inputs.json")
    shutil.copyfile(bundle, directory/bundle.name)
    require(sha(directory/"inputs.json") == PACKAGES[revision][0]
            and sha(directory/bundle.name) == pins["bundles"][0]["sha256"],
            "The copied guest inputs changed")
    for name in DRIVERS:
        target = directory / "drivers" / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(source(name, revision))
    for name, value in {**pins["helpers"], "gnome_trial.py": pins["observer"]}.items():
        require(sha(directory/"drivers/prototype/flatpak"/name) == value, name)
    (directory/"system.sha256").write_text(media["system"] + "  /dev/vdc\n")
    lines = [sha(f)+"  "+str(f.relative_to(directory))+"\n" for f in sorted(entries(directory)) if f.is_file()]
    (directory/"inputs.sha256").write_text("".join(lines))


APP = "io.github.voltkraft.immich-folder-watch"
INSTALL = "/tmp/home/.local/share/flatpak"
REF = f"app/{APP}/x86_64/master"
EXPORT = f"{INSTALL}/exports/share/applications/{APP}.desktop"
DATA = f"/tmp/home/.var/app/{APP}/data"


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def positive(value):
    return type(value) is int and value > 0


def grid(state, present):
    require(state["overview"] is True and state["gridMapped"] is True and state["stopped"] is True
            and state["windows"] == [] and state["icon"] is present and state["mapped"] is present
            and state["entries"] == ([EXPORT] if present else [])
            and state["desktop"] == (EXPORT if present else None), "Inconsistent exported menu state")


def inspect_profile(result, counts):
    require(result["retainedOnUninstall"] is True and result["beforeRepair"] == result["finalProfile"]
            and result["profile"] == DATA+"/immich-folder-watch-prototype"
            and result["photo"] == DATA+"/Synthetic camera/menu.png"
            and digest(result["databaseBeforeRepair"]) and digest(result["databaseBeforeUninstall"]),
            "Wrong retained profile")
    snapshot = result["finalProfile"]
    identities = snapshot["identity"]
    require(set(identities) == {"immich-folder-watch-prototype", "active", "config.yaml", "sync-state.db", "menu.png"}
            and all(len(pair) == 2 and all(positive(v) for v in pair) for pair in identities.values())
            and len({tuple(pair) for pair in identities.values()}) == 5, "Invalid profile identities")
    state = snapshot["state"]
    require(digest(state["yaml"]) and state["databaseInode"] == identities["sync-state.db"][1],
            "Unexpected database identity")
    rows, clocks = state["rowsAndClocks"]
    (row_id, name, asset, size), = rows
    (account, timestamp), = clocks
    when = datetime.fromisoformat(timestamp)
    require(positive(row_id) and row_id == 1 and name == "menu.png" and positive(size)
            and digest(account) and when.utcoffset() == timedelta(0) and when.year >= 2026,
            "Missing upload row or account clock")
    original, = result["transfers"]
    checksum = snapshot["photoSha256"]
    require(uuid.UUID(asset).int and str(uuid.UUID(asset)) == asset and digest(checksum)
            and original == dict(method="POST", name=name, id=asset, sha256=checksum, status=201, result="created"),
            "Unexpected uploaded photo")
    upload = dict(id=asset, sha256=checksum, bytes=size, status=201)
    require(counts == dict(uploads=1, originals=2, upload=upload, readbacks=[dict(upload, status=200)]*2),
            "Host transfers differ from retained original")


def inspect_result(result, counts, revision=REVISION):
    try:
        inspect_live_result(result, counts, revision)
    except (KeyError, TypeError, IndexError, AttributeError, ValueError, OverflowError) as error:
        raise ValueError(f"Invalid live menu report ({type(error).__name__})") from None


def inspect_live_result(result, counts, revision=REVISION):
    pid = result["shellPid"]
    require(result["passed"] is True and result["mode"] == "menu-repair"
            and result["gnome"].startswith("GNOME Shell 51.") and type(result["exportWatchErrno"]) is int
            and result["exportWatchErrno"] == 0 and result["menuObservation"] == "live-refresh"
            and result["liveMenuRefreshVerified"] is True and positive(pid)
            and positive(result["afterUninstallShellPid"]) and pid == result["afterUninstallShellPid"]
            and result["action"] == "GNOME Shell AppIcon.activate(1)" and result["visualClick"] is False
            and result["displayManagerLogin"] is False, "Missing live GNOME 51 Shell")
    inputs, _, _ = package_inputs(revision)
    pin, = inputs["bundles"]
    deployment = dict(commit=pin["commit"], revision=revision, images=pin["images"],
                      location=f"{INSTALL}/{REF}/"+pin["commit"])
    require(result["first"] == result["afterRepair"] == deployment and "fixture:"+REF in result["repair"],
            "Unexpected Flatpak deployment")
    bus = result["bus"]
    require(bus["address"] == "unix:path=/tmp/flatpak-launch-bus" and bus["activatable"] == ["org.freedesktop.DBus"]
            and re.fullmatch("[a-f0-9]{32}", bus["bus_id"])
            and re.fullmatch(r"/run/user/0/doc/[^/]+/isolated camera", result["directoryGrant"]), "Private launch bus")
    grid(result["beforeInstall"], False)
    grid(result["afterUninstall"], False)
    first, repaired = result["sessions"]
    exported = first["exported"]
    require(exported == repaired["exported"] and exported["path"] == EXPORT
            and exported["originalSha256"] == pin["entrySha256"] and digest(exported["sha256"]),
            "Different desktop export")
    owners = {pid}
    for session in (first, repaired):
        grid(session["initial"], True)
        grid(session["second"], True)
        owner = session["owner"]
        require(owner["images"] == pin["images"] and owner["commit"] == pin["commit"]
                and re.fullmatch(re.escape(APP)+r"\.Prototype\.p[0-9a-f]{16}", owner["busName"])
                and owner["busName"] == first["owner"]["busName"]
                and session["resumed"] == {k: v for k, v in owner.items() if k != "summary"},
                "Wrong editor or worker")
        for role in ("editor", "worker"):
            require(re.fullmatch(r"[1-9][0-9]*", owner[role]) and int(owner[role]) not in owners,
                    "Expected distinct positive editor and worker PIDs")
            owners.add(int(owner[role]))
    require(re.fullmatch(r"0 uploaded\s+·\s+0 downloaded\s+·\s+1 unchanged\s+·\s+0 pending\s+·\s+0 failed",
                         repaired["owner"]["summary"]), "Unexpected repaired transfer summary")
    inspect_profile(result, counts)


def fixture(driver):
    spec = importlib.util.spec_from_file_location("immich_server", driver)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    docker_config = driver.parents[3]/"docker-config"
    docker_config.mkdir(mode=0o700)
    os.environ.update(DOCKER_CONTEXT="default", DOCKER_CONFIG=str(docker_config))
    endpoint = subprocess.check_output(["docker", "context", "inspect", "default", "--format",
                                        "{{.Endpoints.docker.Host}}"], text=True).strip()
    require(endpoint == "unix:///var/run/docker.sock", "Local disposable server required")
    for image in (module.SERVER, module.REDIS, module.DATABASE):
        subprocess.run(["docker", "image", "inspect", image], check=True, stdout=subprocess.DEVNULL)
    return module.disposable_server(low_memory=True)


def check_completion(output, trial):
    console = output/"console.log"
    if console.is_file():
        require(b"SQUASHFS error" not in console.read_bytes(), "Guest reported a SquashFS read error")
    marker = output/"complete"
    require(marker.is_file() and marker.read_text().strip() == trial,
            f"Missing or invalid guest completion marker in {output.name}. "
            "Inspect guest.log, gnome-shell.log and console.log before retrying.")
    require(f"IFW-MENU-UNMOUNTED-{trial}".encode() in (output/"console.log").read_bytes(),
            "Guest did not confirm unmount of the result disk")
    for name in ("inputs.json", "result.json"):
        require((output/name).is_file(), f"Missing guest report {output.name}/{name}")


def recover_reports(output, evidence):
    for name in ("guest.log", "inputs.json", "result.json", "last-grid.json", "gnome-shell.log",
                 "fedora.json", "session.json", "complete"):
        subprocess.run(["debugfs", "-R", f"dump /{name} {name}", evidence], cwd=output, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run_guest(boot, host, port, api, counts, output, evidence):
    failure = []
    trace = []

    def pump():
        try:
            relay.forward(host, api, counts, trace)
        except Exception as error:
            failure.append(type(error).__name__)
        finally:
            relay.disconnect(host)

    worker = threading.Thread(target=pump, daemon=True)
    worker.start()
    try:
        # The synchronous boot callback waits for the guest to stop, even on timeout.
        boot()
    finally:
        port.close()
        worker.join(timeout=1)
        if worker.is_alive():
            relay.disconnect(host)
            worker.join(timeout=17)
        recover_reports(output, evidence)
        if output is not None:
            (output/"relay.json").write_text(json.dumps(trace, indent=2)+"\n")
        if worker.is_alive() or failure:
            raise RuntimeError("Immich relay failed. Inspect the recovered guest reports.") from None


def launch(output, build, receipt, trial):
    medium = medium_directory(receipt["medium"])
    require(platform.machine() == "x86_64" and Path("/dev/kvm").is_char_device(), "Local x64 KVM required")
    require(Path.home() == Path(pwd.getpwuid(os.getuid()).pw_dir) and SLOT["SLOT"].parent.is_dir(),
            "Use the normal account and existing shared guest slot")
    require(receipt["guest"] == "fedora-cloud", "Expected a Fedora Cloud guest")
    base = FEDORA/fedora.IMAGE
    require(base.resolve(strict=True) == base and sha(base) == receipt["baseSha256"], "Guest base changed")
    subprocess.run(["qemu-img", "check", "-f", "qcow2", base], check=True)
    metadata = json.loads(subprocess.check_output(["qemu-img", "info", "--output=json", "-f", "qcow2", base]))
    require("backing-filename" not in metadata and metadata["format"] == "qcow2", "No backing image permitted")
    require(metadata["virtual-size"] == fedora.VIRTUAL, "Different Fedora base capacity")
    disk, evidence = build/"root.qcow2", build/"results.ext4"
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", base, disk, "8G"], check=True)
    with evidence.open("xb") as stream:
        stream.truncate(128*1024**2)
    subprocess.run(["mkfs.ext4", "-q", "-L", "IFWMENU", evidence], check=True)
    counts = relay.observations()
    with ExitStack() as stack:
        host, port = socket.socketpair()
        stack.enter_context(host)
        stack.enter_context(port)
        cmd = ["qemu-system-x86_64", "-machine", "q35,accel=kvm", "-cpu", "host", "-smp", "3", "-m", "4096",
               "-smbios", "type=1,product=IFW-Menu-QA,serial="+trial,
               "-nic", "none", "-display", "none", "-monitor", "none", "-serial", "stdio", "-no-reboot",
               "-cdrom", "inputs.iso", "-drive", "file=root.qcow2,format=qcow2,if=virtio",
               "-drive", "file=results.ext4,format=raw,if=virtio",
               "-drive", f"file={medium/'system.sqfs'},if=virtio,format=raw,readonly=on",
               "-chardev", f"socket,id=menu,fd={port.fileno()}", "-device", "virtio-serial-pci",
               "-device", "virtserialport,chardev=menu,name=org.ifw.menu"]
        args, slot = stack.enter_context(SLOT["_locked_args"](cmd, SLOT["SLOT"]))
        _, api = stack.enter_context(fixture(build/"seed/drivers/prototype/immich_server.py"))
        log = stack.enter_context((output/"console.log").open("xb"))

        def boot():
            subprocess.run(args, cwd=build, pass_fds=(slot, port.fileno()), stdin=subprocess.DEVNULL,
                           stdout=log, stderr=subprocess.STDOUT, timeout=600, check=True)

        run_guest(boot, host, port, api, counts, output, evidence)
    check_completion(output, trial)
    require((output/"fedora.json").is_file(), "Missing Fedora guest boot record")
    observed = json.loads((output/"fedora.json").read_bytes())
    fedora.validate_guest(observed, trial)
    if observed["launcher"].startswith("/mnt/desktop/"):
        require(observed["launcherSha256"] == json.loads((medium/"rpm.json").read_bytes())["files"]["/usr/bin/bwrap"][1],
                "Different Fedora Bubblewrap executable")
    require((output/"session.json").is_file(), "Missing Fedora login session")
    session = json.loads((output/"session.json").read_bytes())
    fedora.validate_session(session, observed)
    receipt.update(fedora=observed, session=session)
    revision = receipt["revision"]
    require(sha(output/"inputs.json") == PACKAGES[revision][0], "Guest inputs mismatch")
    inspect_result(json.loads((output/"result.json").read_bytes()), counts, revision)
    receipt.update(transfers=counts, result=sha(output/"result.json"))


def checked_launch(output, build, receipt, trial):
    try:
        launch(output, build, receipt, trial)
    finally:
        after = verify_inputs(receipt["media"], revision=receipt["revision"], medium_name=receipt["medium"])["fullCheck"]
        (output/"media-after.json").write_text(json.dumps(after, indent=2)+"\n")
        require(after == receipt["mediaBefore"], "Different image contents after boot")
        require(fedora.authenticate(FEDORA) == receipt["base"], "Fedora base changed after boot")
    receipt.update(verified=True, mediaAfter=after)
    (output/"verified.json").write_text(json.dumps(receipt, indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media-sha256", required=True)
    parser.add_argument("--medium", choices=MEDIA_NAMES, default=MEDIA.name)
    parser.add_argument("--revision", choices=sorted(PACKAGES), default=REVISION,
                        help="Select the reviewed x64 application and its matching test scripts")
    parser.add_argument("--fedora-cloud", action="store_true", required=True, help="Use the signed Fedora 45 Cloud Generic image")
    parser.add_argument("--launch", action="store_true", help="Acquire the shared slot and run the installed application")
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    require(1 <= args.attempt <= 99 and __debug__, "Expected an attempt from 1 to 99 and enabled assertions")
    os.umask(0o077)
    area = checks(args.revision)/MEDIA.parent.name
    output = area / (("run" if args.launch else "preflight")+f"-{args.attempt:02}")
    media = verify_inputs(args.media_sha256, revision=args.revision, medium_name=args.medium)
    output.mkdir(mode=0o700, parents=True)
    trial = uuid.uuid4().hex
    receipt = dict(trial=trial, media=args.media_sha256, medium=args.medium, guest="fedora-cloud",
                   base=fedora.authenticate(FEDORA),
                   baseSha256=fedora.IMAGE_SHA, revision=args.revision, driverRevision=driver_revision(args.revision),
                   liveInputsSha256=PACKAGES[args.revision][0], buildSha256=PACKAGES[args.revision][1],
                   mediaBefore=media["fullCheck"], verified=False)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        build = Path(temp)
        seed(build/"seed", trial, media, args.revision)
        shutil.copyfile(build/"seed/inputs.sha256", output/"inputs.sha256")
        subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "cidata", "-J", "-r",
                        "-o", build/"inputs.iso", build/"seed"], check=True)
        receipt.update(seed=sha(build/"inputs.iso"), inputs=sha(output/"inputs.sha256"))
        (output/"prepared.json").write_text(json.dumps(receipt, indent=2)+"\n")
        if args.launch:
            checked_launch(output, build, receipt, trial)
    print(output)


if __name__ == "__main__":
    main()
