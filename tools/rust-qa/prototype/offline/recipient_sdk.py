"""Private supplement to the e2845a6c public MSI record. Read files only, never run a compiler."""
import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path
import re
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
READER = 'd8fd36e25a861864d73b4de635b09e3cbeef1c37d0e98894c754ebdcf2cbcfac'
SUBSET_READER = 'd5041e5cdc3723dcfcf791d2f53c601f5e092e170f3d702840d5fd05aeff9f9a'
if hashlib.sha256((HERE / 'recipient_subset.py').read_bytes()).hexdigest() != SUBSET_READER:
    raise ValueError('Different subset observer')
if hashlib.sha256((HERE / 'recipient_record.py').read_bytes()).hexdigest() != READER:
    raise ValueError('Different public observer')
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import recipient_record as public
import recipient_subset as subset
if __name__ == '__main__':
    sys.path.pop(0)

digest, encode, require = public.digest, public.encode, public.require
ID = '17383916296'
MSI = 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff'
SDK = '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0'
TAR = '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
# The same subset can compress differently on a different host.
REFERENCE_ARCHIVES = {
    'whole': TAR,
    'selected': '02a3176573cd4d41a8b88b076c816540d913ab3209448f09027fd30471afadeb',
    'edited': 'de5e5d2b863a6b1c7724f79aa1cad6c6b16100bcacd0b5e4a3810b5022d9e726',
}
# Both original SDK receipts, excluding just the two variable raw pack hashes.
RECEIPT = '1675cf3104b81125a564738fa552ea53bca7ae8a1201130601335348c18d33c4'
TOOLS = {
    'project.pack': public.PACK,
    'recipient_msi.py': public.BIND[0]['recipient_msi.py'],
    'wix_sdk_offline.py': '8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde',
}
# Independent pins for the texts kept beside either authorized set of inputs.
NOTICES = {
    'LICENSE': public.PUBLIC_LINUX['kit/LICENSE'],
    'source-notices/LICENSE.TXT': 'dfdf2048787635215a6baf3b9d461dee89a2904d246787258a44f072a98d4786',
    'source-notices/OSMFEULA.txt': 'a992056365937ddea181a39c8204dfdc0ae664be356a00a0746df79d7b64283e',
    'source-notices/SimpleJson.txt': '1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3',
}
EDITED_NOTICES = {
    'source-notices/windows-sys-MIT.txt': 'c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383',
}
WEB = {
    'source-notices/Apache-2.0.txt': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
    'source-notices/bootstrap-3.4.1.txt': 'f2bc4d83a3c6e3733a229ff8039eba3ef481ea097323c5d0642107df857db4dc',
    'source-notices/bootstrap-4.3.1.txt': 'eaf003ef9d4321de625381657eaa69e0093fa6ab00c0201e3fd4847dd9878461',
}
SELECTION = {
    'wix_sources.py': 'c1982874f0ee19fdb19ccf48cd3d4228c163b4dade81c75642ebcf1d04862d1e',
    'wix_sdk_selected.py': 'bc5ea2bb1b3b819cbfdbfc4b3e1877c61b14010796e4835ccaeba6c10c3f05f8',
}
EDITED_READER = 'ebb390801d4aa3e99ad1a00621b7e5709234fa03351e6d5407bffbc478ceeb64'
# Deny only as trial notes. Verify archived evidence with the readers from its own checkout.
RETIRED_READERS = {
    'd04a0bd5873c5a05696255e1d49d7a4dfbf8a74a8dabbe6127cefb3113e5aa27',  # 07ab0d00 recipient_sdk.py
    '7693ab4ad6de1f603c7a3b6ddf7987c090c4fe3f4805f2e6f867b6b8b38ec36b',  # 94aac32f recipient_sdk.py
    'df61c1278f46fa1beee5646c2cc6fb92274d8a498d1c5fea4c314f54d86d1e86',  # 195eb3f4 recipient_sdk.py
    'bb9872e8559a35fbc7c09f9bacc2b194ec89610292b3d9e75065f029d3c462a8',  # 0c4496bc wix_sdk_selected.py
    '7e8961faa4b4f46b4686e8fe6cc0e5722f82053215b55d5166a0a392f7332b06',  # 0c4496bc recipient_sdk.py
    'c0d72259cdd90e11c35dca4d4de7d03a034bee360c6afb97123e2c6c6dbde344',  # 9d516c65 wix_sdk_selected.py
    'e19307bbd7ae87bc42c4a2cc1af7f3649eb035f2ebad13ff4a1aab2a3d279f65',  # 9d516c65 recipient_sdk.py
    'a3ea221cc5763dfcae15e529ce305bb1c6688baf8a8a584b1ccc5d957558d60e',  # wix_sdk_selected.py
    'a14bc6062368e4733a1cfad6494f09cfa3cfb1fadb7a4d80bbf83774e7c75a2a',  # recipient_sdk.py
}
RETIRED_EDITED_PREVIEWS = {
    'a2c2685ef89f0cb52db560fe2a3e155a6bd0bff5d76431d2f025b1974eb76c35',
    '8f6e5ed03c7a895980295a509f8ba11c1d92ea757bc1a10efc731ef995e63e77',
    '6d6d2d4847de4247e4e7a75152cd2a9510a2f66f72d404c03f0ae39587573729',
}
# The two staged guest readers and their exact media or installed reports.
HOST_CHECKS = {
    'wix_dotnet_inputs.py': '0647fd2abbdbfbcf4e44927b86a67d34d93b590d50978cc8aa9c0b5f30bc3d1d',
    'dotnet': '8d926b3e7c147f78e12fedccaafbc110890173d315093a5c98e0971d079e32bb',
    'wix_vs_inputs.py': '7ae05563c8ee427762c44060b6e0b3f868d5ed5532517aa3403a4c285bb54ef6',
    'vs': '1128ba1cba8ad6b8818abca35a35da4f7601dd4ca95cea3f0225d8ba9b892c56',
}
INPUTS = {
    'edited': 'f7a2146c79ae633c38ed627c0bc924e64b6427086ffceb75469be39956945b69',
    'whole': '229e23b941f6c47252019ec47573d4cbe37f6a87a09071035f75fb42cd94ef17',
    'selected': 'ffaaf2a882c5e825fe0f590380319ae635f6eda2a59aa5a2ac079df27fa6d435',
}
# SDK preflights without the per-host source compression digest.
PREVIEW = {
    'edited': '3951a323097f326db1449c14a097f1dc004670c7709642c0dd63ba7dc44e8149',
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


def separate(*paths):
    roots = [directory(path).resolve(strict=True) for path in paths]
    for left, right in combinations(roots, 2):
        require(not left.is_relative_to(right) and not right.is_relative_to(left),
                'Keep public, SDK and binding trees separate')
    return roots


def notices(route):
    if route == 'edited':
        return NOTICES | EDITED_NOTICES
    return NOTICES | WEB if route == 'whole' else NOTICES


def inputs_for(route, area):
    tools = TOOLS | (SELECTION if route != 'whole' else {})
    if route == 'edited':
        tools['wix_sdk_selected.py'] = EDITED_READER
    directory(area)
    directory(area / 'source-notices')
    require(all(digest(area / name) == pin for name, pin in notices(route).items()), 'Different source notices')
    require(all(digest(area / name) == pin for name, pin in tools.items()), 'Different SDK recipe')
    files = {p.name: digest(p) for p in directory(area / 'inputs').iterdir()}
    require(sha(encode(files)) == INPUTS[route], 'Unexpected SDK inputs')
    return files


def source_identity(route, value):
    require(valid(value) and (value == TAR) == (route == 'whole')
            and (value == REFERENCE_ARCHIVES[route] or value not in REFERENCE_ARCHIVES.values()),
            'Different WiX source route')


def regular(path):
    require(path.is_file() and not path.is_symlink(), 'Expected regular report')
    return path.read_bytes()


def preview_identity(route, raw, built):
    report = json.loads(raw)
    require(raw == encode(report) and report['sdkBuilt'] is built, 'Different SDK build status or format')
    if built and route != 'whole':
        require(report.pop('sdkSha256') == SDK, 'Unexpected selected SDK')
    report['sdkBuilt'] = False
    effective = report['inputs'].pop('wix.tar.gz')
    source_identity(route, effective)
    return effective, sha(encode(report))


def preview(route, raw, built):
    effective, identity = preview_identity(route, raw, built)
    require(identity == PREVIEW[route], 'Different SDK preview')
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


def preflight_summary(route, count, source):
    return dict(route=route, publicFiles=len(public.PUBLIC[ID]), sdkInputs=count, effectiveSourceSha256=source,
                sdkBuilt=False, productMsiBuilt=False, independentRecipientVerified=False, distributionApproved=False)


def copied_report(log):
    # Pinned SDK previews and build reports are small. Allow pasted JSON with different formatting,
    # but never parse an arbitrarily large log or treat a quoted excerpt as the whole report.
    with log.open('rb') as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        return False
    try:
        data = json.loads(raw.decode('utf-8-sig'))
        if not isinstance(data, dict):
            return False
        # The guest checks emit LF JSON. A BOM, CRLF or different pretty printing
        # must not turn a complete host report into independent trial notes.
        if sha(encode(data)) in (HOST_CHECKS['dotnet'], HOST_CHECKS['vs']):
            return True
        if 'package' in data and valid(data.get('sourceSha256')):
            sdk_record(encode(data).replace(b'\n', b'\r\n'), data['sourceSha256'])
            return True
        if type(data.get('sdkBuilt')) is not bool:
            return False
        if 'effectiveSourceSha256' in data:
            route, source = data['route'], data['effectiveSourceSha256']
            source_identity(route, source)
            expected = preflight_summary(route, {'whole': 9, 'selected': 11, 'edited': 11}[route], source)
            return encode(data) == encode(expected)
        route = 'whole' if data['inputs']['wix.tar.gz'] == TAR else 'selected'
        if 'editedTextsSha256' in data:
            route = 'edited'
        _, identity = preview_identity(route, encode(data), data['sdkBuilt'])
        return identity == PREVIEW[route] or (route == 'edited' and identity in RETIRED_EDITED_PREVIEWS)
    except (ValueError, KeyError, TypeError, RecursionError):
        return False


def public_record(record, log):
    notes = public.notes_digest(log)
    require(not copied_report(log), 'Keep trial notes separate from SDK reports')
    require(notes not in {MSI, SDK, TAR, *NOTICES.values(), *WEB.values(), *EDITED_NOTICES.values(),
                          *TOOLS.values(), *SELECTION.values(), EDITED_READER, SUBSET_READER, *RETIRED_READERS,
                          *HOST_CHECKS.values(), digest(Path(__file__)),
                          *public.PUBLIC[ID].values()}, 'Keep trial notes separate')
    expected = dict(artifactId=ID, revision=public.REVISION, member='prototype.msi',
                    inputSha256=public.PUBLIC[ID], receivedSha256=MSI, rebuiltSha256=MSI, logSha256=notes)
    require(regular(record) == encode(expected), 'Expected a matching public MSI record and log')
    return sha(encode(expected)), notes


def guest_reports(dotnet_report, vs_report):
    """Match both supplied reports. The same bytes can also come from media or a hosted receipt."""
    reports = {'dotnet': digest(dotnet_report), 'vs': digest(vs_report)}
    require(all(value == HOST_CHECKS[key] for key, value in reports.items()), 'Different guest tool reports')
    return reports


def supplement(route, record_hash, source, raw, reports):
    source_identity(route, source)
    packs = sdk_record(raw, source)
    extra = {} if route == 'whole' else dict(subsetContentsSha256=subset.CONTENTS[route],
                                            subsetReaderSha256=SUBSET_READER)
    return dict(artifactId=ID, revision=public.REVISION, route=route, publicRecordSha256=record_hash,
                guestReportSha256=reports, toolEntitlementVerified=False,
                sdkInputMapSha256=INPUTS[route], sourceNoticeSha256=notices(route),
                sdkPreviewWithoutArchiveSha256=PREVIEW[route],
                effectiveSourceSha256=source, sdkReceiptSha256=sha(raw), rawPackSha256=packs,
                normalizedSdkSha256=SDK, linkedReceiptSha256=public.BIND[0]['build.json'], linkedMsiSha256=MSI,
                independentRecipientVerified=False, accessVerified=False, distributionApproved=False, **extra)


def verify_source(route, area, files, source):
    source_identity(route, source)
    if route != 'whole':
        subset.verify(route, area / 'inputs', files, source)


def preflight(route, inputs, area, report):
    separate(inputs, area)
    public.public_files(inputs, public.PUBLIC[ID])
    files = inputs_for(route, area)
    source = preview(route, regular(report), False)
    verify_source(route, area, files, source)
    return preflight_summary(route, len(files), source)


def observe(route, inputs, area, private, record, log, output, *, dotnet_report, vs_report):
    roots = separate(inputs, area, private)
    for path in (record, log, output, dotnet_report, vs_report):
        parent = path.parent.resolve(strict=True)
        require(all(not parent.is_relative_to(root) for root in roots),
                'Keep the evidence outside the input and build trees')
    public.public_files(inputs, public.PUBLIC[ID])
    record_hash, notes = public_record(record, log)
    files = inputs_for(route, area)
    before, after = ('inputs.json', 'local.json') if route == 'whole' else ('preview.json', route + '.json')
    source = preview(route, regular(area / before), False)
    require(source == preview(route, regular(area / after), True), 'Different preflight and build inputs')
    verify_source(route, area, files, source)
    folder = directory(area / 'sdk')
    require(digest(folder / 'private.nupkg') == SDK, 'Different SDK package')
    guest = guest_reports(dotnet_report, vs_report)
    data = supplement(route, record_hash, source, regular(folder / 'sdk.json'), guest)
    reports = (area / before, area / after, folder / 'sdk.json')
    require(notes not in {*files.values(), *(digest(p) for p in reports)}, 'Keep trial notes separate')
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


def check(route, inventory, archive, record, log, evidence, prior_sdk=(), *, dotnet_report, vs_report, replay_area=None):
    record_hash, notes = public_record(record, log)
    result = public.check(inventory, archive, record, log, public=True)
    require(result['recordSha256'] == record_hash, 'Different public record')
    raw = regular(evidence)
    data = json.loads(raw)
    source = data['effectiveSourceSha256']
    # The authenticated original ZIP supplies every other field. No SDK binary leaves the VM.
    with ZipFile(archive) as z:
        original = z.read('sdk.json')
    original_packs = sdk_record(original, TAR)
    expected = json.loads(original)
    expected['sourceSha256'] = source
    expected['package']['rawPackSha256'] = data['rawPackSha256']
    reconstructed = encode(expected).replace(b'\n', b'\r\n')
    guest = guest_reports(dotnet_report, vs_report)
    require(raw == encode(supplement(route, record_hash, source, reconstructed, guest)), 'Different SDK supplement')
    require(notes not in {sha(original), sha(reconstructed), sha(raw)}, 'Keep trial notes separate')

    if replay_area is not None:
        require(route != 'whole', 'Replay requires one of the two text selections')
        verify_source(route, replay_area, inputs_for(route, replay_area), source)

    # Changing the source archive changes the receipt even if the two raw packs were reused.
    def matches(packs):
        return [value in packs for value in data['rawPackSha256']]

    prior = []
    for path in prior_sdk:
        receipt = regular(path)
        prior_hash = sha(receipt)
        require(notes != prior_hash, 'Keep trial notes separate from prior SDK receipts')
        prior.append(dict(receiptSha256=prior_hash, rawPackMatches=matches(sdk_record(receipt, TAR))))
    return dict(result, route=route, supplementSha256=sha(raw), sdkReceiptMatched=True,
                guestReportsMatched=True, toolEntitlementVerified=False,
                sourceArchiveMatchesReference=source == REFERENCE_ARCHIVES[route],
                subsetReplayedLocally=replay_area is not None,
                sameAsOriginalSdkReceipt=original == reconstructed, originalRawPackMatches=matches(original_packs),
                priorSdkComparisons=prior)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode, fields in [('preflight', 'inputs area report'), ('observe', 'inputs area private record log output'),
                         ('check', 'inventory archive record log evidence')]:
        command = modes.add_parser(mode)
        command.add_argument('route', choices=INPUTS)
        if mode != 'preflight':
            command.add_argument('--dotnet-report', type=Path, required=True)
            command.add_argument('--vs-report', type=Path, required=True)
        if mode == 'check':
            command.add_argument('--replay-area', type=Path,
                                 help='Independently regenerate a selected or edited archive from local inputs')
            command.add_argument('--prior-sdk', type=Path, action='append', default=[],
                                 help='Compare raw packs with another verified historical whole-TAR sdk.json')
        for name in fields.split():
            command.add_argument(name, type=Path)
    options = vars(parser.parse_args())
    result = {'check': check, 'observe': observe, 'preflight': preflight}[options.pop('mode')](**options)
    if result is not None:
        sys.stdout.buffer.write(encode(result))
