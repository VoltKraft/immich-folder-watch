"""Fixed private x64 packages for the disposable Windows desktop trial."""
import hashlib
import json


# The Actions build receipts pin the complete product identities and payloads.
PINS = {
    # cf96c667, 0.2.1870
    'old.msi': 'd6a61876bc4c0d3d05b0328c31655c07f1bb25b5d8c658797b96b3639eaf32b5',
    'old-build.json': '8e33ceca277f0b669a0abde99a789b9c7e389fdd5d2b26cc80b7f0dd6eb0d9cd',
    # 182d21a4, 0.2.1877
    'new.msi': '667e1d660640c410482178618a04f8f83c7745282e398b2e062d9fd05700c170',
    'new-build.json': '1bc667cd29d678bd23b93b71a0fb462167a0bca9acc468cf3abe524e867d3be8',
}


def verify_pair(directory, *, exported=False, inputs=None):
    """Check original media or the two generation directories before trusting their receipts."""
    builds = {}
    for generation in ('old', 'new'):
        msi, receipt = generation+'.msi', generation+'-build.json'
        paths = {msi: directory/msi, receipt: directory/receipt}
        if exported:
            paths = {msi: directory/generation/'prototype.msi', receipt: directory/generation/'build.json'}
        for name, path in paths.items():
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if digest != PINS[name] or (inputs is not None and digest != inputs['msiBuildInputs'][name]):
                raise ValueError(f'Unexpected candidate MSI input {name}.')
        build = builds[generation] = json.loads(paths[receipt].read_bytes())
        if (build['target'] != 'x86_64-pc-windows-msvc' or
                not PINS[msi] == build['sha256'] == build['repeatedSha256']):
            raise ValueError('Expected the repeated Windows x64 MSI build.')
    if inputs is not None:
        verify_payload(builds['new'], inputs)
    return builds


def verify_payload(build, receipt):
    if build['revision'] != receipt['revision'] or build['archiveSha256'] != receipt['packageSha256']:
        raise ValueError('The selected Windows payload does not match the candidate MSI.')
