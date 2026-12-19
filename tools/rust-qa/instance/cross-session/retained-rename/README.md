# Replacing an open settings file on local NTFS

The native probe compares ordinary replacement and POSIX replacement through
`SetFileInformationByHandle`. Each case starts in its own directory on a disposable
Windows Server 2025 x64 console with a private writer holding `writer.lock`.
It holds the original `config.yaml` and the checked `draft.yaml` across the
rename. Three separate processes inspect the files by name before the call,
after the call with the handles still open, and after both handles close.
They enumerate every directory entry and attempt file-identity, data-read
and data-write opens. The host compares the complete contents and 24 bytes
of `FILE_ID_INFO` with the original held handles.
[Win32 name buffer](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info) ·
[Replacement flags and existing handles](https://learn.microsoft.com/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information).

## Local x64 result

On November 29, 2026, the ordinary account of the isolated Server 2025
guest ran all twelve cases on NTFS (Windows build 10.0.26100). In the
reader cases the original handle requested data-read access, and both files
shared data reads. In the guarded cases both handles requested read, write
and delete access and denied other data opens. The draft always shared
deletion. The original's delete sharing varied in each pair.

| Rename operation | Original denies delete sharing | Original permits delete sharing |
| --- | --- | --- |
| FileRenameInfo with replacement | Error 5 in both access modes | Error 5 in both access modes |
| FileRenameInfoEx with replacement alone | Error 5 in both access modes | Error 5 in both access modes |
| FileRenameInfoEx with replacement and POSIX semantics | Error 32 in both access modes | Replacement succeeded in both access modes |

On both successes the original handle still read its original 604 bytes.
A fresh identity query at `config.yaml` identified the 1,149-byte draft.
The separate read succeeded immediately in the reader case and after handle
release in the guarded case. The draft name disappeared. All ten failures
retained both original names, identities and contents. A competing opener
was refused on `writer.lock` throughout each operation.

The input pair came from WAL generation 101 of the
[Windows x64 storage comparison](../../../storage/README.md#starting-and-restarting-application-storage)
at `cc3e8a1`. All files lived in fresh synthetic directories. The installed
WPF process, Rust application, rollback, and persistence after power loss
have separate acceptance checks. A prior diagnostic allocated the counted
Win32 path without space for the UTF-16 terminator. Independent file-ID
readback rejected its results. The final probe explicitly terminates the
destination and checks the complete name inventory.

## Reproduce

Use a fresh offline overlay with the [shared 3072 MiB guest slot](../../../windows-local/README.md).
Stage `guest.ps1`, `probe.py`, and the following two files on a read-only
test DVD. The original Windows storage guest ZIP has SHA-256
`b2f094e3596a71113a202520e68695b3bebf05cc4e0e8f9311e0264892e307b3`.
Under `storage/product-startup/wal/backups/` select these members.

| DVD file | Original member | SHA-256 |
| --- | --- | --- |
| `original.yaml` | `ifw-backup-0000000000000065/config.yaml` | `b1e69783e1c277a896b74810190d0c5362f4f4df403e7be63bfe623d8a394404` |
| `checked.yaml` | `ifw-settings-0000000000000065/proposed.yaml` | `71260f4346c163674593c172e5b78ef8eb959d463be13de7a4afa2755c3c6a4b` |

From the ordinary QA console, run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:\guest.ps1`
with the actual DVD drive letter. The guest sends the ZIP count, SHA-256 and
Base64 chunks over its private serial port. Retain the original ZIP and DVD
files together. Compare the files on the host with the detached reader.

```sh
python3 tools/rust-qa/instance/cross-session/retained-rename/replay.py original-guest.zip dvd
```

The local run under
`artifacts/rust/local-windows-server-2025-x64/20261129/ntfs-retained-rename-cf8a5cd/`
retains the corrected DVD inputs in `finaldisc/` and the original native
outputs in `final/original-guest.zip` (SHA-256
`c1f65f93f8949929c770edfe1a1f66d7f6bd60e5a8a3a6288eed379d3421b017`).
The detached comparison in `final/verified.json` has SHA-256
`fb89d48c4e81ba78f06ddd346dcecc46c1cd378be42e77677c832714ad20d188`.
