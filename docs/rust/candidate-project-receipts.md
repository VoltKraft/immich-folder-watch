# Verify candidate source downloads and their availability

**The current operator still needs independent access and delivery
records.** The checks below establish what the preserved ZIPs contain
and what the service listed. They cannot establish who had access,
the terms of a transfer, who built the programs or a right to redistribute
anything. Keep the underlying downloads, account records and reports private.

Check the [standalone Notebook records](notebook-downloads.md)
separately. The 27 original Linux ZIPs in that additional readback
include material from outside the seven transfers below.

## Which copies need attention

The [Linux timing check](../../tools/rust-qa/prototype/offline/linux_source_clocks.py)
uses the original [candidate worksheet](candidate-access-e2845a6c.md#private-operator-worksheet).
It retains the original target and run reference for each download.
Linux runs 34 and 35 shared a revision. The first mixed ARM64 ZIP in
run 1 included inputs and programs together. Count it once.

| Compared against same-commit listings | Linux programs expiring later | Overlapping listings span the period | Own bundled input |
| --- | ---: | ---: | ---: |
| Own target and original run | 475 | 0 | 1 |
| Own target across runs | 470 | 5 | 1 |
| Both Linux targets | 245 | 230 | 1 |
| All Linux and Windows inputs | 34 | 441 | 1 |

No single separate listing covered the whole period of any of the
475 programs. Investigate Linux runs 9, 22, 27, 30, 35, 84–88, 90
and 91 first. Nine x64 portable packages, nine x64 Flatpaks, nine
Notebook builds, three ARM64 portable packages and four ARM64 Flatpaks
were scheduled to outlast every listed input by 1–11 seconds.
The longest differences were for Notebook IDs `17328338480` and
`17333971082`. Compare the [56 early or missing Windows references](candidate-source-clocks.md)
separately. Do not combine source listings into a presumed delivery.

At `e2845a6c`, x64 portable, Flatpak and Notebook expiry followed
input `17382729170` by 4, 6 and 7 seconds. ARM64 portable and Flatpak
followed `17383376663` by 4 and 5 seconds. The Windows input
`17382843106` overlapped both Linux listings, but provides no evidence
of continuous recipient access to Linux build materials or relink tools.

## Check the contents independently

On December 21, 2026 at 20:01 UTC, the GitHub connector returned
150 listings across 14 runs, all with `expired=false`. The IDs,
names, workflow records, sizes, digests and creation and expiration
times matched the retained listings. The 5,152,370,316 bytes of original
ZIPs in the seven private transfers matched both the listings and the
repository manifests. No recipient download was inferred.

The [project reader](../../tools/rust-qa/prototype/offline/candidate_packs.py)
restored all 21 Git packs separately with the listed revision as the
shallow root. The two Linux targets and the mixed Windows kit agreed on
the actual Git tree for each revision. All three pack byte hashes also
matched within each revision. Pack compression may differ on other hosts.

- For `07e3a7ef`, each Linux acquisition TAR contained 580 regular paths
  with 489 distinct basenames. Copies of the same name had identical
  bytes. The two TAR hashes differed. Their file order and modification
  times differed, while all regular paths and contents agreed. The
  Windows kit had the same 489 distinct names and contents.
- For `0caf8165`, `35097ab0`, `6860e960`, `af03720d`, `c77a5a00`
  and `e2845a6c` the three acquisition sets matched on 486 names
  and contents each. The two Linux input paths and hashes agreed per
  revision. Preserve the [filtered alternatives](source-duties-e2845a6c.md)
  separately from these original downloads.
- All 14 portable TARs, 14 Flatpaks and seven Notebook executables
  matched their Linux source or compiler records. A Notebook compiler
  record is internal to its own ZIP. It is not proof of an independent
  compilation. Keep the [Windows operator evidence](microsoft-operator-e2845a6c.md)
  and [WiX source and tool obligations](wix-operator-e2845a6c.md) separate.
  The corresponding project tree does not include every external SDK
  or establish historical host entitlement.

## Repeat the historical checks offline

Use a private Linux x64 host with Bash, Python 3.12 or 3.13, Git,
GNU coreutils and unzip. Use a full observer checkout on `rewrite/rust`
containing the seven revisions. Set `records` to the directory of the
seven authenticated `IFW-<short revision>-private-qa.zip` files, the
operator evidence ZIP and the report below. The checker reads the
original ZIPs in place. Reserve 2 GiB of temporary space. Disconnect
network access and use a new temporary directory.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
qa=tools/rust-qa/prototype/offline
proof="$records/IFW-18d3aa6f-source-receipts.zip"
echo "78ca21a2dc51967c513c85d194d29bf93dfeb6648d78d886ab188b852d35d369  $proof" | sha256sum --strict -c -
unzip -q "$proof" -d "$area/report"
(cd "$area/report" && sha256sum --strict -c SHA256SUMS)
unzip -p "$records/IFW-e2845a6c-operator-evidence.zip" worksheet.tsv > "$area/worksheet.tsv"
python3 -IB "$qa/linux_source_clocks.py" "$area/worksheet.tsv" "$area/linux.tsv"
cmp "$area/linux.tsv" "$area/report/linux.tsv"
python3 -IB "$area/report/repeat.py" "$records" > "$area/packs.jsonl"
cmp "$area/packs.jsonl" "$area/report/packs.jsonl"
```

Expect Linux TSV SHA-256 `497e6eb7ad3f295326dae62843751722308c7fd483e41b1a2a8009e07e964ca8`
and seven JSON lines with SHA-256
`f7e6f04644f8b3c25486269f6fa3df81888f9a6d2d2437c3dcf0cab050891047`.
Both Python versions reproduced the reports. The private evidence ZIP
contains the listing snapshots, replay reader, project license and reports.
Keep contracts and personal information outside it.

## Verify a new private candidate

Use only authorized original downloads and an independently trusted
repository manifest for the complete product revision. Obtain both
fresh [Actions listings](candidate-access-e2845a6c.md#retention-for-new-candidate-runs)
and verify attempt, source, permissions and available periods separately.
Set `revision` to the full product commit, `archives` to the directory
of original ZIPs, `linux` and `windows` to the listing JSON files.
From the full observer checkout run the following in a fresh private area.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/candidate_receipt.py" "$revision" "$archives" "$linux" "$windows" \
    --require-unexpired --project-report "$area/projects.json" > "$area/verified.json"
python3 -IB "$qa/candidate_project.py" restore "$revision" "$area/verified.json" \
    "$archives/windows-project-sources-$revision.zip" "$area/early"
```

A new set must have 23 exact names. The original workflow revision
determines which names are required. The Windows prerequisite must
cover all twelve later listings. Each Linux source listing must cover
its own portable package and Flatpak, plus Notebook on x64. Programs
may start in the same recorded second and must expire strictly earlier.
The three Linux JSON reports are excluded from the program comparison.
The optional `--require-unexpired` checks the saved service flags only.
Omit it for an archival readback after expiry. Never treat a stale
snapshot as proof of availability today.

The new receipt command always checks all four packs before printing
the receipt. For historical sets the additional pack check is requested
with `--project-report`. Across all 78 checked-in historical manifests,
72 matched the original 20 names and five matched the later 22.
The [19-file failed run](candidate-artifacts.md#replacement-build-at-a531bdfd)
remains incomplete. Its x64 Immich report was absent.

For a separate recipient an authenticated single project entry under
`windows-project-sources` in the same JSON format is sufficient for
`restore`. Authenticate the receipt independently of the ZIP. The
import rejects changed size or digest, invalid IDs, duplicate names,
links, unrelated members or mismatched Git contents before exposing the
directory. Set `PROJECT=$area/early` and `REVISION=$revision` for the
[isolated recovery](../../tools/rust-qa/prototype/offline/candidate-project.md)
and [compiler trial](windows-project-recovery.md). Record the real
recipient's results and [native tests](candidate-checks.md) separately.

The 23-file comparison passed on synthetic inputs. The import restored
the real `18d3aa6f` tree from a locally packaged ZIP with a synthetic
receipt. No private hosted 23-file run, recipient account, native
Windows installation or GNOME acceptance was exercised.
