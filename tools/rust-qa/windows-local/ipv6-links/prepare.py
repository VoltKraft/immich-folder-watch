"""Prepare the native Windows DLL readers and ordinary worker for an isolated IPv6 trial."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
PROTOTYPE = HERE.parents[1] / 'prototype'
REFERENCE = runpy.run_path(str(PROTOTYPE/'offline_connection_check.py'))
WPF_RECEIPT = 'e76b89282d1d2eb9ff0fb9bc9aca08925d6d274961545cb4884107a8f253d1ed'
MSI = '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
RUNTIME = 'da3947e6acbb5228e4e987c7585aa40ce2d7000856e3da0804e6ee3771e806dc'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare(shipping, signed, sdk, package, receipt_file, output):
    receipt = json.loads(receipt_file.read_bytes())
    assert digest(package) == receipt['packageSha256'] == receipt['repeatSha256']
    control = shipping/'shipping-worker.json'
    assert digest(control) == WPF_RECEIPT
    claim = json.loads(control.read_bytes())
    assert claim['msiSha256'] == MSI and claim['runtimeSha256'] == digest(shipping/'runtime.zip') == RUNTIME
    assert claim['workerArchiveSha256'] == digest(shipping/'msi-worker.zip')
    signed_sha = REFERENCE['SIGNED']
    assert all(digest(signed/name) == sha for name, sha in signed_sha.items())
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp)/'media'
        native = stage/'wpf'; portable = stage/'signed'
        native.mkdir(parents=True)
        with zipfile.ZipFile(shipping/'msi-worker.zip') as archive:
            for name, sha in claim['msiFiles'].items():
                assert Path(name).name == name and '\\' not in name
                target = native/name
                target.write_bytes(archive.read(name))
                assert digest(target) == sha
        with zipfile.ZipFile(shipping/'runtime.zip') as archive:
            archive.extractall(stage/'runtime')
        shutil.copytree(native, portable)
        for name in signed_sha:
            shutil.copyfile(signed/name, portable/name)
        references = sorted((sdk/'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
        assert references
        subprocess.run([sdk/'dotnet', sdk/'sdk/10.0.401/Roslyn/bincore/csc.dll', '-nologo','-deterministic',
                        '-nostdlib','-target:exe','-out:'+str(native/'SavedConnection.dll'),
                        *['-reference:'+str(p) for p in references+[native/n for n in signed_sha]],
                        HERE/'SavedConnection.cs'], check=True, timeout=30)
        shutil.copyfile(native/'SavedConnection.dll', portable/'SavedConnection.dll')
        worker = 'immich-folder-watch-worker.exe'
        with zipfile.ZipFile(package) as archive:
            prefix = 'immich-folder-watch-windows-x64/'
            assert archive.read(prefix+'REVISION.txt').decode().strip() == receipt['revision']
            (stage/worker).write_bytes(archive.read(prefix+worker))
        assert digest(stage/worker) == receipt['entries'][worker]
        shutil.copyfile(HERE/'guest.py',stage/'guest.py')
        files = {f.relative_to(stage).as_posix():digest(f) for f in stage.rglob('*') if f.is_file()}
        inputs = dict(revision=receipt['revision'], packageSha256=receipt['packageSha256'], sourceMsiSha256=MSI,
                      readerSourceSha256=digest(HERE/'SavedConnection.cs'), receipts=dict(signed=signed_sha,
                      wpf={name:claim['msiFiles'][name] for name in signed_sha}), files=files)
        (stage/'inputs.json').write_text(json.dumps(inputs,indent=2,sort_keys=True)+'\n')
        stage.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('shipping','signed','sdk','package','receipt','output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    prepare(*(p.resolve() for p in vars(args).values()))
