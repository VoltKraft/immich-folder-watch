"""Check the evidence boundaries with synthetic XML, files, CLI calls and receipts."""
from io import BytesIO
import json
from zipfile import ZipFile
import unittest
from unittest.mock import patch

import wix_microsoft as check


class MicrosoftInputs(unittest.TestCase):
    def test_sdk_members(self):
        image = BytesIO()
        with ZipFile(image, 'w') as archive:
            archive.writestr('library.dll', b'bytes')
        with ZipFile(image) as archive:
            check.check_entries(archive, {'library.dll': check.sha(b'bytes')})
            with self.assertRaisesRegex(ValueError, 'Different SDK member'):
                check.check_entries(archive, {'library.dll': check.sha(b'changed')})
            with self.assertRaisesRegex(ValueError, 'Missing or repeated'):
                check.check_entries(archive, {'other.dll': check.sha(b'bytes')})

    def test_build_only(self):
        code = """def compile_msi():
    command = [area / tools / 'wix.exe', 'build', template]
    subprocess.run(command)"""
        check.check_command(code)
        for other in (code + '\n    subprocess.run(validate)', code.replace("'build'", "'msi', 'validate'")):
            with self.assertRaisesRegex(ValueError, 'CLI|command'):
                check.check_command(other)

    def test_template(self):
        xml = b'<Wix xmlns="http://wixtoolset.org/schemas/v4/wxs"><Package><Media EmbedCab="yes"/></Package></Wix>'
        with patch.dict(check.TEMPLATES, x64=check.sha(xml)):
            self.assertEqual(check.check_template(xml, 'x64'), check.sha(xml))
        for item in (b'Merge', b'MergeRef', b'Bundle', b'MergeGroupRef', b'Other xmlns="urn:external"'):
            with self.assertRaisesRegex(ValueError, 'extension, merge or bundle'):
                check.check_template(xml.replace(b'</Package>', b'<' + item + b'/></Package>'), 'x64')

    def test_versioned_and_legacy_evidence(self):
        legacy = {'notices/dotnet/LICENSE.txt': check.TERMS, 'notices/dotnet/ThirdPartyNotices.txt': 'unknown'}
        self.assertEqual(check.notices(legacy)['matchedVersions'], [])
        dual = {f'notices/windows-sdk-{v}/{name}': value for v, notice in check.NOTICES.items()
                for name, value in [('LICENSE.txt', check.TERMS), ('ThirdPartyNotices.txt', notice)]}
        self.assertEqual(check.notices(dual)['matchedVersions'], sorted(check.NOTICES))
        with self.assertRaisesRegex(ValueError, 'mixed'):
            check.notices({**dual, **legacy})
        dual['notices/windows-sdk-6.0.428/ThirdPartyNotices.txt'] = check.NOTICES['10.0.401']
        with self.assertRaisesRegex(ValueError, 'versioned'):
            check.notices(dual)

    def test_extracted_cli_matches_receipt(self):
        names = ['wix.exe', 'wix.exe.config', 'wixnative.exe', 'WixToolset.Core.Burn.dll']
        selected = {name: check.sha(name.encode()) for name in names + [str(i) + '.dll' for i in range(30)]}
        for omitted in (check.EXCLUDED, {k for k in check.EXCLUDED if k.endswith('burn.exe')}, set()):
            files = {'tools/net472/x64/' + k: v for k, v in {**selected, **dict.fromkeys(omitted)}.items()}
            self.assertEqual(check.host_files(files, 'x64'), selected)
        files['tools/net472/x64/mergemod.dll'] = 'unexpected'
        with self.assertRaisesRegex(ValueError, 'partial'):
            check.host_files(files, 'x64')
        digest = check.sha(json.dumps(selected, sort_keys=True, separators=(',', ':')).encode())
        targets = {a: dict(sha256=a, repeatedSha256=a) for a in ('x64', 'arm64')}
        receipt = dict(binding=dict(synthetic=True, installed=False, compilerFiles=34,
                                    compilerSha256=digest, targets=targets))
        reviewed = check.sha(json.dumps(receipt['binding'], sort_keys=True, separators=(',', ':')).encode())
        with patch.object(check, 'BINDING', reviewed):
            self.assertEqual(check.check_binding(receipt, selected), digest)
            # Even a repeatable wrong package must fail the independent review.
            with patch.dict(targets['arm64'], sha256='wrong', repeatedSha256='wrong'), \
                    self.assertRaisesRegex(ValueError, 'changed Windows binding evidence'):
                check.check_binding(receipt, selected)
        targets['arm64']['repeatedSha256'] = 'other'
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            check.check_binding(receipt, selected)
        selected['wix.exe'] = 'substitute'
        with self.assertRaisesRegex(ValueError, 'isolated'):
            check.check_binding(receipt, selected)
