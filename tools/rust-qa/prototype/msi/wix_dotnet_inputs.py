"""Compare independently provisioned .NET SDK files with Microsoft's Windows ZIPs without executing them."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile


# Version-specific subtrees only. A shared installation has a single root host.
SDK6 = {
    'sdk/6.0.428': (2533, '1a69486e4d52396eda3918955d3362a8cd827cd245ff67462594869df5157673'),
    'packs/Microsoft.NETCore.App.Ref/6.0.36': (284, '90269e20fdb165787db0f07bcde5dfcbbe4c86e9d762c9f267d4e9835b651832'),
    'host/fxr/6.0.36': (1, 'f4d4d812fb94ae7c51f292ef264956ad8bb18d1d4955828a3a8c1500bc3b5f19'),
    'shared/Microsoft.NETCore.App/6.0.36': (224, '7f8b54f101d0db90cee766b21087601fc6e2a72499ee0ebfb44349a1a9a1fe97'),
}
SDK10 = {
    'sdk/10.0.401': (3757, '3a394e824a5777b3a7c0ea32e7d5f0c768c5ed312484b1ae99d95f07116d39fe'),
    'packs/Microsoft.NETCore.App.Ref/10.0.12': (348, '2899168b7896a0b00f7b88d5781399dc2ea31040793ec9c52f54da82c09ec1e7'),
    'host/fxr/10.0.12': (1, 'c9c5f0ca877eb96bab238b204b8c24c6a8bff0cf69f4a1c17c5d5692f1efda79'),
    'shared/Microsoft.NETCore.App/10.0.12': (189, 'ab39012310dd51a3bd84579c9c7be93846e1668daaebd7e978aa2a98356a4169'),
}
MEDIA = {
    'sdk6.zip': (SDK6,
                   'c027cb47b264a13e529f8c7f3ba33ac91152b56749c8681fede1d6cd48723ae1'
                   'e5f04a43bac1302ee81e35a5383f3e169654e5bb7c1d331dc11cce5a95052e32'),
    'sdk10.zip': (SDK10,
                   '24b670ad3d923bfcf47df6c3b034152398b42f6dbc388e10d783aee1cfb5e581'
                   '7d399fc0ae2a12cfa822a55e61d34830ccb15c50ef6efee437ab874bb7c79430'),
}
HOST = '21a46f1e5235cf4e844b9de5429f0e198b9c97a41f0503a66442f1d639ca3ee6'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(stream):
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def direct(path):
    require(not path.is_symlink() and not path.is_junction(), 'Indirect input: ' + path.name)
    return path


def regular(path):
    require(direct(path).is_file(), 'Expected a regular file: ' + path.name)
    return path


def summary(files):
    raw = json.dumps(files, sort_keys=True, separators=(',', ':')).encode()
    return len(files), hashlib.sha256(raw).hexdigest()


def from_zip(archive, name):
    prefix = name + '/'
    files = {}
    for entry in archive.infolist():
        if not entry.is_dir() and entry.filename.startswith(prefix):
            key = entry.filename[len(prefix):]
            require(key not in files, 'Duplicate SDK file')
            with archive.open(entry) as stream:
                files[key] = sha(stream)
    return summary(files)


def from_directory(root, name):
    folder = root
    for part in name.split('/'):
        folder = direct(folder / part)
        require(folder.is_dir(), 'Missing SDK directory: ' + name)
    files = {}
    pending = [folder]
    while pending:
        for path in pending.pop().iterdir():
            if direct(path).is_dir():
                pending.append(path)
            else:
                with regular(path).open('rb') as stream:
                    files[path.relative_to(folder).as_posix()] = sha(stream)
    return summary(files)


def compare(root, media):
    require(direct(root).is_dir(), 'Missing .NET input directory')
    result = {}
    host_digest = None
    for filename, (trees, expected) in MEDIA.items():
        if media:
            with regular(root / filename).open('rb') as stream:
                require(hashlib.file_digest(stream, 'sha512').hexdigest() == expected, 'Different ' + filename)
                with ZipFile(stream) as archive:
                    for name in trees:
                        result[name] = from_zip(archive, name)
                    if filename == 'sdk10.zip':
                        with archive.open('dotnet.exe') as host:
                            host_digest = sha(host)
        else:
            for name in trees:
                result[name] = from_directory(root, name)
    if not media:
        with regular(root / 'dotnet.exe').open('rb') as host:
            host_digest = sha(host)
    require(host_digest == HOST, 'Different shared dotnet.exe')
    for name, pin in (SDK6 | SDK10).items():
        require(result[name] == pin, 'Different SDK files under ' + name)
    return dict(trees=result, fileCount=1 + sum(count for count, _ in result.values()),
                dotnetExeSha256=host_digest, installedBuildVerified=False, entitlementVerified=False)


def check_temp(folder):
    # The original Burn project passes NetFxChainer.cpp to cl for netfxchainer.cpp.
    require(direct(folder).is_dir() and folder.samefile(tempfile.gettempdir()),
            'Python selected another temporary directory')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'netfxchainer.cpp'
        path.write_bytes(b'case check')
        other = path.with_name('NetFxChainer.cpp')
        require(other.is_file() and path.samefile(other), 'Use a case-insensitive temporary directory')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('media', 'installed', 'temp'))
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    if args.mode == 'temp':
        check_temp(args.directory)
        print('Temporary directory matched and lookup ignored case')
    else:
        report = compare(args.directory, args.mode == 'media')
        sys.stdout.buffer.write((json.dumps(report, sort_keys=True, indent=2) + '\n').encode())
