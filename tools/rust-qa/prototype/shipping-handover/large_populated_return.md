# Read all 320,000 historical mappings after returning to .NET

[large_populated_return.py](large_populated_return.py) extends the
[populated import](large-populated.md) with a final `export-for-dotnet`
and a comparison against the Linux x64 shipping readers. It starts with
a fresh synthetic donor, a committed WAL, 320,000 retired account rows
and one active photo. The [freelist comparison](large-import-return.md)
supplies the verified tools. No former profile or real media are reused.

Use Python 3.12 or later on Linux x64. From the repository root set
`previous` to the absolute directory holding the verified `inputs.json`
and `trial/` from the freelist comparison for the same package. Confirm
that manifest against the package and .NET reader receipts before use.
Set `checks` to a new absolute path on a healthy local disk. Leave
several GiB available for the private profiles. Run without other heavy
work. The example uses one CPU, a private loopback network, a 1,490 MiB
memory limit shared by all processes and no swap.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/shipping-handover
schema=rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql
mkdir "$checks"
export TMPDIR="$checks"
python3 -B "$qa/large_populated_return_test.py" -v > "$checks/tests.log" 2>&1
printf '127.0.0.1 localhost\n' > "$checks/hosts"
printf 'tester:x:%s:%s:Test:/tmp:/bin/false\n' "$(id -u)" "$(id -g)" > "$checks/passwd"
cpu=$(awk '/^Cpus_allowed_list:/{split($2,a,/[-,]/);print a[1]}' /proc/self/status)
taskset -c "$cpu" python3 -IB - "$previous" "$checks" "$qa" "$schema" <<'PY'
import hashlib, json, shutil, sys
from pathlib import Path
previous, checks, qa, schema = map(Path, sys.argv[1:])
trial = checks/'trial'
trial.mkdir()
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
original = json.loads((previous/'inputs.json').read_text())
inputs = {name.removeprefix('shipping-handover/'): sha for name, sha in original.items()}
assert len(inputs) == len(original)
for name, sha in inputs.items():
    source = previous/'trial'/name
    assert source.resolve(strict=True).is_relative_to((previous/'trial').resolve())
    assert digest(source) == sha
    target = trial/name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(source, target)
for path in (qa/'large_populated.py', qa/'large_populated_return.py', schema):
    assert path.name not in inputs
    inputs[path.name] = digest(path)
    shutil.copyfile(path, trial/path.name)
assert all(digest(trial/name) == sha for name, sha in inputs.items())
(checks/'inputs.json').write_text(json.dumps(inputs, sort_keys=True, indent=2)+'\n')
PY
mkdir "$checks/private"
systemd-run --user --scope --quiet -p MemoryMax=1490M -p MemorySwapMax=0 \
  -p AllowedCPUs="$cpu" -p CPUQuota=95% -p CPUWeight=10 -p IOWeight=10 \
  nice -n 19 ionice -c 2 -n 7 bash -s -- "$checks" <<'SH'
set -eu
checks=$1
group=/sys/fs/cgroup$(cut -d : -f3 /proc/self/cgroup)
trap 'cat "$group"/memory.{max,peak,events} > "$checks/memory.log"' EXIT
test "$(cat "$group/memory.max")" -le 1572864000
test "$(cat "$group/memory.swap.max")" = 0
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin --setenv HOME /tmp \
  --setenv DOTNET_ROOT /trial/runtime --setenv DOTNET_PROCESSOR_COUNT 1 --setenv LD_LIBRARY_PATH /trial/icu \
  --setenv DOTNET_CLI_TELEMETRY_OPTOUT 1 --setenv DOTNET_CLI_HOME /tmp --setenv DOTNET_EnableDiagnostics 0 \
  --setenv DOTNET_GCHeapHardLimit 18000000 \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt \
  --ro-bind "$checks/hosts" /etc/hosts --ro-bind "$checks/passwd" /etc/passwd \
  --proc /proc --dev /dev --bind "$checks/private" /tmp --ro-bind "$checks/trial" /trial --chdir /tmp \
  python3 -IB /trial/large_populated_return.py /trial/worker /trial/sensitive.sql \
    --dotnet /trial/runtime/dotnet --reader /trial/reader/StorageReadback.dll \
    > "$checks/report.partial" 2> "$checks/stderr.log"
SH
rmdir "$checks/private"
mv "$checks/report.partial" "$checks/report.json"
(cd "$checks" && sha256sum inputs.json tests.log memory.log stderr.log report.json > evidence.sha256)
```

Compare both manifest headers, both payload hashes and the selected YAML
revision. The first generation retains the expired mark. The returned
generation has the single replacement upload on row 320,001 and the same
clock as the restarted worker. Require the [independently reconstructed
history digest](large-populated.md) for all historical columns, row IDs and
the retired clock. Recheck the live database and both disposable .NET
database copies after readback. The original donor, registration records,
first backup and photo identities must remain unchanged.

The shipping [source reader](../../storage/dotnet/ProductSourceReads.cs)
checks the active source list, repairs and point lookup. It also checks
40 batches of 8,000 individual historical lookups against the exported
fields. A missing row or a change to any projected field fails the run.
The clock reader checks both accounts to the tick. The two YAML views
check the folder and retry limit. Only SQLite exposes the row IDs. This
trial covers readback of a retired account with one active mapping.
A full list operation on 320,000 active rows, a writable desktop return
and Windows execution remain separate comparisons.
