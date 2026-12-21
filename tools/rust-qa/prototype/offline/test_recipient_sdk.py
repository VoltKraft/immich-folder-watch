"""Private SDK receipt controls with inert data, including the operator's independent check."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipient_sdk as trial

sha, encode = trial.sha, trial.encode


def crlf(value):
    return encode(value).replace(b'\n', b'\r\n')


class SdkRecord(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.area, self.inputs, self.private = (self.root / name for name in ('area', 'public', 'native'))
        for p in (self.area / 'inputs', self.area / 'sdk', self.inputs / 'binding', self.private / 'linked'):
            p.mkdir(parents=True)
        handoff = {'build.json': sha(b'receipt'), 'project.pack': sha(b'pack')}
        for path in (self.inputs / 'binding', self.private):
            (path / 'build.json').write_bytes(b'receipt')
            (path / 'project.pack').write_bytes(b'pack')
        historical = 'out/historical-build.json'
        (self.inputs / 'out').mkdir()
        (self.inputs / historical).write_bytes(b'receipt')
        profile = {'binding/'+k: v for k, v in handoff.items()}
        profile[historical] = handoff['build.json']
        self.enterContext(patch.dict(trial.public.PUBLIC, {trial.ID: profile}))
        self.enterContext(patch.object(trial.public, 'BIND', [handoff]))
        self.enterContext(patch.multiple(trial, MSI=sha(b'msi'), SDK=sha(b'sdk'),
                                         TOOLS={'project.pack': sha(b'pack')}, SELECTION={}))
        (self.area / 'project.pack').write_bytes(b'pack')
        (self.area / 'sdk/private.nupkg').write_bytes(b'sdk')
        self.program = self.private / 'linked/prototype.msi'
        self.program.write_bytes(b'msi')
        (self.private / 'linked/build.json').write_bytes(b'receipt')
        self.log, self.record, self.output = (self.root / k for k in ('log', 'record', 'output'))
        self.log.write_bytes(b'private test log')
        received = self.root / 'received'
        received.write_bytes(b'msi')
        trial.public.observe(trial.ID, self.inputs, received, self.program, self.log, self.record, public=True)
        self.archive = self.root / 'original.zip'
        self.inventory = self.root / 'inventory'
        self.sdk = self.area / 'sdk/sdk.json'
        self.packs = [sha(b'first'), sha(b'second')]
        self.base = dict(sourceSha256=trial.TAR, package=dict(sha256=trial.SDK), native={'helper': 'x64'})
        self.enterContext(patch.object(trial, 'RECEIPT', sha(encode(self.base))))
        with ZipFile(self.archive, 'w') as z:
            z.writestr('prototype.msi', b'msi')
            z.writestr('sdk.json', self.receipt(trial.TAR, [sha(b'old')]*2))
        item = dict(id=trial.ID, name=trial.public.TRIALS[trial.ID][0], bytes=self.archive.stat().st_size,
                    digest='sha256:'+trial.digest(self.archive))
        self.inventory.write_bytes(encode(dict(runs=[dict(revision=trial.public.REVISION, artifacts=[item])])))
        self.enterContext(patch.object(trial.public, 'SNAPSHOT', trial.digest(self.inventory)))
        self.route('whole')

    def receipt(self, source, packs):
        return crlf(dict(self.base, sourceSha256=source, package=dict(self.base['package'], rawPackSha256=packs)))

    def route(self, name):
        self.mode = name
        selected = name == 'selected'
        self.source = sha(b'subset') if selected else trial.TAR
        self.sdk.write_bytes(self.receipt(self.source, self.packs))
        (self.area / 'inputs/test').write_bytes(name.encode())
        files = {'test': sha(name.encode())}
        p = dict(inputs=files, sdkBuilt=False)
        self.enterContext(patch.dict(trial.INPUTS, {name: sha(encode(files))}))
        self.enterContext(patch.dict(trial.PREVIEW, {name: sha(encode(p))}))
        p['inputs']['wix.tar.gz'] = self.source
        self.before = self.area / ('preview.json' if selected else 'inputs.json')
        self.after = self.area / ('selected.json' if selected else 'local.json')
        self.before.write_bytes(encode(p))
        if selected:
            p['sdkSha256'] = trial.SDK
        self.after.write_bytes(encode(dict(p, sdkBuilt=True)))

    def observe(self):
        trial.observe(self.mode, self.inputs, self.area, self.private, self.record, self.log, self.output)

    def check(self):
        return trial.check(self.mode, self.inventory, self.archive, self.record, self.log, self.output)

    def test_whole_route(self):
        self.roundtrip()

    def test_selected_route(self):
        self.route('selected')
        self.roundtrip()

    def roundtrip(self):
        self.assertFalse(trial.preflight(self.mode, self.inputs, self.area, self.before)['sdkBuilt'])
        self.observe()
        self.assertNotIn(str(self.root).encode(), self.output.read_bytes())
        result = self.check()
        self.assertTrue(result['sdkReceiptMatched'])
        for field in ('sameAsOriginalSdkReceipt', 'accessVerified', 'distributionApproved', 'independentRecipientVerified'):
            self.assertFalse(result[field])
        with self.assertRaises(FileExistsError):
            self.observe()
        self.log.write_bytes(b'different notes')
        with self.assertRaises(ValueError):
            self.check()

    def test_mixed_preflight_build_and_receipt(self):
        self.route('selected')
        self.after.write_bytes(self.after.read_bytes().replace(self.source.encode(), b'0'*64))
        with self.assertRaisesRegex(ValueError, 'preflight'):
            self.observe()
        self.route('selected')
        self.sdk.write_bytes(self.receipt(trial.TAR, self.packs))
        with self.assertRaisesRegex(ValueError, 'receipt or source'):
            self.observe()
        self.after.write_bytes(self.before.read_bytes())
        with self.assertRaisesRegex(ValueError, 'status'):
            self.observe()

    def test_changed_files_or_script_and_extra_inputs(self):
        for p in (self.area / 'project.pack', self.area / 'inputs/test', self.area / 'sdk/private.nupkg',
                  self.inputs / 'binding/project.pack', self.private / 'project.pack', self.program,
                  self.private / 'linked/build.json', self.sdk, self.record):
            raw = p.read_bytes()
            p.write_bytes(raw + b' ')
            with self.subTest(file=p), self.assertRaises(ValueError):
                self.observe()
            p.write_bytes(raw)
        (self.area / 'inputs/another').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'SDK inputs'):
            self.observe()
        self.assertFalse(self.output.exists())

    def test_invalid_raw_pack_hashes_and_mutated_native_report(self):
        for value in ([], [None]*2, ['x'*64]*2, [sha(b'ok')], 'ab'):
            self.sdk.write_bytes(self.receipt(trial.TAR, value))
            with self.assertRaisesRegex(ValueError, 'pack hashes'):
                self.observe()
        self.sdk.write_bytes(self.receipt(trial.TAR, self.packs).replace(b'x64', b'x86'))
        with self.assertRaisesRegex(ValueError, 'compilation'):
            self.observe()

    def test_operator_reconstructs_the_exact_local_receipt(self):
        self.observe()
        raw = self.output.read_bytes()
        for change in (raw+b' ', raw.replace(self.packs[0].encode(), b'1'*64),
                       raw.replace(b'false', b'true'), raw.replace(trial.MSI.encode(), b'2'*64)):
            self.output.write_bytes(change)
            with self.assertRaisesRegex(ValueError, 'supplement'):
                self.check()
        self.output.write_bytes(raw)
        self.mode = 'selected'
        with self.assertRaisesRegex(ValueError, 'route'):
            self.check()

    def test_original_receipt_reuse_is_visible(self):
        self.sdk.write_bytes(self.receipt(trial.TAR, [sha(b'old')]*2))
        self.observe()
        self.assertTrue(self.check()['sameAsOriginalSdkReceipt'])

    def test_linked_receipt_must_be_distinct(self):
        target = self.private / 'linked/build.json'
        originals = (self.private / 'build.json', self.inputs / 'binding/build.json',
                     self.inputs / 'out/historical-build.json')
        for route in ('whole', 'selected'):
            self.route(route)
            for original in originals:
                with self.subTest(route=route, original=original):
                    target.unlink()
                    os.link(original, target)
                    self.output = self.root / (route + '-' + original.parent.name)
                    with self.assertRaisesRegex(ValueError, 'separate linked'):
                        self.observe()
                    self.assertFalse(self.output.exists())

    def test_no_output_inside_source_or_guest_trees(self):
        for folder in (self.inputs, self.area / 'sdk', self.private):
            self.output = folder / 'result'
            with self.assertRaisesRegex(ValueError, 'outside'):
                self.observe()
            self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
