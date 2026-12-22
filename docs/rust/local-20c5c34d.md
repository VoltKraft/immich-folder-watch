# Private package trials on December 22, 2026

The product revision is `20c5c34db724969e0a8f744ecb28a091fcebbca8`.
The operator approved local Windows tests and the build tools.
The repository is public. Keep candidate artifact transfers disabled.
These are local development packages. No release candidate yet.

## Upload recovery and automation

The [held reply trial](../../tools/rust-qa/prototype/upload_new_held_reply.py)
reproduced a stale mapping at `b4922808`. With the extracted Linux x64
worker, both an in-place edit and an atomic replacement preserved size
and modification time. The peer received the first bytes once. No
mapping survived for those bytes. After restart the peer received the
edited bytes once, the saved ID matched, and a second scan sent nothing.
The offline control remained untouched. Stop, final inventory, reordered
filters, legacy scope, editor disconnect and settings races also passed.

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51096083000)
passed. The [Linux x64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51096061535/job/157790115829)
reported two pending checks where the test expected one. The two files
had equal timestamps. Running the live transfer first reproduced the
failure locally. Stopping leaves the edit and the unchecked baseline
pending. Checking the baseline first leaves only the edit pending.
The revised test selects both orders explicitly, checks the unchanged
count and requires only the edited file to upload on restart. All seven
resume tests passed with the revised test. Product code is unchanged.

The split Linux suite passed 723 Rust tests plus 46 filesystem tests
and 32 handle tests under a separate UID after the host exhausted its
inotify quota. The six deferred tests passed with private peers and
namespaces. Six loopback scenarios, 20 Python checks and the 320,000-row
history reconstruction passed. See the [CodeQL results](acceptance.md#linux-digest-proxy-findings).

## Local builds and replay

| Private artifact | SHA-256 |
| --- | --- |
| Linux x64 TAR | `a6525bc0168b958753f0d87dab14bab4594551df0e4e4869cb21a844d9bb4cd8` |
| Linux x64 Flatpak | `1b5f8873dd6d00a6b173204627a4ea78e60f15cdb26b0a4227df62dd66d3de2b` |
| Windows x64 ZIP | `f0da50eacb5c5160edad12a36410178f303939238a9e3863afc083394d2041be` |
| Experimental Windows ARM64 ZIP | `c910ecbb80a9c4de0b85648c8a2486fa8dff214fb31228161d9c5a641b1c882e` |

Anonymous retrieval supplied the project commit, 485 HTTPS inputs
and a patch. An offline reconstruction checked Git objects and 486
originals. A second Ubuntu x64 build reproduced all 12 package outputs
and 16 review files byte for byte. Flatpak import needed a private
`/var/tmp` in the test namespace. Both package audits agreed. A separate
Ubuntu relink with an edited Wayland dependency found the marker in
both the editor and Job Notebook. Neither modified program was run.

The Windows ZIPs use the LLVM-MinGW route. Repeated support file links
matched the pinned outputs. Reconstructed metadata does not establish
native compilation. Font checks passed on both x64 platforms. The
Linux x64 notice review found 1,937 records, Windows x64 1,646 and
Windows ARM64 1,642. Respectively 271, 234 and 231 records still carry
`NOASSERTION`. Source comparisons alone cannot close those conclusions.

The WiX comparison matched 1,033 editable texts, 113 preview entries
and 161 managed files on Linux. Both Windows .NET SDK archives matched
the recorded inputs. The 18 Windows reference files and nine retained
notice files were checked separately. Native SDK compilation and
product MSI binding remain open.

## GNOME x64

The private Wayland desktop passed autostart, tray activation, folder
selection, German settings, restart, pending filter recovery and the
release link check. With a separate UID the Shell needed over 22 seconds
to start. Two observers timed out before launch. The observer now waits
up to 45 seconds for Shell startup. Application deadlines are unchanged.
The repeat covered 16 native sources and one periodic source, one
upload across two starts, folder recursion before and after opt-in,
and upload batching. Job Notebook completed its hidden job beside the
ordinary editor. All 58 GNOME observer tests passed.

Installed Flatpak tests passed for the tray, logs at two delays, a
single folder and an update from `8e4acc56` with rollback and trash
checks. A fresh Shell saw the menu entry, launched the application
through repair and lost the entry on uninstall while retaining the
profile. Two live refresh trials missed the entry. Only the second
reported inotify error 28. Keep the fresh-Shell result separate.

## Remaining work

Repeat the missing native checks against the same product, including
the Windows x64 installer lifecycle and the remaining GNOME comparisons.
Verify both experimental ARM64 release packages. Preserve the
[operator and recipient requirements](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).
Local replay does not establish independent receipt or historical
Microsoft and WiX permissions.
