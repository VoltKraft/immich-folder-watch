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

# The standalone 170eb55a build predates the target field in build.json.
STANDALONE = {
    'old.msi': '229326ecac51f4f6ad9d2dad862c733888819040630ac8cee1e45757c9e46374',
    'old-build.json': '98825d05037674437010d7e57cb9e111467c591a55ba8a4d46b88c4112afc54a',
}

# 182d21a4 to a531bdfd, 0.2.1877 to 0.2.1895.
REPLACEMENT = {
    'old.msi': PINS['new.msi'],
    'old-build.json': PINS['new-build.json'],
    'new.msi': '7b37d3febfb41bbbd8a00ac5a4431fa43c1a55b4569975acb0f9e9e7b6c4b591',
    'new-build.json': '1616b1cc19a11053d0ecf05e0fc3bb71498a256071f8be73b7ca31cea59cb23e',
}


def verify_pair(directory, *, exported=False, inputs=None):
    """Check original media or the two generation directories before trusting their receipts."""
    builds = {}
    pins = PINS
    for generation in ('old', 'new'):
        msi, receipt = generation+'.msi', generation+'-build.json'
        paths = {msi: directory/msi, receipt: directory/receipt}
        if exported:
            paths = {msi: directory/generation/'prototype.msi', receipt: directory/generation/'build.json'}
        for name, path in paths.items():
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if name == 'old.msi':
                if digest == STANDALONE[name]:
                    pins = STANDALONE
                elif digest == REPLACEMENT[name]:
                    pins = REPLACEMENT
            elif name == 'new.msi' and pins is STANDALONE:
                pins = REPLACEMENT if digest == REPLACEMENT[name] else PINS
            if digest != pins[name] or (inputs is not None and digest != inputs['msiBuildInputs'][name]):
                raise ValueError(f'Unexpected candidate MSI input {name}.')
        build = builds[generation] = json.loads(paths[receipt].read_bytes())
        if pins is STANDALONE:
            if build['version'] != '0.1.4' or build['revision'] != '170eb55a178f121aa570d42730b572cfc4bf9093':
                raise ValueError('Expected the original standalone Windows x64 MSI.')
        elif build.get('target') != 'x86_64-pc-windows-msvc':
            raise ValueError('Expected the Windows x64 MSI target.')
        if not pins[msi] == build['sha256'] == build['repeatedSha256']:
            raise ValueError('Expected the repeated Windows x64 MSI build.')
    if inputs is not None:
        verify_payload(builds['new'], inputs)
    return builds


def verify_payload(build, receipt):
    if build['revision'] != receipt['revision'] or build['archiveSha256'] != receipt['packageSha256']:
        raise ValueError('The selected Windows payload does not match the candidate MSI.')
