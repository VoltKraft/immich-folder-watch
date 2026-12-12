# Private Rust candidate artifacts

The four packages use [`cf96c667483b4b6d4bffa360eac7872e8fbd4976`](https://github.com/VoltKraft/immich-folder-watch/commit/cf96c667483b4b6d4bffa360eac7872e8fbd4976).
These are short-lived test inputs for [isolated native checks](candidate-checks.md).
Keep the Windows Server 2025 x64 VM and the Linux x64 GNOME account
separate from production. Both ARM64 packages are experimental.

- [Windows build and inventory](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253)
- [Linux build, reimport and GNOME jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256)
- [Acceptance status](acceptance.md#candidate-build-evidence)

## Installer files

Verify the downloaded Actions ZIP first. Extract each archive into its
own directory. The digests below refer to the inner files. On Windows,
use the final `private-rust-msi` archive. The intermediate `windows-linked`
archive lacks the verified companion. Keep that companion and the build
receipt with the installer.

| Target | File | SHA-256 |
| --- | --- | --- |
| Windows x64 | `prototype.msi` | `d6a61876bc4c0d3d05b0328c31655c07f1bb25b5d8c658797b96b3639eaf32b5` |
| Windows x64 | `companion.zip` | `18c58cc64118b4e3aa673fd003acc06fc7fddc2c70c6797094aed1f56d13d372` |
| Windows ARM64 (experimental) | `prototype.msi` | `293ed21488a3b03470ef3a67dd444954ac04993e3010c96d147491d9d063cd25` |
| Windows ARM64 (experimental) | `companion.zip` | `0ba0230489c402b647ed5f414d01aabad194c0d978cd00f0216466b8def97e9e` |
| Linux x64 | `immich-folder-watch.flatpak` | `e3e457cb315c0c7872d7394c094b6867547fcb37e49c4aaaad37cc10a98070a4` |
| Linux ARM64 (experimental) | `immich-folder-watch.flatpak` | `27d1f6585fa30fdef19fa0458d669978d46bb02760dcf7561ba8ce5e86b213db` |
| Linux x64 | `immich-folder-watch-linux-x64.tar.gz` | `e4d92b4fdf8974b2ce0562eed0b7b0ebc73c48e99f943a0b8499de7ff42b3281` |
| Linux ARM64 (experimental) | `immich-folder-watch-linux-arm64.tar.gz` | `286647acd746262a01696a7322d688e86d32db6489780cd17f536d8cc3b5e1a0` |
| Windows ARM64 (experimental) | `immich-folder-watch-windows-arm64.zip` | `1e186c1125a6e73c1a5f59a7035369902083967ae88f8f4fa5fec1677d64a0e1` |
| Windows x64 | `immich-folder-watch-windows-x64.zip` | `d125f776fdc9e1dd2c2f704469a3a364b82ef6a4efca98654e8791d66c8c015f` |
| Linux x64 | `job-notebook` | `339884075693aad8eceb8ee6efd91441e1795128ecf28eda57b0588090c9ec70` |
| Windows x64 | `job-notebook.exe` | `473b7afb49490ef81acb27bb9c68437e7dc3a3d8b238d87f5e51cd8d38937e4a` |

## Private Cloud test copies

The following local ZIPs contain unchanged Actions archives, a checksum
list and staging instructions. The Windows copy includes the MSI, payload,
compiler and Job Notebook archives. The Linux copy includes the Flatpak,
portable application, Job Notebook, Immich and GNOME reports. Download the
source archives separately for disconnected reconstruction. Compare these
outer digests first and check the contained ZIPs against the list below.
The copies are temporary Cloud files under
`artifacts/rust/prototype/cf96c667483b4b6d4bffa360eac7872e8fbd4976/handoff/`.
They are not published downloads.

| Cloud test copy | SHA-256 |
| --- | --- |
| `ifw-windows-x64-cf96c667-private-test.zip` | `722a3b579b81e642c4ac6d6b751f894fe044b48422197ff45032cbf503c8e911` |
| `ifw-linux-x64-cf96c667-private-test.zip` | `e9a721282ccd5c3d687934f512d3d59b26a9bf39d55f098b301aab5aa31bfb00` |

## Original Actions ZIPs

The links require repository access. Retention is 14 days. The earliest
recorded expiry is 2026-12-26 16:06:41 UTC. Each name below has
`-cf96c667483b4b6d4bffa360eac7872e8fbd4976.zip` appended on download.
Use the [checksum list](candidate-archives.sha256) in the download directory
with `sha256sum --check --ignore-missing candidate-archives.sha256`.
Confirm each intended archive appears with `OK`. The command skips absent
files. The recorded digests identify the originals even after expiry.
They cannot recover expired files.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| [desktop-consumer-windows-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16625906338) | 4795573 | `889f0d57afe3fb4fe2b2445ecaef81cd627ba422234b0766e4179cf9b95d8724` |
| [private-rust-msi-arm64-experimental](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16625638615) | 31934101 | `4597bbe27017a9358d534a51d59629fdb0424e8b2037fdbff2a806c1c16d39e7` |
| [private-rust-msi-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16626400546) | 32813124 | `45b2b9ae018606951a0389c6eb9c37e672c78958d0d5d7e6bef9e0619616dfe1` |
| [windows-compiler-arm64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16626200010) | 24263758 | `c0dcecfbc6734a5b170253dfc9114e57e2fede02af3234627fbfe7014f596eb5` |
| [windows-compiler-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16625821687) | 25086964 | `9a79c04d5f1a0c726ef25d629aae5ea54bae3b11ae3d40767b39768d94ac1c9a` |
| [windows-linked-arm64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16625444646) | 22056201 | `07caa7726591729cdf190efc4115995bfcd0388af37cbbb686afe432ad99144d` |
| [windows-linked-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16625772910) | 22935261 | `6b0921e0ba27800469d8d744e5ee8973dd0cdd256ebf0e90174f8d0655629284` |
| [windows-payload-arm64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16626156046) | 24732947 | `7a48135f8392f0a79f62e4b58ab156332c802c2e01ce7f19001d950dd36687d1` |
| [windows-payload-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16625752809) | 25643262 | `17edde54c1abb72b26997f0d639dca3c7d8b8e9043bc78222bb42a88557d149b` |
| [windows-x64-sources](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759253/artifacts/16625359443) | 209777645 | `de1114b6fb7f60e84120cf67b67df79a9d569be6475cf77d33f2ad8fac09fd20` |
| [desktop-consumer-linux-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625562864) | 7976063 | `8c81a281d50c81f969539faad64703e9290badd75f0dbe97c5ae1d8e29623cad` |
| [rust-flatpak-aarch64-experimental](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625338903) | 20432957 | `062760d82d91b6c4657aafb8b6d0052b09ea4f29fec66470178d929914a879f8` |
| [rust-flatpak-x86_64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625678188) | 21636511 | `bb48596b3b0ecf1faed0ee5e88071ddc0b4e6602e25d772749e2a1894426ccc8` |
| [rust-gnome-flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625703868) | 1561 | `762cb1b889ac935e3a94dfdc1107d95104361671d91dc24925312d9f63ee9285` |
| [rust-gnome-portable](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625694158) | 787 | `23eb9f0c10a13fe336fba7263f23727ed565c59a41a2ba4d83f2c7720e9a7c13` |
| [rust-immich-linux-x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16626110476) | 2669 | `500e24b5e44c4f18944b4264f473f2566c49b5d7e750afcd257e50392712ab84` |
| [rust-linux-inputs-aarch64-experimental](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16624964663) | 117406926 | `3e537e7c4a3a1d4d5a50d6943a0ca005a2b31343ae6fdd9b1847aa52cadc8e3d` |
| [rust-linux-inputs-x86_64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625766743) | 117404616 | `49e2054b0c2e53288a57accce134c954edf30a97362566479b0bf5a5a73556df` |
| [rust-portable-aarch64-experimental](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625721732) | 28631513 | `f1fc27db38cf520e661cd120f6248a08ae879042e88381a43a6e81b9427cedcb` |
| [rust-portable-x86_64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625693050) | 29752202 | `f7f3790b625e20815d215755e9603eb01bf881111c2981bdf42c51111aacb50c` |
