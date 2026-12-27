use safe_fs::{Directory, FileIdentity};
use sha2::{Digest, Sha256};
use std::{
    ffi::{OsStr, OsString},
    fs::File,
    io::{self, Read, Seek},
    os::{
        fd::{AsRawFd, FromRawFd},
        unix::{
            ffi::OsStringExt,
            fs::{MetadataExt, OpenOptionsExt},
            process::CommandExt,
        },
    },
    path::{Path, PathBuf},
    process::Command,
};

#[path = "handover.rs"]
mod handover;
#[path = "origin.rs"]
mod origin;
#[path = "../flatpak_profile.rs"]
mod profile;

pub(super) fn profile_command(park: bool, confirm_original: bool) -> io::Result<()> {
    if Path::new("/.flatpak-info").try_exists()? {
        return Err(io::Error::other("Run this client on the Linux host."));
    }
    if park {
        handover::park()
    } else {
        handover::restore(confirm_original)
    }
}

pub(super) fn update_imported() -> io::Result<()> {
    if Path::new("/.flatpak-info").try_exists()? {
        return Err(io::Error::other("Run this client on the Linux host."));
    }
    handover::update_imported()
}

const FLATPAK: &str = "/usr/bin/flatpak";
const REF: &str = "app/io.github.voltkraft.immich-folder-watch/x86_64/master";
// Shipping 3.0.4 was signed by 4ED65AC1C14D559C721C7A8B44B33451708EAD7D.
const SHIPPING: &str = "abeebe13b83cc4b8246fb4a8715daddce7f3dd4bf52861ae4ca33b06755104da";
const SHIPPING_IMAGES: &[(&str, &str)] = &[
    (
        "immich-folder-watch",
        "7ab8468b11feaa1876e7cbc68ac0c1116c964d5bd3c4a6bbabdd29c410a19b05",
    ),
    (
        "immich-folder-watch.dll",
        "026341cb1d2d8eb8aa8d3a64ba5107c3315397950ee37f4b497f11ad7c48aa59",
    ),
    (
        "ImmichFolderWatch.Core.dll",
        "22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03",
    ),
];
// Private same-ID candidate built from 4a6d0d9195d29bdf1ce6c05e5e272f0c24cef88f.
const SUCCESSOR: &str = "af4cbfe4a93739d9873bdfcaa157df220a6733e7eda07abb76ce8d44be2370e4";
const BUNDLE_SHA256: &str = "f0324cf2f051b7d66c1b5b2a74f38d5eac70225d97ff666b5c05aaa3809e470f";
const BUNDLE_BYTES: u64 = 21_392_272;
const SUCCESSOR_IMAGES: &[(&str, &str)] = &[
    (
        "immich-folder-watch",
        "0b69a5a2cf9ec387f82bd7914adad2ffcefa2f6de64f6c2f48a2c3a89af11ba7",
    ),
    (
        "immich-folder-watch-worker",
        "c70449e9799a55790d12dae0c1b255ef1776d14f79cf42fe5b3c7a7f022fb262",
    ),
];

#[derive(Clone, Copy)]
struct Package {
    commit: &'static str,
    bytes: u64,
    sha256: &'static str,
    images: &'static [(&'static str, &'static str)],
}

const BUNDLE_PACKAGE: Package = Package {
    commit: SUCCESSOR,
    bytes: BUNDLE_BYTES,
    sha256: BUNDLE_SHA256,
    images: SUCCESSOR_IMAGES,
};
// Includes the installed handover dialog and durable writer lease from a75c82dc.
const PROFILE_PACKAGE: Package = Package {
    commit: "aa8a8822c5d41b043d263283965e183af92b96391ab67b91382fbbfffa14c7d7",
    bytes: 21_395_176,
    sha256: "783fae6e1c430d9f0536a28ffdf17583663fca6d9f1fae675925b31293620880",
    images: &[
        (
            "immich-folder-watch",
            "9b491d3bbf3521dda01002b959b1386f6ed00b24136f474eefa88cab56e53390",
        ),
        (
            "immich-folder-watch-worker",
            "dd9fa5082008fbb98cc581fcd581b3d5a606d157f670e51840033fb19b5742c9",
        ),
    ],
};

// Direct signed-origin import, including registered login, from d5d06cb0.
const D5D06CB0_PROFILE_PACKAGE: Package = Package {
    commit: "33e9016ba963a9f051306e394189cd14f980b66ac496ca4002e7e05ba4dad769",
    bytes: 21_445_240,
    sha256: "6af766e9060aa30c8767ed583f520e06045991c8d38d1d1bb271c97e83de1ba6",
    images: &[
        (
            "immich-folder-watch",
            "a602ceee3845c7700de3283e843eaf853ec36a5244f12ebf9d81a72532a71860",
        ),
        (
            "immich-folder-watch-worker",
            "8f53c7a53e5145dc2303dcf036c1f3d45886b85a2c64db46694ccaf4ec3311d0",
        ),
    ],
};
// Direct signed-origin import and installed writer update from 6db0f777.
const ALBUM_SELECTION_PROFILE_PACKAGE: Package = Package {
    commit: "3f228449cc03d221cfffeff60abf395dc57fa42923d0810fc8cc57002ddc4e89",
    bytes: 21_473_392,
    sha256: "f3886cacf470ff6e66535539f5e40189b0795bac652e978585aaf03843e4c1e7",
    images: &[
        (
            "immich-folder-watch",
            "4fc6d18ba602227a686b32745bfd9979cfe1ef19e868ceb31b88753b402627af",
        ),
        (
            "immich-folder-watch-worker",
            "c45c6572ed3ca733d86f18d299e27f95020cd1df8f087f6dc032130cccf53d6e",
        ),
    ],
};
// Direct signed-origin import and installed writer update from a9cc62d9.
const PORTAL_PATH_PROFILE_PACKAGE: Package = Package {
    commit: "fa95e8cb5a8493af45bf3292d0f5ff61a7d4f5b44a1432f97ff431f1c001d420",
    bytes: 21_497_112,
    sha256: "6aeaaad66d2c909b8486b4532a2d5bde965db84338307863d32f41a966f4b55d",
    images: &[
        (
            "immich-folder-watch",
            "8387a11b7bb94afe722bb93c1ef6661eb8747491291d122dc36c5e7bc5f0bbe2",
        ),
        (
            "immich-folder-watch-worker",
            "4ada532cdde82f372770a12cb6178d01934f1bfb407758861a742e66e2094793",
        ),
    ],
};
// Direct signed-origin import and installed writer update for 170eb55a.
const CURRENT_PROFILE_PACKAGE: Package = Package {
    commit: "7ea6833a31e87174c9aaea5f767366d8cdc5c42373271a0025ad1542b4d990fe",
    bytes: 21_638_224,
    sha256: "bb2f235a69a88dbc2166436086206309b91156f3b61f4cb70644c98361d2d34e",
    images: &[
        (
            "immich-folder-watch",
            "d81bc0468c0196655b09ce207e95b0508f5d1f307af516c273e0240e4552317e",
        ),
        (
            "immich-folder-watch-worker",
            "bcb5edd2dc075b7d0ffd8ca99a46957bf078139e251580ecfd201d8d4ec4bbb3",
        ),
    ],
};
// Private x64 trial for 448d53b9d669cf6046438e48acc4ed4a20e4ef50.
// build.json SHA-256 a4e172464b204ec718d89b76f1ef4b62ba120e8c33ad540f20214f9920a55ca1
const QA_448D53B9_PROFILE_PACKAGE: Package = Package {
    commit: "6b24399dc7c7bf1cd4dd661ec3f56b8f86771d0d724732947404673a12d6dbb6",
    bytes: 21_662_272,
    sha256: "8e0147575a894bff273c1b1e212ef348f7c20f765167db92816b92c540ad363a",
    images: &[
        (
            "immich-folder-watch",
            "09ec036de93c6ad246e98d38e8d1bf7b81bb900b0eb11fb5fdb6e966e367836b",
        ),
        (
            "immich-folder-watch-worker",
            "e481c4cf268cc248d70ac3526bdba284325ba65fc652ecd1b5fe4d244653e9ff",
        ),
    ],
};
// Private x64 trial for 08551812640401294e09668d7d0e70f6f52bc3ea.
// build.json SHA-256 0ba0ee5b9ff3c6eb9aa379eabe1ecf0349c7eac292cb8578609f41c69863125d
const QA_08551812_PROFILE_PACKAGE: Package = Package {
    commit: "72519c169a841384c8cd8baa1720f700b31a55ca866463c5c92e0bdda4cfb363",
    bytes: 21_655_280,
    sha256: "a38ab60588e35587c0dfe4d51827aee614fbe18bcfcf9a94f8831d326e441b53",
    images: &[
        (
            "immich-folder-watch",
            "e5f73492d467f377056027a008a438b193894f7d706b1e6b256f3ca88f5b4abb",
        ),
        (
            "immich-folder-watch-worker",
            "b9b0a87dcdb5ed0105218456613f26eeb55808f1c3882104f304892722d033e1",
        ),
    ],
};
// Private x64 trial for 0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b.
// build.json SHA-256 7c735bdde356dd035598a9b7dce13b993b3229b131dfb9bbc46d40f8c2819c9d
const QA_0BBAF0D7_PROFILE_PACKAGE: Package = Package {
    commit: "3ec420d76eeb1302bf6ec57b0124870e7dcfc6c93b9a62c030abba94cc2eaae0",
    bytes: 21_664_960,
    sha256: "e8ba3f8693f253481081ac69cb8b14b9124623a58e903d221b73c7322cb9a3ca",
    images: &[
        (
            "immich-folder-watch",
            "ee154aaa7582752ce8eeba688a6f9cd3c2746ee8e895144be32f53d1e979bc47",
        ),
        (
            "immich-folder-watch-worker",
            "9a5250a9b738069a5f55a15469993cd474b1b17b43575a2b8e16cf3acde4c01a",
        ),
    ],
};
// Private x64 trial for edbe202430b4232cd4c49c5e3728d214f0820b07.
// build.json SHA-256 01b7ec6b6490447794ce0973d63946740aeda8e1eccd1a098427de8b7a3d51af
const QA_EDBE2024_PROFILE_PACKAGE: Package = Package {
    commit: "e738e11ae66ce73bb822a47446fee19ab7c2d423c436b36764fdbc676ffa7bf3",
    bytes: 21_820_952,
    sha256: "a36eb62c1d50bfbee1254891045033da1086006e66b06a829423cbc18c88363c",
    images: &[
        (
            "immich-folder-watch",
            "86ad3604c901a113a4297df7d923ca7ab4548dbed01e7a5a67a4302386ca143e",
        ),
        (
            "immich-folder-watch-worker",
            "d7a863fe7a16b3ecab8a55dba5cab530bb167f0ae4cd65b1bb913982a7ef80dc",
        ),
    ],
};
// Private x64 trial for f69ded148f2eb0fb1e8be85af2441bafe0072266.
// build.json SHA-256 1a8a37de75f4a62ce3e8985eba9672826b904c3fff6d17e76d28c1586462c19b
const QA_F69DED14_PROFILE_PACKAGE: Package = Package {
    commit: "0e446258a41b7b972127c1a21fe634758bc62f38724b646b500f47beed284264",
    bytes: 21_821_352,
    sha256: "c51b0bdde4ca6c472ac1ed8c025b8ef103b6b776205a15842004c13dce6a9193",
    images: &[
        (
            "immich-folder-watch",
            "7cc9bc3fa519550ad04eb400c29fa655d049744259e9ccc155aee042dcaeaf18",
        ),
        (
            "immich-folder-watch-worker",
            "8a1442beaf0aac826be19d8ceb4a2d4ac1a3f58633ff20c58ebdd8e034566f64",
        ),
    ],
};
// Private x64 trial for 567c847299727fc1e7bd24791f043bf2f77c0102.
// build.json SHA-256 98e4112dc73dab72f16a0acde65c8836a9601224378e0f025fae6fd9d2ec66e0
const QA_567C8472_PROFILE_PACKAGE: Package = Package {
    commit: "53f42b5bba6529b4ba33633078f4b9e0f31d6112a07af18e854daab16b032cc3",
    bytes: 21_825_608,
    sha256: "3bb82ef9251b88ddc7b6f0cc71df126089d50d654087c69b8324018a6ccbea62",
    images: &[
        (
            "immich-folder-watch",
            "928f866f086da8032b5b6b70ef5048fc34c2cb48e30b2245760ca07cf263776b",
        ),
        (
            "immich-folder-watch-worker",
            "548c55842a5e76de5fdc7b64365120bacffcf9e0eea9e5d2e783a7f486363c8e",
        ),
    ],
};
// Private x64 trial for 00ef48f4fca976135323ff8f360a69aab3244cb1.
// build.json SHA-256 31736c9361c8d7b0bc877e9f0d0023a45759701b94017b69ca6b0bd6e1e2afe7
const QA_00EF48F4_PROFILE_PACKAGE: Package = Package {
    commit: "c3f95fa6795d0a22031aed9885bb728f432665257bb692db48834bec5a6c8f9e",
    bytes: 21_823_464,
    sha256: "3ec6371048fd0080380035f2abd10755313c4f9f73458564f33622b985d8dbbc",
    images: &[
        (
            "immich-folder-watch",
            "7159284f9ad4ffdd01e0d656e1cef625fe888b3dfa862be2c390a883d1f72031",
        ),
        (
            "immich-folder-watch-worker",
            "cfd6c7ae83aa0e2b5db1187e3f0ef86b93a4286e48200f72641609c8f1a9bd81",
        ),
    ],
};
// Private x64 trial for bb98cf11ca2b64e9f710f77fe8d7f1dbee013170.
// build.json SHA-256 ee892033564135b742b8831c0f374ade1af5578aa8ece319e9518a1a21213cdb
const QA_BB98CF11_PROFILE_PACKAGE: Package = Package {
    commit: "b27967eb56d1e81555bbe18358f0ffa42506e92c06f4d9b0ba267c0e477ad0b5",
    bytes: 21_809_640,
    sha256: "b23d89f96ba100ab39cc80a826bed5e9d315c71c4117974a006f0757a2c61d4b",
    images: &[
        (
            "immich-folder-watch",
            "72da76d58632901c0bea6b9564dfa85b151b879a6595da766ac842c417a8f681",
        ),
        (
            "immich-folder-watch-worker",
            "5ab87954b04387539e09e173bd46bd24dc98f0c253cdc015df41bf3147a4e527",
        ),
    ],
};
// Private x64 trial for 37a79e7706d19b9ec4c5e167e1f9dca2fa01c917.
// build.json SHA-256 88dfca748d62c38f08cf8f831767fcfb07e56fb8f4aeae07e77291db49a01774
const QA_37A79E77_PROFILE_PACKAGE: Package = Package {
    commit: "66efc1773e58c47e8100a0b5fea55fd471b7de0412a8cf35192e6438382e8d21",
    bytes: 21_828_176,
    sha256: "a4375f1f4d18ccc78aab7f8e096b4e567c50a1e1622884e1b216dd05fd230eaa",
    images: &[
        (
            "immich-folder-watch",
            "483fca5eb03b79f8e4a48217baaa25559247f0a791e1d5bdee4e7ef1d7dd0590",
        ),
        (
            "immich-folder-watch-worker",
            "a89d8632483590ba97c0156e30870176a13a007e512fea05b5887ebab21cfd1d",
        ),
    ],
};
// Private x64 trial for 2d37d9187c717f32d2100b5fd269165bedfc8515.
// build.json SHA-256 e705f5ed44373066984a2ce57a2a9ef064f02e45ae51cd75d50e7df975b4c128
const QA_2D37D918_PROFILE_PACKAGE: Package = Package {
    commit: "6281757fd79e4b4840e8e755d35c215830c0ce6b7b8851a7d84881e682a9cfce",
    bytes: 21_844_664,
    sha256: "b99551aa7f256652439177cce97d0bfbb7717364c05ecca941d6133fb527f2d8",
    images: &[
        (
            "immich-folder-watch",
            "8b5fe0b159477106b0cb450321028985110163de085ce61822ff48c34febe909",
        ),
        (
            "immich-folder-watch-worker",
            "33a4a648fc17bb82aade96ec4cd64b8ad69a9291d036183d0ce7dd036afd9bc6",
        ),
    ],
};
// Private x64 trial for 58d546665ad7dd1b74c445563b025ea3dc1974db.
// build.json SHA-256 70ef3344104743a5e5e8087f913aebbfcc97b3326fcbe356bf20866d66773096
const QA_58D54666_PROFILE_PACKAGE: Package = Package {
    commit: "89e35889cb00c371960a01f3e4e541886c471265ebfdd49aa0787a8c24278529",
    bytes: 21_844_288,
    sha256: "45301a04a5630fbee400aea4c730b23e0c6f226813e3bab0370fb9d2bb7c7b41",
    images: &[
        (
            "immich-folder-watch",
            "f67afa916a6fde584137dde7e44c8c1042cda6924cd90abf701644b40a1890e5",
        ),
        (
            "immich-folder-watch-worker",
            "7248d49acfbdd170648ec9f1dc13688e9416cc41dda9a3fa5a40cec875147954",
        ),
    ],
};
// Private x64 trial for f6ca516cc64acf0c6591f03946548c9c3cc12851.
// build.json SHA-256 f8f4189f1a2ff18108021f8ec43ff3c882bda5335933bb2c4a75dec5b70432be
const QA_F6CA516C_PROFILE_PACKAGE: Package = Package {
    commit: "43d6b0da989ea24f9e725f4345cb417d30ef1ed4047321ff111b2b4cc8583788",
    bytes: 21_841_800,
    sha256: "311210d53929074909723cbfc22b044264540abdd57a291784618078dd3bd3a7",
    images: &[
        (
            "immich-folder-watch",
            "0b372f3d5d703f346b99144d4d19469b142d1319f591fb08e671b643795246c7",
        ),
        (
            "immich-folder-watch-worker",
            "202e99fac320a618bbbc70530626e98ff6d4b89f256c11dc11baf8f8677b69b7",
        ),
    ],
};
// Private x64 trial for 83b43f00850439d494ff33454609e686cacbaa27.
// build.json SHA-256 5c3983b6cfd3ef3c54283f111354ffbf949dfd05be4f5f3752de1e6a979c2902
const QA_83B43F00_PROFILE_PACKAGE: Package = Package {
    commit: "219902b207d75979b0627a027b9a1f183cedc25c8b12d7454909a5ce5184eea4",
    bytes: 21_845_384,
    sha256: "7c6a3fbcf9594b926e5409f640856aa26b6953dceb7920827c025afac6a976ae",
    images: &[
        (
            "immich-folder-watch",
            "e0dd020a5bd0037da096781ca662e22f17281104340cb8cc479cee34ce9132bc",
        ),
        (
            "immich-folder-watch-worker",
            "80d401601d37c20f28a1d6d1835f9627800ae844c9ba8a8c91f8413213806e07",
        ),
    ],
};
// Private x64 trial for ebfbe9f5d7c3e378711365d47216f0a448ed8cdc.
// build.json SHA-256 4b8ba518b789b3592da2c7de0bed3cd8d10baff822da46dc4ac85824afdd8d99
const QA_EBFBE9F5_PROFILE_PACKAGE: Package = Package {
    commit: "a7be38c3bd54b2f7e3d84262fc4b8c5068da01ce491b8a5c5e9f4aef847aca0a",
    bytes: 21_850_512,
    sha256: "e90cba96724be58cd90186e1a5889c81e3027bb66f15bfefb11320c2185ad353",
    images: &[
        (
            "immich-folder-watch",
            "3bacd6d483226f5677605cde595317c7591025649451f9dddfbc3c6e780115fe",
        ),
        (
            "immich-folder-watch-worker",
            "0ff371b6a6148d4083b5c760ced2425fe25c734fae13936c21f369242ba894d4",
        ),
    ],
};
// Private x64 trial for 9bd98eb0b94a4d401a4d246d66b240247d0b6395.
// build.json SHA-256 33138f18d7e00dbf49358a9382c5a4da5b3a6b2f1b5ddff7a0dd18c08175b0fa
const QA_9BD98EB0_PROFILE_PACKAGE: Package = Package {
    commit: "a8b4b49e821b37aac3ad35a8cc81c277c38ddb812eae76d287a4421e7cc5af23",
    bytes: 21_838_512,
    sha256: "24f6d5a4c03853f062f60832bec6ccfdf9fc4247ddb6b815320109e5af9adb7c",
    images: &[
        (
            "immich-folder-watch",
            "8227dba7df00dafb329e780ddcdbe247d7c1f879ad881d01a41445304c63fa19",
        ),
        (
            "immich-folder-watch-worker",
            "3141df8ab2a918e10399929a2f3c97d915856fe7d866770d3cec6222b41b69c2",
        ),
    ],
};
// Private x64 trial for 3c272064d2a18d5d96035da5ce9e27a22b87c46b.
// build.json SHA-256 c986b9c5be19860a5c799966e1b8216ef3b8a8ef95b108f18c4928e2251c125e
const QA_3C272064_PROFILE_PACKAGE: Package = Package {
    commit: "9f22981a17b10b24e872d3b845f2b0a46d7f25642f726d950542894c48e1d275",
    bytes: 21_847_568,
    sha256: "8458d5d47e6f345242fbc1e377b34c680a2e87087c1285851508db18080505d0",
    images: &[
        (
            "immich-folder-watch",
            "a4a08e64c2a205df2c231bfb67a9539a0dc1c1a0fae312ad5dbd1d36dbe22ad6",
        ),
        (
            "immich-folder-watch-worker",
            "cbcfa090347433a21aba08c6afe6677a0bf0575973426d2bb7d52b15711e6052",
        ),
    ],
};
// Private x64 trial for eb9e9adba31ff29759aae2d7de31d744235dcedb.
// build.json SHA-256 786bf3aa3e51e227794e4310d49fed4b24869d0da6ad7f21b21e30816d71feb3
const QA_EB9E9ADB_PROFILE_PACKAGE: Package = Package {
    commit: "3e770629c2c3bf2793ba815b9db9d08605f3896715ef35fbe14128ee5dba9f6a",
    bytes: 21_837_288,
    sha256: "e4325ce8890c39c2f19e44c6af7766419680b435ad4cd81b96ab46762e87951c",
    images: &[
        (
            "immich-folder-watch",
            "4c6cb94c922229696e6330c393ed7707ca51500452626cea974b0f0875a3f986",
        ),
        (
            "immich-folder-watch-worker",
            "98470ac5cb8b0d726e3cd0987ec8788de084f9e2cee0a80d9e2e2f418d11462d",
        ),
    ],
};
// Private x64 trial for 89770be31685d810e66b12843d9d9a5d41d1a5ae.
// build.json SHA-256 11e087397a5dee920ad2e72d7bda12496cd3a54a400a78dc53b0f5e66a7a8b19
const QA_89770BE3_PROFILE_PACKAGE: Package = Package {
    commit: "ac8ccf2a752e779aa55ffe673819f4ec432fbf973376ae5d8670d8eae2e6bbc3",
    bytes: 21_848_760,
    sha256: "2c886bd28ca85282fb9f80dcc15b01e19dddbb161929473e38f46fe33beb18e0",
    images: &[
        (
            "immich-folder-watch",
            "25fd345059f28b7278b1fe3990042ebb0e5422e638b74b03bb398015f96e8ce1",
        ),
        (
            "immich-folder-watch-worker",
            "07edb94ba922629d78ccf6ae1e1fc367da1f2444e1d40406880a78deacaf0684",
        ),
    ],
};
// Private x64 trial for 586c6c36fd6116e6927dae12b23f188ab5b7ae96.
// build.json SHA-256 109fe2dc509fb0b064e728aabed3bbbc07df78118bdafec7d4732a0a5a1a7cf5
const QA_586C6C36_PROFILE_PACKAGE: Package = Package {
    commit: "ee46eaa196816c2f83b6e885f4fa977eb2f5fb8724f0e976ce4f07edb227da8f",
    bytes: 21_846_440,
    sha256: "9af5cfd47c68c7a425b17b41fb10ec57a6fcd79da33326423b3d461c0e24efbb",
    images: &[
        (
            "immich-folder-watch",
            "99f760e2414507004fe25109292664b2e0721e2388ba8eaefd9e0419a1a177a1",
        ),
        (
            "immich-folder-watch-worker",
            "52d64f954f4fa5d25a29d0cb89206d534e6d2ddf8be2a149439297463b48a541",
        ),
    ],
};
// Private x64 trial for bc7b7918849bf5d16f182fd3b583315599b774b5.
// build.json SHA-256 4995a48b062c7880dadcc7ece278826844e58f95347ef6420580d6874bd2de76
const QA_BC7B7918_PROFILE_PACKAGE: Package = Package {
    commit: "e7898ae7d0f69f21fd3a1251bfa9a5f02e5a306f3ec9714ba86778e1c716f106",
    bytes: 21_835_376,
    sha256: "2f89b3109654f71ab628b5cb7e1a855cc714b404fd38d339410fd1f39a6f7095",
    images: &[
        (
            "immich-folder-watch",
            "4398db202e7e91740c36ab225be2dc6202762dae6e83e50eb31460754cf73b6c",
        ),
        (
            "immich-folder-watch-worker",
            "748d18a600ce4c496ec3e1d70e556dd0b9167f9ecfd228848bb33861faf17ec6",
        ),
    ],
};
// Private x64 trial for d0e8d92e854256ad7416fcade700aa41049c9293.
// build.json SHA-256 901894dee7d810ea50956e7ac067c9cad2e831df682a213dff36c8594f913686
const QA_D0E8D92E_PROFILE_PACKAGE: Package = Package {
    commit: "9a985807fcd626d972c688535b8723ca984dcbca1eb491076e41d104b6d313cf",
    bytes: 21_841_400,
    sha256: "2e0ec35770afd2990249e57df359487a0bcecf917552e2ae40fadc3f73e8e0c6",
    images: &[
        (
            "immich-folder-watch",
            "ffb2aea56611d985f9c6d7656503d414b7b7ada0a8e5774b768359ce8195ca6a",
        ),
        (
            "immich-folder-watch-worker",
            "10b19484070fc75a7ba261fdc0d5f604ad5ef72f25e7835932c4efd0c7f313d8",
        ),
    ],
};
// Private x64 trial for bcb582c189ec9a4f81e98ce75241614e716cdd5d.
// build.json SHA-256 542954a8d1bfcd7013899836864d983ee4e435fb79f1a76a370bc3fa55131ffc
const QA_BCB582C1_PROFILE_PACKAGE: Package = Package {
    commit: "4faffd4eb8c92d4def38bd8705bfcbdf3f83b134f7e880df5cc5095afb60dbeb",
    bytes: 21_853_424,
    sha256: "45f3c0d5097472dad79243e6e0475d6626529581f354c4b37f8bd8949a1e954c",
    images: &[
        (
            "immich-folder-watch",
            "0d21ff3283cbf105fe6e3d12ac0b0bc1aad5554b4ee540ed3a50b07a16c45b8d",
        ),
        (
            "immich-folder-watch-worker",
            "03040360f0e3e9fdc5649c216c9433f2ba71c2b5a787cdb33dc4cea1a45d2160",
        ),
    ],
};
// Private x64 trial for 6db1b8ece884a478711654c55f791936b1730699.
// build.json SHA-256 32e066b48d730678f6cae2d4d2516b5d26bbf66aed733fbb5df12cb3ad9ca2b6
const QA_6DB1B8EC_PROFILE_PACKAGE: Package = Package {
    commit: "e39ff2ddedce3e6ba6d02ca5f2b001bc2ac415c9e6baa0b726b39c7e08c41a95",
    bytes: 21_863_816,
    sha256: "56a5807b54f00aefa071efa3210104e50f4cf70cd94fa78cf28e0b71c345737a",
    images: &[
        (
            "immich-folder-watch",
            "9eee79350deb6c8bdfa8bb45465d332975173734a1013f4ab7629287655c6305",
        ),
        (
            "immich-folder-watch-worker",
            "b2b115bd28012cdf3b8db93e41e1a34eacd0e3397c584b585a752755dccf6a66",
        ),
    ],
};
// Private x64 trial for 56a250079d0ebbe4f2751c9714648ad801ea706e.
// build.json SHA-256 2e43d3ae4e0882c45f01522320b371dc3cce921b96f868ceb36502e71d25169f
const QA_56A25007_PROFILE_PACKAGE: Package = Package {
    commit: "6671ea4a7897c008d5042012cdb26e3a433c07161678554157064219a34c4d8a",
    bytes: 21_865_280,
    sha256: "1d845ee86c22cc83a1a4c11f1e26718bd870e7295326473ceed1c045a4974a8e",
    images: &[
        (
            "immich-folder-watch",
            "6e7f67b09801df8ef84c99557a53f40a0f9d13ca5da8a11c16f7b7ac0d5fab49",
        ),
        (
            "immich-folder-watch-worker",
            "4e36270904b2fd8573b6f5b411d11d1534be72ed750c350f36e72014df24cd89",
        ),
    ],
};
// Private x64 trial for 07e3a7efc245916cccf2236985b6cb91d56fd93c.
// build.json SHA-256 8cacbd4de654d40915e564479139d37e72978320c03aaf4eab11f8bade525009
const QA_07E3A7EF_PROFILE_PACKAGE: Package = Package {
    commit: "4f720ee5a9c50303e6d61eb1405742ecf6320ace86689e44dbd1fad234d77e40",
    bytes: 21_881_408,
    sha256: "6bc6044430d86c8b5d80c4b2dfeaa5e61fb2bf44dfd7e99a7be89767cb086f97",
    images: &[
        (
            "immich-folder-watch",
            "71e7f256f51fc938a9948662d924df7b8d70dffc1434909d2368adda9941a4a4",
        ),
        (
            "immich-folder-watch-worker",
            "eeb322300b685aff6f16ce06bb6df38fe0f451fc6093be9b0ed6659e1fed7dfb",
        ),
    ],
};
// Private x64 trial for af03720db80a6bea63d3183c8def3a8851b4f468.
// build.json SHA-256 11fc058a978f6381dd0e284254734104fd8980fcfb6071d14964cab03d8b91c5
const QA_AF03720D_PROFILE_PACKAGE: Package = Package {
    commit: "bed94374e30a3d6f2e53f377af2d7b76ea0d03339c3aa6a4b081db79ad4d9336",
    bytes: 21_956_216,
    sha256: "dbc461969079482aee13836694d2dca7a797599e423c5319806c01ee47f8529b",
    images: &[
        (
            "immich-folder-watch",
            "cf9da884c1a67f8995765d75cf5617bdb6a193c456351ac3f2f44ed773644a84",
        ),
        (
            "immich-folder-watch-worker",
            "dacdd617adbb78b939f6d0eaca11e28cd3499a864ee5f24fd5d24fc4aa95e955",
        ),
    ],
};
// Private x64 trial for c77a5a00379ad3899d7860458a85ad81f07f77d2.
// build.json SHA-256 c219166ae69e5a94572768148aae0f38de87005f738e3fc2ed7a8c4105631eb7
const QA_C77A5A00_PROFILE_PACKAGE: Package = Package {
    commit: "8faf1dfbd9dcb11eda6fd788934e51421f541d90614862d181b9a7120d5d5297",
    bytes: 21_939_928,
    sha256: "eeab3d699a691412b0906d188ff7699bb3b3703378c348fdb3af1bb7997c4d87",
    images: &[
        (
            "immich-folder-watch",
            "3d1b5d4a2da6cfff0e69db0785aba5dfa95461a942ca299dbe2dd90367d214d7",
        ),
        (
            "immich-folder-watch-worker",
            "e0db9126197c80eab6e2ab64784827a6b18e3503c62d3d7d9e653cfe3194b5d2",
        ),
    ],
};
// Private x64 trial for 35097ab0763ca096a4f72f31693caed26507bf6c.
// build.json SHA-256 bb0a8c1b7beddbf34bf58870b21232cef69d7222fcf87c0219e90c249b2da3aa
const QA_35097AB0_PROFILE_PACKAGE: Package = Package {
    commit: "c0b60abe71e410e2433f87d92bdb0c9f811e955f10a5de2367b7e50222f9ccaa",
    bytes: 21_951_352,
    sha256: "a5466d8bdc8e28b6f0396ee60380fe67aad08f2cca627529638ab7f358fbfcb5",
    images: &[
        (
            "immich-folder-watch",
            "48a565eb26bcd117da42f923893bb0b9c4ba551aeab95bda5526718a6be2a5d7",
        ),
        (
            "immich-folder-watch-worker",
            "09c7ad5313845671d0adf899dd82d874fa9e4d9f4b1cb79b5cd7f28f484d9007",
        ),
    ],
};
// Private x64 trial for 6860e9607a6d1a4e52ca5ead4f8699ad35b927c0.
// build.json SHA-256 e890248b271bb0f85412253b2df3afc080d593c56d59819190e094f7db5795ab
const QA_6860E960_PROFILE_PACKAGE: Package = Package {
    commit: "3acf0ed84af66de63734c80fca007be3fd62a200550e62caab6dd791140ee67b",
    bytes: 21_939_376,
    sha256: "0933d83a812a5a1d583b2c9fe12780e06f951b34fe50c9345674f8a30e9b3f3c",
    images: &[
        (
            "immich-folder-watch",
            "b30291e5ad95c4a737f99881969ac6a25855dc0df10133d18db0cf818903a483",
        ),
        (
            "immich-folder-watch-worker",
            "e1fe35934accc14da9a20f5f8284e953fbb47939fc8f4dcb767ea7dc6933d2d2",
        ),
    ],
};
// Private x64 trial for e2845a6cfe4b4f342c2170cfa41317ab2933a243.
// build.json SHA-256 33452c892a73844b012d4e565f8b6dace97222bf3f5dec8f62c200431a7b4bb8
const QA_E2845A6C_PROFILE_PACKAGE: Package = Package {
    commit: "36d76b91576309fd4e709c0d754842abf15066a47c7577555ac3d181da532525",
    bytes: 21_942_192,
    sha256: "307239585e618e20ad6657d302e8837bb1495e55fcb9dd705c0526fb10346713",
    images: &[
        (
            "immich-folder-watch",
            "269e3df86cfe7b3376d09b3cdfa730ee11d58b339a37037425feeb46797bd53e",
        ),
        (
            "immich-folder-watch-worker",
            "9b1cef208f68fe0c070483793d03996ea7703dbfba73fc5cb6046068293f679f",
        ),
    ],
};
const SIGNED_INITIAL_UPDATES: &[Package] = &[
    D5D06CB0_PROFILE_PACKAGE,
    ALBUM_SELECTION_PROFILE_PACKAGE,
    PORTAL_PATH_PROFILE_PACKAGE,
    CURRENT_PROFILE_PACKAGE,
    QA_448D53B9_PROFILE_PACKAGE,
    QA_08551812_PROFILE_PACKAGE,
    QA_0BBAF0D7_PROFILE_PACKAGE,
    QA_EDBE2024_PROFILE_PACKAGE,
    QA_F69DED14_PROFILE_PACKAGE,
    QA_567C8472_PROFILE_PACKAGE,
    QA_00EF48F4_PROFILE_PACKAGE,
    QA_BB98CF11_PROFILE_PACKAGE,
    QA_37A79E77_PROFILE_PACKAGE,
    QA_2D37D918_PROFILE_PACKAGE,
    QA_58D54666_PROFILE_PACKAGE,
    QA_F6CA516C_PROFILE_PACKAGE,
    QA_83B43F00_PROFILE_PACKAGE,
    QA_EBFBE9F5_PROFILE_PACKAGE,
    QA_9BD98EB0_PROFILE_PACKAGE,
    QA_3C272064_PROFILE_PACKAGE,
    QA_EB9E9ADB_PROFILE_PACKAGE,
    QA_89770BE3_PROFILE_PACKAGE,
    QA_586C6C36_PROFILE_PACKAGE,
    QA_BC7B7918_PROFILE_PACKAGE,
    QA_D0E8D92E_PROFILE_PACKAGE,
    QA_BCB582C1_PROFILE_PACKAGE,
    QA_6DB1B8EC_PROFILE_PACKAGE,
    QA_56A25007_PROFILE_PACKAGE,
    QA_07E3A7EF_PROFILE_PACKAGE,
    QA_AF03720D_PROFILE_PACKAGE,
    QA_C77A5A00_PROFILE_PACKAGE,
    QA_35097AB0_PROFILE_PACKAGE,
    QA_6860E960_PROFILE_PACKAGE,
    QA_E2845A6C_PROFILE_PACKAGE,
];
const PROFILE_METADATA: &str = "743c2647f9d9a66c3af32f8fc83a1cb3c2f3a5a4a7b01200224f52c9faf53365";

fn signed_initial_update(commit: &str) -> Option<&'static Package> {
    SIGNED_INITIAL_UPDATES.iter().find(|p| p.commit == commit)
}

fn initial_profile_package(commit: &str) -> io::Result<&'static Package> {
    if commit == PROFILE_PACKAGE.commit {
        return Ok(&PROFILE_PACKAGE);
    }
    signed_initial_update(commit).ok_or_else(|| {
        io::Error::other("The signed origin does not advertise an approved initial profile successor for this app ref.")
    })
}

fn info(field: &str) -> io::Result<OsString> {
    let output = Command::new(FLATPAK)
        .args(["info", "--user", field, REF])
        .output()?;
    if !output.status.success() {
        return Err(io::Error::other(format!(
            "Cannot query the installed per-user {REF} ({field}): {}",
            String::from_utf8_lossy(&output.stderr).trim_end()
        )));
    }
    let mut value = output.stdout;
    if value.pop() != Some(b'\n')
        || value.is_empty()
        || value.contains(&0)
        || value.contains(&b'\n')
    {
        return Err(io::Error::other(
            "Unexpected Flatpak deployment information.",
        ));
    }
    Ok(OsString::from_vec(value))
}

fn deployment(commit: &str) -> io::Result<Directory> {
    let installed = info("--show-commit")?;
    if installed != commit {
        return Err(io::Error::other(format!(
            "Expected installed per-user commit {commit}, found {}.",
            installed.to_string_lossy()
        )));
    }
    let location = PathBuf::from(info("--show-location")?);
    if !location.ends_with(Path::new(REF).join(commit)) {
        return Err(io::Error::other(
            "The selected Flatpak deployment location does not match the commit.",
        ));
    }
    Directory::open_root(&location)
}

fn digest(mut input: impl Read) -> io::Result<String> {
    let mut hash = Sha256::new();
    let mut buf = [0; 65536];
    loop {
        let n = input.read(&mut buf)?;
        if n == 0 {
            break;
        }
        hash.update(&buf[..n]);
    }
    Ok(hash.finalize().iter().map(|b| format!("{b:02x}")).collect())
}

fn check_images(dir: &Directory, images: &[(&str, &str)]) -> io::Result<()> {
    for &(name, expected) in images {
        let mut held = dir.open_file(OsStr::new(name))?;
        if digest(&mut held)? != expected || !held.is_current_entry()? {
            return Err(io::Error::other(format!(
                "Unexpected installed Flatpak image {name}."
            )));
        }
    }
    Ok(())
}

fn fd_path(file: &File) -> PathBuf {
    format!("/proc/self/fd/{}", file.as_raw_fd()).into()
}

/// Copy the bytes before authenticating them. Holding an ordinary read descriptor
/// protects against a renamed path but allows another process to edit the same inode.
fn sealed_bundle(path: &Path, package: &Package) -> io::Result<File> {
    let parent = Directory::open_root(
        path.parent()
            .ok_or_else(|| io::Error::other("Missing bundle parent."))?,
    )?;
    let input = parent.open_file(
        path.file_name()
            .ok_or_else(|| io::Error::other("Missing bundle name."))?,
    )?;
    if input.metadata()?.len() != package.bytes {
        return Err(io::Error::other(
            "Incorrect size for the approved Rust bundle.",
        ));
    }
    seal_and_verify(input, package.bytes, package.sha256)
}

fn seal_and_verify(input: impl Read, expected_bytes: u64, expected_hash: &str) -> io::Result<File> {
    // SAFETY: name is a static C string. The fresh descriptor has no other owner.
    let fd = unsafe {
        libc::memfd_create(
            c"ifw-flatpak".as_ptr(),
            libc::MFD_CLOEXEC | libc::MFD_ALLOW_SEALING,
        )
    };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    let mut snapshot = unsafe { File::from_raw_fd(fd) };
    if io::copy(&mut input.take(expected_bytes + 1), &mut snapshot)? != expected_bytes {
        return Err(io::Error::other("The selected bundle changed size."));
    }
    let seals = libc::F_SEAL_WRITE | libc::F_SEAL_SHRINK | libc::F_SEAL_GROW | libc::F_SEAL_SEAL;
    // SAFETY: F_ADD_SEALS takes an integer bitmask on this live memfd.
    if unsafe { libc::fcntl(fd, libc::F_ADD_SEALS, seals) } < 0 {
        return Err(io::Error::last_os_error());
    }
    snapshot.rewind()?;
    if digest(&snapshot)? != expected_hash {
        return Err(io::Error::other(
            "SHA-256 differs from the approved Rust bundle.",
        ));
    }
    snapshot.rewind()?;
    Ok(snapshot)
}

fn lock_predecessor(root: &Directory, package_name: &str) -> io::Result<File> {
    let files = root.observe_child_directory(OsStr::new("files"))?;
    // Inspect the inode without opening a device or following a symlink.
    let observed = File::options()
        .read(true)
        .custom_flags(libc::O_PATH | libc::O_NOFOLLOW)
        .open(fd_path(&files).join(".ref"))?;
    let meta = observed.metadata()?;
    if !meta.is_file()
        || meta.len() != 0
        || meta.nlink() != 1
        || meta.uid() != unsafe { libc::geteuid() }
    {
        return Err(io::Error::other(
            "Unexpected ownership, type, link count or size for the per-user deployment marker.",
        ));
    }
    let guard = File::options()
        .read(true)
        .write(true)
        .open(fd_path(&observed))?;
    // bubblewrap holds a POSIX read lock on /app/.ref. A whole-file OFD write
    // lock conflicts with it across namespaces and survives unrelated close() calls.
    let lock = libc::flock {
        l_type: libc::F_WRLCK as _,
        l_whence: libc::SEEK_SET as _,
        l_start: 0,
        l_len: 0,
        l_pid: 0,
    };
    if unsafe { libc::fcntl(guard.as_raw_fd(), libc::F_OFD_SETLK, &lock) } < 0 {
        let error = io::Error::last_os_error();
        return Err(match error.raw_os_error() {
            Some(libc::EAGAIN | libc::EACCES) => io::Error::other(format!(
                "Close the {package_name} in every session and retry."
            )),
            _ => error,
        });
    }
    Ok(guard)
}

fn run_update(
    snapshot: Option<&File>,
    guard: &File,
    writer_guard: Option<&File>,
    commit: &str,
) -> io::Result<()> {
    let mut install = Command::new(FLATPAK);
    let mut inherited = vec![guard.as_raw_fd()];
    if let Some(writer_guard) = writer_guard {
        inherited.push(writer_guard.as_raw_fd());
    }
    if let Some(snapshot) = snapshot {
        inherited.push(snapshot.as_raw_fd());
        install
            .args([
                "install",
                "--user",
                "--bundle",
                "--or-update",
                "--noninteractive",
                "--no-deps",
                "--no-related",
            ])
            .arg(fd_path(snapshot));
    } else {
        install.args([
            "update",
            "--user",
            "--noninteractive",
            "--no-deps",
            "--no-related",
            &format!("--commit={commit}"),
            REF,
        ]);
    }
    // SAFETY: both descriptors stay open through status(). fcntl is async-signal-safe.
    // Inherit the guard with the bundle so loss of this parent during the transaction
    // does not immediately release the writer lock under a still-running installer.
    unsafe {
        install.pre_exec(move || {
            for &fd in &inherited {
                if libc::fcntl(fd, libc::F_SETFD, 0) < 0 {
                    return Err(io::Error::last_os_error());
                }
            }
            Ok(())
        });
    }
    let status = install.status()?;
    if !status.success() {
        let selected = info("--show-commit")
            .map(|v| v.to_string_lossy().into_owned())
            .unwrap_or_else(|_| "unknown".into());
        return Err(io::Error::other(format!(
            "Flatpak transaction returned {status}. Current per-user commit: {selected}."
        )));
    }
    Ok(())
}

pub(super) fn install(path: Option<&Path>, prepare: bool) -> io::Result<()> {
    if Path::new("/.flatpak-info").try_exists()? {
        return Err(io::Error::other("Run this client on the Linux host."));
    }
    let default = if prepare {
        &PROFILE_PACKAGE
    } else {
        &BUNDLE_PACKAGE
    };
    let snapshot = path.map(|path| sealed_bundle(path, default)).transpose()?;
    let origin = if snapshot.is_none() {
        Some(origin::Origin::selected()?)
    } else {
        None
    };
    let policy = if let Some(origin) = &origin {
        origin.profile_binding()?
    } else {
        format!("bundle:{}", default.sha256)
    };
    // A repeat may acknowledge only the already installed target recorded for
    // this donor. An advancing origin cannot choose a different initial grant.
    let installed = info("--show-commit")?;
    if installed != SHIPPING {
        let target = if prepare && origin.is_some() {
            initial_profile_package(installed.to_str().ok_or_else(profile::invalid)?)?
        } else {
            default
        };
        let commit = target.commit;
        let donor = prepare.then(handover::Donor::open).transpose()?;
        if let Some(origin) = &origin {
            let pending = match &donor {
                Some(donor) => donor.pending_target(&policy)?,
                None => None,
            };
            if let Some(recorded) = pending {
                if recorded.commit != commit {
                    return Err(profile::invalid());
                }
                origin.verify_historical(commit)?;
            } else {
                origin.verify_ref(commit)?;
            }
        }
        let successor_ref = verify_successor(None, target)?;
        if let Some(origin) = &origin {
            origin.check_current()?;
        }
        if let Some(donor) = donor {
            donor.confirm_update(target, &policy, successor_ref)?;
            donor.explain();
            println!("To authorize parking this original YAML, run --park-profile.");
        }
        println!("Already installed and verified {REF} at {commit} for the current user.");
        return Ok(());
    }
    let source = deployment(SHIPPING)?;
    let files = source.open_directory(OsStr::new("files"))?;
    let images = files
        .open_directory(OsStr::new("lib"))?
        .open_directory(OsStr::new("immich-folder-watch"))?;
    check_images(&images, SHIPPING_IMAGES)?;
    let guard = lock_predecessor(&source, "shipping Flatpak")?;
    let selected = deployment(SHIPPING)?;
    let current_files = selected.open_directory(OsStr::new("files"))?;
    if !source.same_directory(&selected)?
        || !files.same_directory(&current_files)?
        || FileIdentity::from_file(&guard)? != current_files.file_identity(OsStr::new(".ref"))?
    {
        return Err(io::Error::other(
            "The shipping deployment changed while acquiring the upgrade lock.",
        ));
    }
    let donor = prepare.then(handover::Donor::open).transpose()?;
    let package = match (&origin, &donor) {
        (Some(origin), Some(donor)) => {
            let target = if let Some(recorded) = donor.pending_target(&policy)? {
                origin.verify_historical(recorded.commit)?;
                recorded
            } else {
                initial_profile_package(&origin.signed_ref()?)?
            };
            if signed_initial_update(target.commit).is_some() {
                origin.verify_historical(SHIPPING)?;
            }
            origin.check_current()?;
            target
        }
        (Some(origin), None) => {
            origin.verify_ref(default.commit)?;
            default
        }
        (None, _) => default,
    };
    let commit = package.commit;
    if let Some(donor) = &donor {
        donor.explain();
        handover::no_shipping_process()?;
        donor.prepare(package, &guard, &policy)?;
    }
    run_update(snapshot.as_ref(), &guard, None, commit)?;
    let successor_ref = verify_successor(Some(FileIdentity::from_file(&guard)?), package)?;
    if let Some(origin) = &origin {
        origin.check_current()?;
    }
    println!("Installed and verified {REF} at {commit} for the current user.");
    if let Some(donor) = donor {
        donor.confirm_update(package, &policy, successor_ref)?;
        println!("To authorize parking this original YAML, run --park-profile.");
    }
    Ok(())
}

fn verify_successor(
    predecessor_marker: Option<FileIdentity>,
    package: &Package,
) -> io::Result<FileIdentity> {
    let next = deployment(package.commit)?;
    if signed_initial_update(package.commit).is_some() {
        check_images(&next, &[("metadata", PROFILE_METADATA)])?;
    }
    let next_files = next.open_directory(OsStr::new("files"))?;
    let marker = next_files.file_identity(OsStr::new(".ref"))?;
    if Some(marker) == predecessor_marker {
        return Err(io::Error::other(
            "The Rust deployment reused the shipping deployment marker.",
        ));
    }
    check_images(
        &next_files.open_directory(OsStr::new("bin"))?,
        package.images,
    )?;
    let active = deployment(package.commit)?;
    let active_files = active.open_directory(OsStr::new("files"))?;
    if !next.same_directory(&active)?
        || !next_files.same_directory(&active_files)?
        || active_files.file_identity(OsStr::new(".ref"))? != marker
    {
        return Err(io::Error::other(
            "The Rust deployment changed during verification.",
        ));
    }
    Ok(marker)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;

    #[test]
    fn signed_trial_e2845a6c_selects_only_the_authenticated_initial_commit() {
        let expected = QA_E2845A6C_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_6860e960_selects_only_the_authenticated_initial_commit() {
        let expected = QA_6860E960_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_35097ab0_selects_only_the_authenticated_initial_commit() {
        let expected = QA_35097AB0_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_c77a5a00_selects_only_the_authenticated_initial_commit() {
        let expected = QA_C77A5A00_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_af03720d_selects_only_the_authenticated_initial_commit() {
        let expected = QA_AF03720D_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_07e3a7ef_selects_only_the_authenticated_initial_commit() {
        let expected = QA_07E3A7EF_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_56a25007_selects_only_the_authenticated_initial_commit() {
        let expected = QA_56A25007_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_6db1b8ec_selects_only_the_authenticated_initial_commit() {
        let expected = QA_6DB1B8EC_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_bcb582c1_selects_only_the_authenticated_initial_commit() {
        let expected = QA_BCB582C1_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_d0e8d92e_selects_only_the_authenticated_initial_commit() {
        let expected = QA_D0E8D92E_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_bc7b7918_selects_only_the_authenticated_initial_commit() {
        let expected = QA_BC7B7918_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_586c6c36_selects_only_the_authenticated_initial_commit() {
        let expected = QA_586C6C36_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_89770be3_selects_only_the_authenticated_initial_commit() {
        let expected = QA_89770BE3_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_eb9e9adb_selects_only_the_authenticated_initial_commit() {
        let expected = QA_EB9E9ADB_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_3c272064_selects_only_the_authenticated_initial_commit() {
        let expected = QA_3C272064_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_9bd98eb0_selects_only_the_authenticated_initial_commit() {
        let expected = QA_9BD98EB0_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_ebfbe9f5_selects_only_the_authenticated_initial_commit() {
        let expected = QA_EBFBE9F5_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_83b43f00_selects_only_the_authenticated_initial_commit() {
        let expected = QA_83B43F00_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_f6ca516c_selects_only_the_authenticated_initial_commit() {
        let expected = QA_F6CA516C_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_58d54666_selects_only_the_authenticated_initial_commit() {
        let expected = QA_58D54666_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_2d37d918_selects_only_the_authenticated_initial_commit() {
        let expected = QA_2D37D918_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_37a79e77_selects_only_the_authenticated_initial_commit() {
        let expected = QA_37A79E77_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_bb98cf11_selects_only_the_authenticated_initial_commit() {
        let expected = QA_BB98CF11_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_00ef48f4_selects_only_the_authenticated_initial_commit() {
        let expected = QA_00EF48F4_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_567c8472_selects_only_the_authenticated_initial_commit() {
        let expected = QA_567C8472_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_f69ded14_selects_only_the_authenticated_initial_commit() {
        let expected = QA_F69DED14_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_edbe2024_selects_only_the_authenticated_initial_commit() {
        let expected = QA_EDBE2024_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_0bbaf0d7_selects_only_the_authenticated_initial_commit() {
        let expected = QA_0BBAF0D7_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_08551812_selects_only_the_authenticated_initial_commit() {
        let expected = QA_08551812_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn signed_trial_selects_only_the_authenticated_initial_commit() {
        let expected = QA_448D53B9_PROFILE_PACKAGE;
        let selected = initial_profile_package(expected.commit).unwrap();
        assert_eq!(selected.images, expected.images);
        assert_eq!(selected.sha256, expected.sha256);
        assert_eq!(selected.bytes, expected.bytes);
        let mut changed = expected.commit.to_owned();
        changed.replace_range(..1, if changed.starts_with('0') { "1" } else { "0" });
        assert!(initial_profile_package(&changed).is_err());
    }

    #[test]
    fn authenticated_bytes_stay_immutable_when_reopened_by_flatpak() -> io::Result<()> {
        let mut original = b"original".to_vec();
        let expected = digest(&original[..])?;
        let held = seal_and_verify(&original[..], 8, &expected)?;
        original.copy_from_slice(b"attacker");
        let reopened = File::options()
            .read(true)
            .write(true)
            .open(fd_path(&held))?;
        assert_eq!(
            (&reopened).write(&original).unwrap_err().raw_os_error(),
            Some(libc::EPERM)
        );
        assert_eq!(
            reopened.set_len(0).unwrap_err().raw_os_error(),
            Some(libc::EPERM)
        );
        assert_eq!(digest(reopened)?, expected);
        Ok(())
    }

    #[test]
    fn refuses_changed_short_and_long_inputs() -> io::Result<()> {
        let expected = digest(&b"approved"[..])?;
        for bytes in [&b"modified"[..], b"approve", b"approved+"] {
            assert!(seal_and_verify(bytes, 8, &expected).is_err());
        }
        Ok(())
    }
}
