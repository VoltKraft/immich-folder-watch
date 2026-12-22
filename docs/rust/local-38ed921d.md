# Private package checks at 38ed921d

The [mapping commit fix](local-20c5c34d.md#edits-during-the-mapping-commit)
is in `38ed921dfec50b5d487bc96c90ce2124aba99f7a`.
The earlier `107e3955` worker missed four edits while a reader held
SQLite open. Keep that package and its installer results as controls.
The [acceptance record](acceptance.md) tracks outstanding requirements.

## Source and compiler checks

The anonymous one-commit fetch matched Git tree
`ab36b7fd03480de02cad51594294ce0b383e9df1`. The [source recipe](../../tools/rust-qa/prototype/offline/candidate-project.md)
produced the following private records.

| Input | SHA-256 |
| --- | --- |
| Git pack | `5afb3a07e2b81e2510e08f6fd7dfbc7698edc9c96db3165269817a742dbe47d1` |
| Plan for 486 inputs | `168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d` |
| Offline source TAR | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Worker inputs | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Four-target inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |
| Full-history Git bundle for Windows | `b77eb1bd4db1717c718666b9667e234a98e78cd33bf1abcd1b3ae276765abba1` |

The offline reconstruction used the verified local cache. The full
history has 2,766 first-parent commits. The private Windows staging
check compared 1,053 unchanged inputs with the earlier build medium.
The separate Job Notebook medium passed readback after the isolated
preparation received the missing Cargo path.

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51155255970),
[native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51155245299)
and the [Windows ARM64 editor check](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51155245092)
passed. [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51155255746)
completed 40 queries per target. The two SARIF digests, trees and
252 Rust source hashes per target matched the commit. Windows had no
findings. Linux failed on the two [Digest proxy findings](acceptance.md#linux-digest-proxy-findings).

## Linux x64 build and regression checks

The private TAR passed checksum verification and direct comparison
with the compiler outputs. The Flatpak imported successfully.

| File | SHA-256 |
| --- | --- |
| TAR | `898451db4d5711e0cf2cd77fab6340fc310e3c579a6b76fbd79efa896b76f5b2` |
| Flatpak | `7198344cce226baf180d4edb43593330b41829821dbb18261461bc5877e93421` |
| Worker | `a141e96a2762b8364ea7f3a014ad58e336f6936ed0d0b6722c91b00b42e34c47` |
| Editor | `25c8548cf828640280c0e6c7d543dae65453efecfae26c1a365e266f55da082b` |
| Job Notebook | `0d516255499f269c6d46f79dbe78fd4450a2adda3a1a8836cd576f8962a72ce6` |

The verified report
`16bdfe27ddc3c865b846ed20ae1280d337cc985bbce789a5358966e6b0033c5f`
counts 808 Rust tests. The 331 library, 252 application, 134 desktop,
78 filesystem and nine Job Notebook tests exclude four TLS cases run
separately with trusted and refused peers. All four passed. So did
36 Python tests, six loopback checks and the 320,000-row reconstruction.
The [Job Notebook trial](../../tools/rust-qa/desktop-consumer/README.md)
passed alongside the ordinary editor on GNOME Wayland with a private
status notifier peer.

The packaged worker passed the six mapping commit cases on each of
the periodic and native paths. A forced stop at the second response
also preserved the edit across restart for both an in-place write
and a replacement. Each run ended with no further uploads. The earlier
worker only sent the second file on restart. A separate control still
missed an edit made **after** the success report when both size and
modification time were restored. The local edit survived.

## Windows x64 portable inputs

Both offline Linux runs of the ZIP assembler produced the same bytes.
The editor and worker extracted from the ZIP match the cross-compiler
outputs. The source kit and both program archives passed readback.

| File | SHA-256 |
| --- | --- |
| ZIP | `da561a299bccb96f289cc64ae6ee4fe6ff031c5014205d43a8aa90d8eb2fa72a` |
| Editor | `2da853b7b82bebd28338f8c2863883d5d438831caf326de758862094a54a3759` |
| Worker | `f6e49c6616d1ce88c6daf191e0c0449808de367915c4bc7029453d1222b53002` |
| Package record | `5a1529778258e833461de2f80ecf69de8827c729c402b91b1b4a4203b1cc7651` |
| Source kit | `e828c953dc2804e2d0e1ad3b88e6409bbb7691f7f4c3d2c04c605d3547cf875d` |

All 22 [mixed batch](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
inputs passed preflight. The staged resource, IME and display trials
included 20, 11 and 12 files respectively. All six guided WPF
cases passed input selection. These checks do not confirm guest
execution, installer success or recovery.

All eight session tests passed with the offline PowerShell parser.
The partial test namespaces omitted project fixtures. All 34 batch
tests passed with the complete checkout. The
[commit observer](../../tools/rust-qa/windows-local/desktop-connection/README.md#edit-during-an-upload-mapping-commit)
requires six additional NTFS observations. Preserve the earlier six
held-response cases separately. The Linux-only comparison of the
new report format does not count as a Windows run.

Two builds of the separate diagnostic produced identical program and
compiler records (`00ac2b39784e0241d56146ff3fff85ffd55ddf05817e5f61e8b3380f9d49626a`
and `f0fd346b74653809cc70811414edd3bbdb1077a03d11827ac32cef26e34b4cdd`).

## Experimental Windows ARM64 and MSI preparation

The experimental ARM64 portable ZIP matched across two builds at
`029ba427316675582631bf5cf28ce0fac7c48e4ddae963a3afa2e1e28ebd6242`.
The private staging checks compared both Windows payloads and notice
inventories with the source inputs, including the x64 editor fonts.
The first attempt omitted the launcher's Python module path. The
corrected run selected MSI version `0.2.2766` for both architectures.
The tools medium matched on readback. The independent reader passed
48 tests, four receipt mutations and the existing x64 controls. Its
preflight digest was
`34a78e9a1bfb076875d4e7a1fe31e2ef97f4c7a73325134c4b85b06564236b97`.

## Linux worker and desktop

The private recovery series passed 22 stop, failure and retry cases
and the two commit comparisons. Nine reports used periodic scans and
15 used native observation in a separate account. The checksum list
matched `c0dec4f91d537e784893829048cc880933a38f4e4aa72de1fa0830adbd953eca`.
All 80 additional worker reports passed, including the 320,000-row
history. The report index matched
`6726b100acf9964589c26c8aa30a2823fc21194d354691233691d8a6f7c97010`.
The four writer comparisons include the earlier cleanup retry.

Twice the large filtered mirror observer received an AT-SPI error
while traversing the tree after a normal restart. The
[observer](../../tools/rust-qa/prototype/gnome_named_mirror.py)
now uses the existing control lookup, which rereads the tree on a
transient error. It still checks that both processes are alive and
requires the exact label within 50 seconds. Three desktop observer
tests passed. Two fresh runs on unchanged binaries checked 100,000
excluded files, two original transfers, two mappings and two unchanged
files with no new transfers on restart. Both editors exited normally
in each run. Report digests were
`05f05aafffc0513feb73e6a91d8683d61d2e3a669b35a42c7a129feedc179ae2`
and `2bffb567f0b5faf3798dd8e9c951672754b9ec0fd460f04793685001d6fd9593`.

The host returned inotify error 28 even for one empty directory.
The [separate account](../../tools/rust-qa/prototype/gnome-inventory-uid.md)
passed the last-file deletion, batch interval and folder scope trials.
The isolated Immich comparison checked all 257 originals and found
256 active album members after the removal. The native camera mount,
qualified Documents grant and [stock refusal](../../tools/rust-qa/prototype/flatpak/mount-check/README.md)
passed in private mount namespaces.

Orca passed in English and German. The same Wayland editor went from
scale 1 to 2 and back to 1. IBus composition and rapid reactivation
passed. The portable update passed with a compressed inventory, an
imported profile and launch aliases. The [Xwayland trial](../../tools/rust-qa/performance/product/README.md#private-x64-packages)
recorded 24 ordinary and 12 rapid closes followed by normal Quit. The
two installed input checks passed. Resource measurements remain open.

All nine [device and graphics comparisons](../../tools/rust-qa/prototype/README.md#restore-the-editor-after-graphics-device-loss)
passed. The baseline and the retry after one refused device each
accepted keyboard edits and uploaded once. Refusing both requests
exited with status 1 and zero frames. Control, loss, outage and two
losses passed. Both confirmed imports retained the original owner
until release and imported once. Continuing uploaded once and quitting
uploaded nothing.

### Installed Flatpak and guest preparation

The installed tray, immediate and delayed logs, single folder and
update with both rollback checks from `20c5c34d` passed. The live
menu check failed to find the exported app after watch error 28.
The [fresh Shell comparison](../../tools/rust-qa/prototype/flatpak/README.md#open-the-installed-app-from-the-gnome-grid-and-repair-it)
passed launch, activation, repair and removal. The second Shell no
longer showed the icon and the test profile survived. The live and
fresh Shell report digests start with `9f40aad478` and `3fd737442f`.

The first preflights lacked local copies of the guest media. After
copying the original media, the [menu comparison](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md)
verified all 46,063 entries and the signed Fedora base. Both
[login preparations](../../tools/rust-qa/prototype/flatpak/login-guest/README.md)
verified the same boot files, application and two runtime exports.
Only the second selected logout during upload. All three records
have `verified=false` pending guest execution.
All 37 login tests passed with the historical archives mounted
read-only. Separate checks passed for logout during upload (22),
private menu inputs (two), mount handling (nine) and performance
tools (14).

| Private preflight | SHA-256 of prepared.json |
| --- | --- |
| Live menu | `f42e55798912330243970fdece8c7f122bac954e7a1d70e0b09476935c6b7687` |
| Login | `aa1c5675b22b2b1f1343a19255b606210f29810fe7c02c7f595ae42faead707d` |
| Logout during upload | `67208282a4fa89fca9affdd3f55124281bd73a2ad4f5f806c1c6a8730ab19b7a` |

## Outstanding checks

Keep both x64 platforms and the two experimental ARM64 package builds
on the same revision. Verify the MSI packages independently of the
portable ZIP. The [operator and recipient evidence](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
remains open. Keep packages and guest output private.
