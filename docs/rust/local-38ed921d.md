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

## Outstanding checks

Keep both x64 platforms and the two experimental ARM64 package builds
on the same revision. Verify the MSI packages independently of the
portable ZIP. The [operator and recipient evidence](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
remains open. Keep packages and guest output private.
