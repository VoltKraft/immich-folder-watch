"""Private supplement to the e2845a6c public MSI record. Read files only, never run a compiler."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
READER = '1006881ad58f14c21bd2544e1ecec94ac0020655f7e91f42850b115e025bb1cd'
if hashlib.sha256((HERE / 'recipient_record.py').read_bytes()).hexdigest() != READER:
    raise ValueError('Different public observer')
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import recipient_record as public
if __name__ == '__main__':
    sys.path.pop(0)

digest, encode, require = public.digest, public.encode, public.require
ID = '17383916296'
MSI = 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff'
SDK = '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0'
TAR = '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
# Both original SDK receipts, excluding just the two variable raw pack hashes.
RECEIPT = '1675cf3104b81125a564738fa552ea53bca7ae8a1201130601335348c18d33c4'
TOOLS = {
    'project.pack': public.PACK,
    'recipient_msi.py': public.BIND[0]['recipient_msi.py'],
    'wix_sdk_offline.py': '8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde',
}
SELECTION = {
    'wix_sources.py': 'c1982874f0ee19fdb19ccf48cd3d4228c163b4dade81c75642ebcf1d04862d1e',
    'wix_sdk_selected.py': '4cd04cac2cb32c6415f0c92005c5f75f24a181a6ad160a568c1a06b0b9af701b',
}
INPUTS = {
    'whole': '229e23b941f6c47252019ec47573d4cbe37f6a87a09071035f75fb42cd94ef17',
    'selected': 'ffaaf2a882c5e825fe0f590380319ae635f6eda2a59aa5a2ac079df27fa6d435',
}
# Both SDK preflights without the per-host source compression digest.
PREVIEW = {
    'whole': '341944427e8a16ecced2a398f7149ee5c8d88603b58b64e242abc4b5f42999c0',
    'selected': '046dcd481dfff910886ade45e866247b4c629b2e7a8610283685853ee7f586fc',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def valid(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def directory(path):
    require(path.is_dir() and not path.is_symlink() and not path.is_junction(), 'Expected direct directory')
    return path


def inputs_for(route, area):
    tools = TOOLS | (SELECTION if route == 'selected' else {})
    directory(area)
    require(all(digest(area / name) == pin for name, pin in tools.items()), 'Different SDK recipe')
    files = {p.name: digest(p) for p in directory(area / 'inputs').iterdir()}
    require(sha(encode(files)) == INPUTS[route], 'Unexpected SDK inputs')
    return files


def source_identity(route, value):
    require(valid(value) and (value == TAR) == (route == 'whole'), 'Different WiX source route')


def regular(path):
    require(path.is_file() and not path.is_symlink(), 'Expected regular report')
    return path.read_bytes()


def preview(route, raw, built):
    report = json.loads(raw)
    require(raw == encode(report) and report['sdkBuilt'] is built, 'Different SDK build status or format')
    if built and route == 'selected':
        require(report.pop('sdkSha256') == SDK, 'Unexpected selected SDK')
    report['sdkBuilt'] = False
    effective = report['inputs'].pop('wix.tar.gz')
    source_identity(route, effective)
    require(sha(encode(report)) == PREVIEW[route], 'Different SDK preview')
    return effective


def sdk_record(raw, effective):
    """Pin the entire SDK receipt including compiler inputs, tools and both synthetic targets."""
    data = json.loads(raw)
    require(raw == encode(data).replace(b'\n', b'\r\n') and data['sourceSha256'] == effective,
            'Different SDK receipt or source')
    data['sourceSha256'] = TAR
    packs = data['package'].pop('rawPackSha256')
    require(isinstance(packs, list) and len(packs) == 2 and all(map(valid, packs)), 'Invalid pack hashes')
    require(sha(encode(data)) == RECEIPT, 'Different SDK compilation')
    return packs


def public_record(record, log):
    notes = digest(log)
    require(notes not in {MSI, SDK, *public.PUBLIC[ID].values()}, 'Keep trial notes separate')
    expected = dict(artifactId=ID, revision=public.REVISION, member='prototype.msi',
                    inputSha256=public.PUBLIC[ID], receivedSha256=MSI, rebuiltSha256=MSI, logSha256=notes)
    require(regular(record) == encode(expected), 'Expected a matching public MSI record and log')
    return sha(encode(expected))


def supplement(route, record_hash, source, raw):
    source_identity(route, source)
    packs = sdk_record(raw, source)
    return dict(artifactId=ID, revision=public.REVISION, route=route, publicRecordSha256=record_hash,
                sdkInputMapSha256=INPUTS[route], sdkPreviewWithoutArchiveSha256=PREVIEW[route],
                effectiveSourceSha256=source, sdkReceiptSha256=sha(raw), rawPackSha256=packs,
                normalizedSdkSha256=SDK, linkedReceiptSha256=public.BIND[0]['build.json'], linkedMsiSha256=MSI,
                independentRecipientVerified=False, accessVerified=False, distributionApproved=False)


def preflight(route, inputs, area, report):
    public.public_files(inputs, public.PUBLIC[ID])
    files = inputs_for(route, area)
    source = preview(route, regular(report), False)
    return dict(route=route, publicFiles=len(public.PUBLIC[ID]), sdkInputs=len(files), effectiveSourceSha256=source,
                sdkBuilt=False, productMsiBuilt=False, independentRecipientVerified=False, distributionApproved=False)


def observe(route, inputs, area, private, record, log, output):
    parent = output.parent.resolve(strict=True)
    require(all(not parent.is_relative_to(p.resolve(strict=True)) for p in (inputs, area, private)),
            'Keep the supplement outside the input and build trees')
    public.public_files(inputs, public.PUBLIC[ID])
    record_hash = public_record(record, log)
    inputs_for(route, area)
    before, after = ('preview.json', 'selected.json') if route == 'selected' else ('inputs.json', 'local.json')
    source = preview(route, regular(area / before), False)
    require(source == preview(route, regular(area / after), True), 'Different preflight and build inputs')
    folder = directory(area / 'sdk')
    require(digest(folder / 'private.nupkg') == SDK, 'Different SDK package')
    data = supplement(route, record_hash, source, regular(folder / 'sdk.json'))
    directory(private)
    for name, pin in public.BIND[0].items():
        require(digest(private / name) == pin, 'Different native binding input')
    linked = directory(private / 'linked')
    receipt = linked / 'build.json'
    require(digest(linked / 'prototype.msi') == MSI and digest(receipt) == data['linkedReceiptSha256'],
            'Different linked MSI or receipt')
    originals = (private / 'build.json', inputs / 'binding/build.json', inputs / 'out/historical-build.json')
    require(not any(receipt.samefile(path) for path in originals), 'Expected separate linked receipt')
    with output.open('xb') as stream:
        stream.write(encode(data))


def check(route, inventory, archive, record, log, evidence):
    record_hash = public_record(record, log)
    result = public.check(inventory, archive, record, log, public=True)
    require(result['recordSha256'] == record_hash, 'Different public record')
    raw = regular(evidence)
    data = json.loads(raw)
    source = data['effectiveSourceSha256']
    # The authenticated original ZIP supplies every other field. No SDK binary leaves the VM.
    with ZipFile(archive) as z:
        original = z.read('sdk.json')
    sdk_record(original, TAR)
    expected = json.loads(original)
    expected['sourceSha256'] = source
    expected['package']['rawPackSha256'] = data['rawPackSha256']
    reconstructed = encode(expected).replace(b'\n', b'\r\n')
    require(raw == encode(supplement(route, record_hash, source, reconstructed)), 'Different SDK supplement')
    return dict(result, route=route, supplementSha256=sha(raw), sdkReceiptMatched=True,
                sameAsOriginalSdkReceipt=original == reconstructed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode, fields in [('preflight', 'inputs area report'), ('observe', 'inputs area private record log output'),
                         ('check', 'inventory archive record log evidence')]:
        command = modes.add_parser(mode)
        command.add_argument('route', choices=INPUTS)
        for name in fields.split():
            command.add_argument(name, type=Path)
    options = vars(parser.parse_args())
    result = {'check': check, 'observe': observe, 'preflight': preflight}[options.pop('mode')](**options)
    if result is not None:
        sys.stdout.buffer.write(encode(result))
