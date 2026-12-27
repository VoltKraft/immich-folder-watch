"""Check the selected WiX build's retained notices against the actual offline compiler inputs."""
from io import BytesIO
from zipfile import ZipFile
import zlib

import wix_reference_terms as terms
import wix_sdk_build as sdk
from wix_sdk_selected import require

REFERENCE = 'a7db1a43b643ca740672d7b1d702e8e162799ee1eb1be140ec1c2ef116debee3'
PROJECT = '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef'


def expected():
    """Only the local compiler sees these files. The observer compares their pinned digests."""
    originals = {}
    for version, row in sdk.SDK_TEXTS.items():
        originals[version + '/LICENSE.txt'] = sdk.SDK_LICENSE
        originals[version + '/ThirdPartyNotices.txt'] = row[-1]
    return dict(referenceZipSha256=REFERENCE, frameworkMitSha256=terms.FRAMEWORK,
                projectLicenseSha256=PROJECT, sourceNotices=terms.SOURCE_TERMS, windowsSdkNotices=originals,
                operatorRightsVerified=False, distributionApproved=False)


def directory(path, names):
    require(path.is_dir() and not path.is_symlink() and not path.is_junction()
            and {p.name for p in path.iterdir()} == set(names), 'Different notice directory ' + path.name)


def retained(path, pin):
    raw = terms.checked(path, pin)
    require(path.stat().st_nlink == 1, 'Expected a single copy of ' + path.name)
    return raw


def references(path, inputs):
    """The signed net472 package omits its license text. Check the external MIT copy as well."""
    raw = retained(path, REFERENCE)
    with ZipFile(BytesIO(raw)) as archive:
        names = {'terms/framework-MIT.txt', 'comparison.json'}
        require(terms.digest(archive.read('terms/framework-MIT.txt')) == terms.FRAMEWORK, 'Different net472 license')
        for name, pin in terms.SUPPORT.items():
            package = terms.checked(inputs / name.removeprefix('inputs/'), pin)
            for key, data in terms.package_texts(package, name, None).items():
                require(archive.read(key) == data, 'Different NuGet reference text ' + key)
                names.add(key)
        require(sorted(archive.namelist()) == sorted(names), 'Different Windows reference members')


def verify(area, inputs, texts):
    """Use the staged packages and ranges. Read no installed SDK or network resource."""
    directory(area, {'LICENSE', 'source-notices', 'terms', 'reference-terms-windows.zip'})
    retained(area / 'LICENSE', PROJECT)
    directory(area / 'source-notices', terms.SOURCE_TERMS)
    for name, pin in terms.SOURCE_TERMS.items():
        key = 'notices/' + name if name == 'SimpleJson.txt' else name
        require(retained(area / 'source-notices' / name, pin) == texts[key], 'Different WiX source notice ' + name)
    references(area / 'reference-terms-windows.zip', inputs)
    directory(area / 'terms', sdk.SDK_TEXTS)
    for version, (start, last, offset, end, _, pin, notice) in sdk.SDK_TEXTS.items():
        folder = area / 'terms' / version
        directory(folder, {'LICENSE.txt', 'ThirdPartyNotices.txt'})
        data = terms.checked(inputs / (version + '.range'), pin)
        require(len(data) == end - start + 1, 'Different SDK interval ' + version)
        for name, compressed, digest in [('LICENSE.txt', data[:last-start+1], sdk.SDK_LICENSE),
                                         ('ThirdPartyNotices.txt', data[offset-start:], notice)]:
            require(retained(folder / name, digest) == zlib.decompress(compressed, -15),
                    'Different Windows SDK text ' + version + '/' + name)
    return expected()
