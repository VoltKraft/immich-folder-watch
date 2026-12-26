# Windows x64 checks at da922da4

The [software redraw change](../status.md#windows-software-redraws-after-reopening)
was measured at commit `da922da40ca56f49b83807323fc0fddfe8bf7542`, tree
`cd7253d557e81b59478efda8e5bd174caa1d758b`, first-parent count 2,854.
The private GNU LLVM build on Linux produced one compiler pair. Both
portable assemblies matched, both program links replayed and the two
starter links matched. The offline source kit passed readback of all
500 entries. This comparison used the portable ZIP. No MSI was built.

| Record | SHA-256 |
| --- | --- |
| Package | `ecf362269dfcfb4417bdbe05c046c7873348729ca4d509e98989015705f0ec62` |
| Package receipt | `2bfddc7c83bba620f131b40d954233b638a7c79b33ae1174a5e65c9b392a6e22` |
| Editor | `53aa786eb63206650abc35fa5a46b40a05222d8ab73949725a0820394ec3bcab` |
| Worker | `c78e803034a5af9bc846b118d3481a9fb8ff38382d107698f202b3d7f5534770` |
| Source TAR | `0431b4a94288d119e53f326f81762f5296ec929ffacdbdc2ff507622baac3655` |
| Build verification | `d0bd1141c618300c4da2a71060c78763a290ae4dae252c5b371376c9d00e0b22` |
| Measurement binding | `68a3217231008d70862a8aec72fa76819e5e3c145906cc7c24871b05428f11fa` |

## Windows resource comparison

The ordinary package passed all eleven limits on the first attempt.
The [existing observer](../../tools/rust-qa/windows-local/desktop-connection/product_budget/README.md)
measured the installed WPF 3.0.4 application and the portable Rust
pair in one fresh, disconnected Windows x64 guest with 3,072 MiB of
memory. The WPF measurements set the limits before the Rust trials.
The host independently recomputed the comparison from the guest
record. The supervisor verified shutdown and cleanup.

| Metric | .NET 3.0.4 | Rust | Limit |
| --- | ---: | ---: | ---: |
| Hidden CPU (% of one core) | 4.665 | 0.207 | 5.666 |
| Hidden presentations per second | 0.000 | 0.000 | 0.067 |
| Hidden working set (MiB) | 126.551 | 71.797 | 139.206 |
| Idle Close, p95 (ms) | 17.685 | 23.068 | 27.686 |
| Idle Open, p95 (ms) | 19.077 | 25.577 | 29.078 |
| Scan Close, p95 (ms) | 37.191 | 19.684 | 47.192 |
| Scan Open, p95 (ms) | 27.336 | 35.314 | 37.337 |
| Startup (ms) | 1381.252 | 418.902 | 1657.503 |
| Visible CPU (% of one core) | 3.835 | 0.104 | 4.836 |
| Visible presentations per second | 0.066 | 0.000 | 0.134 |
| Visible working set (MiB) | 128.949 | 74.090 | 141.845 |

The narrowest Open margin was 2.0234 ms during a scan. The
[previous comparison](local-fb94533f.md#windows-resource-comparison)
used a different editor and a different WPF sample. One successful
comparison does not establish how much each change contributed.

| Record | SHA-256 |
| --- | --- |
| Native observation | `f90926ee862525ca7cdfc41a82ad2b310deb3eb9c7a78ea727c6ce783e1a7b66` |
| Installation | `d8f7160339efc58b5397665affc084ccb0424bfa5cd59690b43b7bbb6f520852` |
| Result | `dcc7147a9ba51a5c6f680d23c18cbd48ba51f550d4afe1173177fbf4a019544a` |
| Verification | `f1025323774e30460f0578dfd2d5c7c2786d54df0200b2ee6b37279e19438c77` |

## Hosted checks at 3f704e5f

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51854888331),
[native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51854883044),
[Ubuntu](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51854883072)
and [Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51854883018)
passed on the parent revision. Four private VM jobs skipped on the
public repository. These runs supply no package results for da922da4.

Both [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51854888337)
matched the source trees, 254 file hashes and extracted paths per
target. Each completed the same 40 queries and 20 security rules as
the [earlier run](local-089b679d.md#codeql-coverage). Neither had an
analysis error. Windows reported no findings. The Linux gate failed
on both existing `rust/weak-sensitive-data-hashing` findings in
`digest_proxy.rs` at lines 28 and 29. Both remain open.

| Target | Download SHA-256 | SARIF SHA-256 |
| --- | --- | --- |
| Linux x64 | `77f45ed976be618379fc5c7c8d3aa831b5c161ea8e0c075bf074fee024cc0e31` | `d637afb70e3fe8156828e8a593bf186f4a73bd7a0cf2d909342c5fa8583175a2` |
| Windows x64 | `9ec18400e47e580de0a52233924c30738fe7cae660a29bef0a7504646e50b8b3` | `3dce2710f8cd1bc40ec2b77fbb6a81f7cff15dcee3c2cf2110550a76e3c5b778` |

## Three Windows desktop checks

The [tray test](../../tools/rust-qa/prototype/shipping-handover/windows/tray-minimized.md),
the desktop without a tray and the [device recovery test](../../tools/rust-qa/windows-device-recovery/README.md)
passed on their first attempts. Each ran in a separate copy of the
same fresh offline Windows x64 installation with 3,072 MiB of memory.
A second reading of the three guest records reproduced the report.

The three tray profiles covered activation after closing a minimized
or visible window, background launch, Restart and Quit with a pending
connection check. The restart profile recorded two watcher starts
and two stops. Without a tray the ordinary application could still
return to its editor and quit.

The ordinary editor supplied the typing control. The separate
diagnostic builds produced identical executables and compiler
records. The diagnostic covered a refused device creation, two
refusals and device removal while visible and hidden. It used the
ordinary worker and stayed outside the ZIP.

| Record | SHA-256 |
| --- | --- |
| Diagnostic editor | `281dfde232d654a8da178d59fdca231e3ea7e633b9aae963ef677ede203863ab` |
| Diagnostic compiler receipt | `cfb0ce85321ca3dcae398e2f24fbb29ee438d509ed1b47197acaf6a3a65dda5e` |
| Observer binding | `e58f8e65b5fba3cd4e0b905b748f5fae4ab29441e6a153eeea5f282c8bc64034` |
| Tray result | `bd7cbad86510a07d246786e75bfbec3608a644f319aefaad035fa94dc974a691` |
| No-tray result | `d51031254ee3465b243239afc853bbc6b407b21ef88ffed9a9dd021cf769e8dc` |
| Device result | `b5144efadca06680559259aaa5726efe5cef75f9465cabc050708bfb8a1f92f4` |
| Combined verification | `7d33d1a2706108b65594f9253daadc3b88284ece4fec76c026c27d6e73c59776` |

## Japanese text entry and virtual monitors

Both trials passed on their first attempts with the same portable
pair in separate fresh Windows x64 guests with 3,072 MiB of RAM.
The host reproduced both reports and verified shutdown and cleanup.

- In the disconnected guest the Japanese input method composed the
  last character of `Albumあ`, cancelled it, then entered it again.
  The editor saved `Albumあ`. The test restored the original language
  list, keyboard layout and absence of the temporary language feature.
- The display guest used restricted loopback RDP with virtual monitors
  at 96 and 192 DPI. The observer counted 475 and 1,730 changed pixels
  respectively. Discarding the draft left the settings unchanged.
  This observation covers virtual monitors only.

| Trial | Result SHA-256 | Verification SHA-256 |
| --- | --- | --- |
| Japanese input | `83441d4e64f129ab43d1033ad0d1949775177f3c191474ab66fc257d27fc6bb3` | `3d5816b741648669533d009984e7cb141f03db0c79e98b251cd8875f06cffb41` |
| Virtual monitors | `02bbbcdfa85e1f089648ecda5312adab99b8de702e30eacbed873fa8a48987c7` | `787684cdf0889ba07fa7cb6c1aac8fdb9a80dc777bd4e3346739b29a56542d4b` |
