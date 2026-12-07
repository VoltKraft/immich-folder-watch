"""Read Windows Installer's own event records after a failed private transaction."""
import json
import os
from pathlib import Path
import re
import runpy
import sys

if os.environ['COMPUTERNAME'] != 'IFW-DESKTOP-QA' or os.environ['USERNAME'] != 'ifw-ui':
    raise SystemExit('Expected the disposable standard account.')
source = runpy.run_path(str(Path(__file__).with_name('cutover_events.py')))
events = [[e['recordId'], e['code'], ' '.join(e['data'])[:250]] for e in source['records'](source['installer_xml']())
          if e['code'] not in (1040, 1042)]
diagnosis = dict(events=events[:15], installed={})
for base in ('Immich Folder Watch/bin/ImmichFolderWatch.exe','Immich Folder Watch Rust Successor/immich-folder-watch.exe'):
    p = Path(os.environ['ProgramFiles'])/base
    diagnosis['installed'][p.name] = p.stat().st_ino if p.exists() else None
folders = [Path(os.environ['TEMP']), Path(os.environ['SystemRoot'])/'Temp',
           Path(os.environ['SystemRoot'])/'System32/config/systemprofile/AppData/Local/Temp']
diagnosis['msiLogs'] = {}
for path in folders:
    try:
        found = [e for e in path.iterdir() if e.name.lower().startswith('msi') and e.suffix.lower() == '.log']
        diagnosis['msiLogs'][str(path)] = [[p.name, p.stat().st_size] for p in found[:6]]
    except OSError as err:
        diagnosis['msiLogs'][str(path)] = {'winerror':err.winerror}
print('Native Windows Installer event observation '+json.dumps(diagnosis),file=sys.stderr)
task_error = Path('C:/ifw-runtime/msi-state/task-error.log')
if (task_error.is_file() and Path('C:/ifw-runtime/prototype-msi/cutover_bound_minor.py').is_file()):
    # PowerShell emits its failing cmdlet before the Python traceback. Only read
    # the fixed provisioning task in this isolated guest.
    prefix = task_error.read_bytes().split(b'Traceback (most recent call last):', 1)[0]
    matches = re.findall(rb'HRESULT (0x[0-9a-fA-F]{8}),(Register-ScheduledTask|Start-ScheduledTask)\b', prefix)
    labels = [' '.join(field.decode('ascii') for field in pair) for pair in matches]
    print('Bound update task errors '+json.dumps(labels),file=sys.stderr)
sys.exit(1)
