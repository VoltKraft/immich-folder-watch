# Read a large WAL import in .NET after export

The [large import trial](imported_tombstone.md#large-first-backup) checks the
first backup and two worker starts. [large_import_return.py](large_import_return.py)
adds a final `export-for-dotnet` scan and opens copies of the returned files
with the [shipping readers](../checkpoint.py). It uses the packaged Linux x64
worker, synthetic media and a loopback peer. The donor has a large SQLite
freelist and one mapped file. This exercises database size and WAL recovery
separately from high row counts or a writable desktop switch.

Use the verified worker and the same .NET 10.0.12 host, release
`StorageReadback.dll` and ICU library as the
[checkpoint comparison](../checkpoint_container.py). Set `worker`, `dotnet`,
`reader` and `icu` to those files. Set `checks` to a new private directory
on a healthy local filesystem with several GiB free. Use one core and run
one case at a time. Start each case with at least 7.5 GiB available RAM.

```sh
set -eu
umask 077
qa=tools/rust-qa/prototype
cpu=$(awk '/^Cpus_allowed_list:/{split($2,a,/[-,]/);print a[1]}' /proc/self/status)
mkdir "$checks"
printf '127.0.0.1 localhost\n' > "$checks/hosts"
printf 'tester:x:%s:%s:Test:/tmp:/bin/false\n' "$(id -u)" "$(id -g)" > "$checks/passwd"
taskset -c "$cpu" python3 -IB - "$qa" "$checks" "$worker" "$dotnet" "$reader" "$icu" <<'PY'
import hashlib, json, runpy, shutil, sys
from pathlib import Path
qa, checks, worker, dotnet, reader, icu = map(Path, sys.argv[1:])
trial = checks/'trial'
stage = runpy.run_path(str(qa/'checkpoint_container.py'))['stage']
inputs = stage(trial, worker, dotnet.resolve(strict=True), reader, icu)
for name in ('connection_stop.py', 'connection_status.py', 'shipping-handover/first_claim.py',
             'shipping-handover/imported_tombstone.py', 'shipping-handover/large_import_return.py'):
    path = trial/Path(name).name
    shutil.copyfile(qa/name, path)
    inputs[name] = hashlib.sha256(path.read_bytes()).hexdigest()
(checks/'inputs.json').write_text(json.dumps(inputs, sort_keys=True, indent=2)+'\n')
PY
for trial in exact oneTickLater; do
  while [ "$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)" -lt 7864320 ]; do sleep 15; done
  private=$(mktemp -d "$checks/private.XXXXXXXX")
  taskset -c "$cpu" bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin --setenv HOME /tmp \
    --setenv DOTNET_ROOT /trial/runtime --setenv DOTNET_PROCESSOR_COUNT 1 --setenv LD_LIBRARY_PATH /trial/icu \
    --setenv DOTNET_CLI_TELEMETRY_OPTOUT 1 --setenv DOTNET_CLI_HOME /tmp --setenv DOTNET_EnableDiagnostics 0 \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --ro-bind /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt \
    --ro-bind "$checks/hosts" /etc/hosts --ro-bind "$checks/passwd" /etc/passwd \
    --proc /proc --dev /dev --bind "$private" /tmp --ro-bind "$checks/trial" /trial --chdir /tmp \
    python3 -IB /trial/large_import_return.py /trial/worker --dotnet /trial/runtime/dotnet \
      --reader /trial/reader/StorageReadback.dll --case "$trial" > "$checks/$trial.partial"
  rmdir "$private"
  mv "$checks/$trial.partial" "$checks/$trial.json"
done
```

In `exact` save the German language before the first scan. In `oneTickLater`
use the imported settings unchanged and extend the mark by 100 ns.
Check one upload, one unchanged file on restart and no repeat on export.
The return copy must match the new sealed generation and contain the
same four tables and row IDs as the stopped profile. Compare the returned
YAML bytes with the selected revision. The .NET configuration reader checks
the source and retry limit in editing and normalized views. The native
mapping reader checks both the source list and the individual uploaded
file, plus the empty timestamp repair list. The clock reader must return
the same tick count as the account row and the export receipt.
