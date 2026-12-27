"""Public Fedora and signed Flathub inputs for a disposable Workstation login check."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MENU = HERE.parent/"menu-guest"
sys.path.insert(0, str(MENU))
import fedora
import media
from media import require, sha

spec = importlib.util.spec_from_file_location("menu", MENU/"run.py")
menu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(menu)

AREA = media.CHECKS/"login-guest-prepare-01"
ISO = "Fedora-Workstation-Live-45-1.4.x86_64.iso"
ISO_BYTES = 2925092864
ISO_SHA = "68338c6bfe4f0d64151f2e47efe9f44a8855ad05b460e56b844fb3fa2c9a3beb"
SUMS = "Fedora-Workstation-45-1.4-x86_64-CHECKSUM"
SUMS_SHA = "80be9292d57af1cfff6773d04f5a96c26d4505e64e186c33330b1b9123a8037c"
KEY = menu.FEDORA/"fedora45.gpg"
REPO = Path("/var/lib/flatpak/repo")
TRUST = REPO/"flathub.trustedkeys.gpg"
TRUST_SHA = "c504fa5dc891df6cfcc10021dd9addf08459007f1787f40b9c6fd3c7e58416ea"
# ISO 9660 LBAs from xorriso -find /boot/x86_64/loader -type f -exec report_lba
BOOT = {"linux": (137472, 19024232, "3de692df9e8d14d8dc3c0d935ec4c04fbe9231d8bdc18aeda1b6f0e20c7a1d1c"),
        "initrd": (3312, 274759544, "4fb79f13f612e75b1ea1f5a8d9db097ff35c1b9dc1ceb5fdb2b0e58c6272cde4")}
RUNTIME_DIR = AREA/"bundles"


# Only reviewed x64 build.json and .flatpak hashes, indexed by full Git revision.
# The Workstation, Flathub runtime commits and observer sources stay fixed.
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
SESSION_REVISION = "bcb582c189ec9a4f81e98ce75241614e716cdd5d"
DOCUMENTS_REVISION = "6db1b8ece884a478711654c55f791936b1730699"
PATHS_REVISION = "56a250079d0ebbe4f2751c9714648ad801ea706e"
STOP_REVISION = "07e3a7efc245916cccf2236985b6cb91d56fd93c"
PAIRED_REVISION = "af03720db80a6bea63d3183c8def3a8851b4f468"
RUNTIME_REVISION = "c77a5a00379ad3899d7860458a85ad81f07f77d2"
DIVISION_REVISION = "35097ab0763ca096a4f72f31693caed26507bf6c"
DATABASE_REVISION = "6860e9607a6d1a4e52ca5ead4f8699ad35b927c0"
NAMED_REVISION = "e2845a6cfe4b4f342c2170cfa41317ab2933a243"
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
PRIVATE_REVISIONS = (LOCAL_REVISION, RECOVERY_REVISION, MAPPING_REVISION, BUSY_REVISION,
                     INCOMPLETE_REVISION, BATCH_REVISION, PROFILE_REVISION, WAL_REVISION,
                     SEPARATION_REVISION, HANDOFF_REVISION, PUBLICATION_REVISION, REGISTRATION_REVISION,
                     STATUS_REVISION)
LOCAL_RUNTIME_RECEIPT = "4c749c8ccb76b941edf1a6ca440be45e0fa87eee83556b611a44b7bc12cedfbb"
LOGOUT_REVISIONS = (DISCONNECT_REVISION, SESSION_REVISION, DOCUMENTS_REVISION, PATHS_REVISION, STOP_REVISION,
                    PAIRED_REVISION, RUNTIME_REVISION, DIVISION_REVISION, DATABASE_REVISION, NAMED_REVISION,
                    *PRIVATE_REVISIONS)
PACKAGES = {
    STATUS_REVISION: (
        "86b15ce8456c415ec9ce179b4798575a55acef9116d062942a43b02a29655ebd",
        "7b62c54ccea099f4ad49da845bb574e05df45c52cdb4502ed4d5b1e89400b4d9",
    ),
    REGISTRATION_REVISION: (
        "4c0d17fd05ff5f035cebbda1bffbf0889cd31955a4ae0f5516ccb46751562380",
        "217532269f1acd85da573096998321f55778cedea2c7c99e479ca17eb2757eea",
    ),
    PUBLICATION_REVISION: (
        "e8e9f0e226cddcb8226bc686e7c361250bcaf9d345b3574fa752841d4c00deae",
        "fffe638f8319119c3559cbbd78a5cc1cdf2ac0b04f9c33cf2157eb34964e5faf",
    ),
    HANDOFF_REVISION: (
        "c796e22f12b890ab6da0a8f6f2bd825989dbd8184a06eeaa5afa61b2eaed4eff",
        "a4e0ecec15e06058d2d4f3a2102c507ea91152434351eb0b14489a867f3974b8",
    ),
    SEPARATION_REVISION: (
        "202b11be7f6b26f6540cbac5a792bbafb9bdd2abadaa47e2a8d44d3bc2c1a56c",
        "8864e32758dbfc4006d492c4ef60e5c7557885fd0cf73de11217dc7317fa8f2e",
    ),
    WAL_REVISION: (
        "c403835e2f5bee44488d0386c7dc5babe84bd76fd5c1c826e07c2373f2a99b86",
        "97794b6540b274d9e5970a8794574cd082c6fd953b7278399abad98ee0334a07",
    ),
    PROFILE_REVISION: (
        "5942339a694ebc90b5c6e230133ff76c721d582259fc36e87d7d8eccb205d4d8",
        "3228817dd30548796f8501ea25a132f435896e251a35c4f93232390fc08fdadb",
    ),
    BATCH_REVISION: (
        "66c60b206f866aee0ca0cf153835fa45f4c2422ac5d2b2739c0a30f95425bc55",
        "05cae82b6d10a037db0f9c3e577fb2798100a53f689ee3998451c04b4640deee",
    ),
    INCOMPLETE_REVISION: (
        "a3f2fdc8bb60d5c2ae78c6c99bccd41a4cb7bf67e47f71fe4da5c7a239986169",
        "a07747d242392fc36776b195d713966a190411d6e258f59b0c1c96b2fa9e7096",
    ),
    BUSY_REVISION: (
        "2cc7864612de6bfad5a55b233047117986f40d421962c346e9147c09876f9084",
        "8389f48577840c31ce0bc7177aabef47f43a1414bceb9affeb41c9b605b3b6e9",
    ),
    MAPPING_REVISION: (
        "a5d6b178a79cfac1afac05922807e3f92890c4e4cd84f3fcbaffa8c9f7c9f27a",
        "7198344cce226baf180d4edb43593330b41829821dbb18261461bc5877e93421",
    ),
    RECOVERY_REVISION: (
        "ddf79d6c0ec4ecb031603ad774d40ad88ce2cf0163353e5c209fb27369bbb793",
        "561e3c52417636030a6feb0cd59d7f8097218c149ba3aff2b0325091653dd7d9",
    ),
    LOCAL_REVISION: (
        "7e9804301ef77e32668bd184e74543f151357af35c12c1d1e313eb2f14ff5ff9",
        "1b5f8873dd6d00a6b173204627a4ea78e60f15cdb26b0a4227df62dd66d3de2b",
    ),
    NAMED_REVISION: (
        "33452c892a73844b012d4e565f8b6dace97222bf3f5dec8f62c200431a7b4bb8",
        "307239585e618e20ad6657d302e8837bb1495e55fcb9dd705c0526fb10346713",
    ),
    DATABASE_REVISION: (
        "e890248b271bb0f85412253b2df3afc080d593c56d59819190e094f7db5795ab",
        "0933d83a812a5a1d583b2c9fe12780e06f951b34fe50c9345674f8a30e9b3f3c",
    ),
    DIVISION_REVISION: (
        "bb0a8c1b7beddbf34bf58870b21232cef69d7222fcf87c0219e90c249b2da3aa",
        "a5466d8bdc8e28b6f0396ee60380fe67aad08f2cca627529638ab7f358fbfcb5",
    ),
    RUNTIME_REVISION: (
        "c219166ae69e5a94572768148aae0f38de87005f738e3fc2ed7a8c4105631eb7",
        "eeab3d699a691412b0906d188ff7699bb3b3703378c348fdb3af1bb7997c4d87",
    ),
    PAIRED_REVISION: (
        "11fc058a978f6381dd0e284254734104fd8980fcfb6071d14964cab03d8b91c5",
        "dbc461969079482aee13836694d2dca7a797599e423c5319806c01ee47f8529b",
    ),
    STOP_REVISION: (
        "8cacbd4de654d40915e564479139d37e72978320c03aaf4eab11f8bade525009",
        "6bc6044430d86c8b5d80c4b2dfeaa5e61fb2bf44dfd7e99a7be89767cb086f97",
    ),
    PATHS_REVISION: (
        "2e43d3ae4e0882c45f01522320b371dc3cce921b96f868ceb36502e71d25169f",
        "1d845ee86c22cc83a1a4c11f1e26718bd870e7295326473ceed1c045a4974a8e",
    ),
    DOCUMENTS_REVISION: (
        "32e066b48d730678f6cae2d4d2516b5d26bbf66aed733fbb5df12cb3ad9ca2b6",
        "56a5807b54f00aefa071efa3210104e50f4cf70cd94fa78cf28e0b71c345737a",
    ),
    SESSION_REVISION: (
        "542954a8d1bfcd7013899836864d983ee4e435fb79f1a76a370bc3fa55131ffc",
        "45f3c0d5097472dad79243e6e0475d6626529581f354c4b37f8bd8949a1e954c",
    ),
    DISCONNECT_REVISION: (
        "901894dee7d810ea50956e7ac067c9cad2e831df682a213dff36c8594f913686",
        "2e0ec35770afd2990249e57df359487a0bcecf917552e2ae40fadc3f73e8e0c6",
    ),
    HIDDEN_REVISION: (
        "4995a48b062c7880dadcc7ece278826844e58f95347ef6420580d6874bd2de76",
        "2f89b3109654f71ab628b5cb7e1a855cc714b404fd38d339410fd1f39a6f7095",
    ),
    RETAINED_REVISION: (
        "109fe2dc509fb0b064e728aabed3bbbc07df78118bdafec7d4732a0a5a1a7cf5",
        "9af5cfd47c68c7a425b17b41fb10ec57a6fcd79da33326423b3d461c0e24efbb",
    ),
    REDRAW_REVISION: (
        "11e087397a5dee920ad2e72d7bda12496cd3a54a400a78dc53b0f5e66a7a8b19",
        "2c886bd28ca85282fb9f80dcc15b01e19dddbb161929473e38f46fe33beb18e0",
    ),
    RENDER_REVISION: (
        "786bf3aa3e51e227794e4310d49fed4b24869d0da6ad7f21b21e30816d71feb3",
        "e4325ce8890c39c2f19e44c6af7766419680b435ad4cd81b96ab46762e87951c",
    ),
    TRAY_REVISION: (
        "c986b9c5be19860a5c799966e1b8216ef3b8a8ef95b108f18c4928e2251c125e",
        "8458d5d47e6f345242fbc1e377b34c680a2e87087c1285851508db18080505d0",
    ),
    PEER_REVISION: (
        "33138f18d7e00dbf49358a9382c5a4da5b3a6b2f1b5ddff7a0dd18c08175b0fa",
        "24f6d5a4c03853f062f60832bec6ccfdf9fc4247ddb6b815320109e5af9adb7c",
    ),
    REMOVAL_REVISION: (
        "4b8ba518b789b3592da2c7de0bed3cd8d10baff822da46dc4ac85824afdd8d99",
        "e90cba96724be58cd90186e1a5889c81e3027bb66f15bfefb11320c2185ad353",
    ),
    DRIVE_REVISION: (
        "5c3983b6cfd3ef3c54283f111354ffbf949dfd05be4f5f3752de1e6a979c2902",
        "7c6a3fbcf9594b926e5409f640856aa26b6953dceb7920827c025afac6a976ae",
    ),
    CONFIRM_REVISION: (
        "f8f4189f1a2ff18108021f8ec43ff3c882bda5335933bb2c4a75dec5b70432be",
        "311210d53929074909723cbfc22b044264540abdd57a291784618078dd3bd3a7",
    ),
    RETRY_REVISION: (
        "70ef3344104743a5e5e8087f913aebbfcc97b3326fcbe356bf20866d66773096",
        "45301a04a5630fbee400aea4c730b23e0c6f226813e3bab0370fb9d2bb7c7b41",
    ),
    CREDITS_REVISION: (
        "e705f5ed44373066984a2ce57a2a9ef064f02e45ae51cd75d50e7df975b4c128",
        "b99551aa7f256652439177cce97d0bfbb7717364c05ecca941d6133fb527f2d8",
    ),
    PORTAL_REVISION: (
        "88dfca748d62c38f08cf8f831767fcfb07e56fb8f4aeae07e77291db49a01774",
        "a4375f1f4d18ccc78aab7f8e096b4e567c50a1e1622884e1b216dd05fd230eaa",
    ),
    media.REVISION: (media.BUILD, "3ec6371048fd0080380035f2abd10755313c4f9f73458564f33622b985d8dbbc"),
    "bb98cf11ca2b64e9f710f77fe8d7f1dbee013170": (
        "ee892033564135b742b8831c0f374ade1af5578aa8ece319e9518a1a21213cdb",
        "b23d89f96ba100ab39cc80a826bed5e9d315c71c4117974a006f0757a2c61d4b",
    ),
}


def checked(path, expected):
    require(path.is_file() and path.resolve(strict=True) == path and sha(path) == expected, path.name)


def private_root():
    root = Path(os.environ.get("IFW_LOGIN_PACKAGE_ROOT", ""))
    require(root.is_absolute() and not root.is_relative_to(media.ROOT), "Use a private build outside the checkout")
    for path in (root, root/"checks", root/"checks"/AREA.name):
        require(path.is_dir() and path.resolve(strict=True) == path and path.stat().st_uid == os.getuid()
                and not path.stat().st_mode & 0o077, "Expected private login test directories without symbolic links")
    return root


def verify_iso(area=AREA):
    sums, image = area/SUMS, area/ISO
    checked(KEY, fedora.KEY_SHA)
    checked(sums, SUMS_SHA)
    with tempfile.TemporaryDirectory(dir=area) as tmp:
        result = subprocess.check_output(["gpgv", "--homedir", tmp, "--keyring", KEY,
                                          "--status-fd", "1", sums], text=True)
    require(f"[GNUPG:] VALIDSIG {fedora.FINGERPRINT} " in result, "Wrong Fedora signing key")
    for line in (f"# {ISO}: {ISO_BYTES} bytes", f"SHA256 ({ISO}) = {ISO_SHA}"):
        require(sums.read_text().splitlines().count(line) == 1, "Unexpected Fedora release record")
    require(image.stat().st_size == ISO_BYTES, "Incomplete Workstation ISO")
    checked(image, ISO_SHA)


def boot_files(target, area=None):
    with ((area or AREA)/ISO).open("rb") as source:
        for name, (lba, size, expected) in BOOT.items():
            source.seek(lba * 2048)
            with (target/name).open("xb") as dest:
                while size:
                    chunk = source.read(min(size, 1024**2))
                    require(chunk, "Truncated boot input")
                    dest.write(chunk)
                    size -= len(chunk)
            checked(target/name, expected)


def package_record(revision, receipt, size):
    build_hash, expected = PACKAGES[revision]
    app = receipt["metadata"]["Application"]
    require(receipt["revision"] == revision and receipt["ref"] == menu.REF and receipt["experimental"] is False
            and app["name"] == menu.APP and app["command"] == "immich-folder-watch"
            and app["runtime"] == "org.freedesktop.Platform/x86_64/26.08"
            and receipt["bundleSha256"] == expected and receipt["bundleBytes"] == size
            and menu.digest(receipt["commit"]), "Unexpected application, runtime, commit or architecture")
    files = receipt["files"]
    images = {name:files["bin/"+name] for name in (app["command"], app["command"]+"-worker")}
    desktop = files["share/applications/"+menu.APP+".desktop"]
    require(all(map(menu.digest, (*images.values(), desktop))), "Incomplete application receipt")
    return dict(sha256=expected, name=media.BUNDLE.name, revision=revision, commit=receipt["commit"],
                images=images, receiptSha256=build_hash, entrySha256=desktop, coldMenu=False)


def package_directory(revision):
    if revision in PRIVATE_REVISIONS:
        return private_root()/"flatpak"
    if revision == NAMED_REVISION:
        collection = "cloud-50667456778"
    elif revision == DATABASE_REVISION:
        collection = "cloud-50641816357"
    elif revision == DIVISION_REVISION:
        collection = "cloud-50623587776"
    elif revision == RUNTIME_REVISION:
        collection = "cloud-50553290308"
    elif revision == PAIRED_REVISION:
        collection = "cloud-50549451511"
    elif revision == STOP_REVISION:
        collection = "cloud-1219"
    elif revision in (SESSION_REVISION, DOCUMENTS_REVISION, PATHS_REVISION):
        collection = "local-1218"
    elif revision == DISCONNECT_REVISION:
        collection = "local-1217"
    elif revision in (DRIVE_REVISION, REMOVAL_REVISION, PEER_REVISION, TRAY_REVISION, RENDER_REVISION,
                    REDRAW_REVISION, RETAINED_REVISION, HIDDEN_REVISION):
        collection = "local-1216"
    elif revision in (PORTAL_REVISION, CREDITS_REVISION, RETRY_REVISION, CONFIRM_REVISION):
        collection = "local-1215"
    else:
        collection = "local-1214"
    return media.CHECKS.parents[2]/revision/collection/"rust-flatpak-x86_64"


def package(revision):
    require(revision in PACKAGES, "Select a reviewed x64 application pair")
    build_hash, expected = PACKAGES[revision]
    folder = package_directory(revision)
    receipt, bundle = folder/"build.json", folder/media.BUNDLE.name
    checked(receipt, build_hash)
    checked(bundle, expected)
    return bundle, package_record(revision, json.loads(receipt.read_bytes()), bundle.stat().st_size)


def original_inputs():
    checked(menu.INPUTS, menu.INPUT_SHA)
    original = json.loads(menu.INPUTS.read_bytes())
    checked(TRUST, TRUST_SHA)
    for name, expected in media.RUNTIMES.items():
        _, runtime = media.runtime(name, *expected)
        require(runtime == original["runtime"][name], "Different signed runtime")
    return original


def export_runtimes(destination):
    """Export signed commits through a disposable archive, leaving the host repository unchanged."""
    pins = original_inputs()
    destination.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=AREA) as tmp:
        for name, pin in pins["runtime"].items():
            repo = Path(tmp)/name
            cmd = ["ostree", f"--repo={repo}"]
            subprocess.run([*cmd, "init", "--mode=archive"], check=True)
            subprocess.run([*cmd, "pull-local", "--untrusted", REPO, pin["commit"]], check=True)
            subprocess.run([*cmd, "refs", "--create="+pin["ref"], pin["commit"]], check=True)
            subprocess.run(["flatpak", "build-bundle", "--arch=x86_64", "--runtime",
                            f"--gpg-keys={TRUST}", repo, destination/(name+".flatpak"), name, "26.08"], check=True)


def verify_bundles(directory):
    pins = original_inputs()
    result = {}
    for name, pin in pins["runtime"].items():
        bundle = directory/(name+".flatpak")
        require(bundle.resolve(strict=True) == bundle and bundle.is_file(), name)
        # Use the selected temporary filesystem for this readback only.
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)/"verify"
            cmd = ["ostree", f"--repo={repo}"]
            subprocess.run([*cmd, "init", "--mode=archive"], check=True)
            subprocess.run(["flatpak", "build-import-bundle", repo, bundle], check=True)
            require(subprocess.check_output([*cmd, "rev-parse", pin["ref"]], text=True).strip() == pin["commit"],
                    "Different runtime commit")
            subprocess.run([*cmd, "fsck", "--quiet"], check=True)
            # Compare the signed detached metadata with the original Flathub deployment.
            digest = pin["commit"]
            meta = Path("objects")/digest[:2]/(digest[2:]+".commitmeta")
            checked(repo/meta, sha(REPO/meta))
            require(sha(bundle) not in result.values(), name)
            result[bundle.name] = sha(bundle)
    return result
