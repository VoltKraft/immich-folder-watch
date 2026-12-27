# Same-host GNOME measurements for the installed x64 products

This [RI-AC06](../../../../docs/project.md) comparison uses the signed
3.0.4 Avalonia Flatpak and the original
[Rust x64 Flatpak](../../../../docs/rust/candidate-artifacts.md)
at a revision pinned in [compare.py](compare.py). Use the test
driver that pins the candidate, which can follow the package commit.
Both run in the same disposable GNOME Wayland session on one rootful
Xwayland display. The common X11 path gives both clients the same mapping,
close, tray activation and XDamage observations. Record native Wayland
behavior and hardware graphics checks separately.

## Check repeated closes during development

Run the portable pair on the same isolated Xwayland display with
the public system CA bundle mounted read-only. Use a fresh output
directory and the directory of the extracted pair as `bin`.

```bash
python3 -B tools/rust-qa/performance/product/portable_close.py \
  "$bin/immich-folder-watch" "$bin/immich-folder-watch-worker" "$out"
```

Check 24 Close and tray Open cycles with new damage after each Open.
For 12 more pairs of cycles, close 25 ms after the window becomes
visible without waiting for damage. Require new damage on the following
Open, the same X11 window and watcher throughout, no uploads and normal
Quit. Use the installed comparison below for acceptance timings.

### Private x64 packages

Use the [package at 55eead68](../../../../docs/rust/candidate-artifacts.md#linux-x64-at-55eead68)
for the current comparison. Retain the measurements for
[239ac522](../../../../docs/rust/candidate-artifacts.md#linux-x64-at-239ac522) and
[1e7ddbf0](../../../../docs/rust/local-1e7ddbf0.md#linux-x64-package)
with their original packages. Keep [089b679d](../../../../docs/rust/local-089b679d.md#two-linux-data-consistency-failures)
and [d20952e9](../../../../docs/rust/local-d20952e9.md#windows-power-loss)
as excluded controls.
Set `bundle` to the selected Flatpak
beside its original `build.json`. Set `checks` to a private directory.
The portable trial checks each executable against its corresponding
installed file digest before creating the test directory.

```bash
qa=tools/rust-qa/performance/product
python3 -B "$qa/portable_close.py" "$bin/immich-folder-watch" \
  "$bin/immich-folder-watch-worker" "$checks/portable-close" --bundle "$bundle"
python3 -B "$qa/compare.py" --bundle "$bundle" --check-inputs
```

For installed trials append `--bundle "$bundle"` to each invocation of
`compare.py` below. The default still selects the earlier hosted build.

### Local pair at 20c5c34d

Keep [20c5c34d](../../../../docs/rust/local-20c5c34d.md#local-builds-and-replay)
and [107e3955](../../../../docs/rust/local-20c5c34d.md#checks-at-107e3955)
as excluded controls. To repeat either [private comparison](#private-x64-packages),
select the portable files, bundle and receipt from the same build.

## Run locally

Use the Linux x64 host with the private Flatpak inputs described in the
[signed handover](../../prototype/shipping-handover/README.md), the pinned
December 2 Platform and GL deployments, and the original candidate bundle
beside its `build.json`. The default path is under
`artifacts/rust/prototype/<full revision>/cloud-1219/rust-flatpak-x86_64/`.
Use `--bundle PATH` if that verified download lives elsewhere. Run from
the repository root with Python 3.12 or newer.

```bash
qa=tools/rust-qa/performance/product
revision=$(cd "$qa" && python3 -B -c 'import compare; print(compare.REVISION)')
out="artifacts/rust/prototype/$revision/cloud-1219/checks/gnome-budget"
python3 -B "$qa/compare.py" --check-inputs
python3 -B -m unittest discover -s "$qa" -p 'test_*.py'
```

The checks above read the local package digests and runtime pins or use
test data. They open no display. Wait for other VM, desktop and heavy build
work to finish before starting a session. Use a new directory each time.

```bash
python3 -B "$qa/compare.py" --smoke "$out/smoke-01"
python3 -B "$qa/compare.py" --output "$out/pair-01"
```

To capture application render counts, prepare the two
[measurement libraries](build_probes.py) in a fresh directory. Use
the same directory for the smoke test and comparison. Start with new
evidence directories and check the probe digests before each run.

```bash
probes=artifacts/rust/performance/product-probes-01
python3 -B "$qa/build_probes.py" "$probes"
python3 -B "$qa/compare.py" --probes "$probes" --check-inputs
python3 -B "$qa/compare.py" --probes "$probes" --smoke "$out/probe-smoke-01"
python3 -B "$qa/compare.py" --probes "$probes" --output "$out/probe-pair-01"
```

In this mode each trial adds a separate render launch in the private session.
Only that launch receives the read-only Avalonia or Vulkan observer
and its frame descriptor. It supplies the two render rates. Startup,
CPU, memory, scan response and XDamage budgets use the ordinary
launches. Check each trace for a single attachment, initial rendering
and at least one new presentation and damage event after reopening.
The smoke test checks attachment and reopening without measuring rates.

The smoke run verifies the original OSTree commit and its detached GPG
signature, opens each installed editor, checks directory access, hides the
window, uses its registered StatusNotifierItem to reopen it, checks the X
client identity and quits normally. It collects no budget measurements.
The full comparison independently repeats the signature and package checks.

Bubblewrap creates private process, IPC, user, mount and network namespaces.
The user installation, home, display, session buses, tray watcher, HTTP
peer and media stay inside the namespace. Only the evidence directory is
shared for writing. The API peer accepts synthetic data on loopback.
Keep the evidence private. No host Flatpak application is installed or
changed.

## Read the results

Each product gets three trials. Each trial has one idle launch and two
independent scan launches over the same 100,000 empty synthetic JPEG
entries in 100 directories. The original single scan at `448d53b9`
yielded only three Rust samples per action. Both products now use
the same fixed pair of scans regardless of the sample counts. Each launch
has a fresh recursive upload-new profile. The driver requires zero uploads
of pre-existing files, a normal Quit, the expected mounted database and
the original X client. For Rust it checks the packaged watch child too.
The .NET measurements and `reference-budget.json` are written and hashed
before the first Rust launch.

- Startup spans Flatpak launch to visible X11 window. The process sampler
  starts at the actual GUI PID and follows descendants, including the Rust
  watcher. After three seconds to settle, each visibility interval lasts
  fifteen seconds. Reopening must produce an XDamage event.
- Scan inputs alternate between WM_DELETE_WINDOW and tray Activate with
  a 25 ms pause. Pool only requests started between the first and last
  observed directory reads of their own launch for the trial p95. Each
  action needs five samples per trial, with at least one from each
  launch. Both launches must cover all 100 directories with at least two
  accesses per directory each. The observer uses unprivileged fanotify file handles on the private tmpfs.
  This leaves the application’s inotify quota unchanged. Directory reads cannot prove
  two complete inventories or identify every file visited.
- The [Linux budget rules](../linux.py) compare medians of the three
  trials. The timing allowance is the greater of 20% and 10 ms. For CPU
  it is the greater of 20% and one percentage point of a core. For RSS it
  is the greater of 10% and 4 MiB. The XDamage allowance is one rectangle
  per interval.

Inspect `session.log` if launch or identity checks fail. A completed
`result.json` lists all eleven decisions. `over-budget` takes precedence
over `partial`. Both return exit code 1. The uninstrumented comparison
leaves the two application render-pass rates open. XDamage measures
drawing notifications on the private X server. It cannot supply those
render-pass counts. Missing scan coverage also stays open. Use
`(cd "$out/pair-01" && sha256sum --check evidence.sha256)` to check the
retained measurements.
