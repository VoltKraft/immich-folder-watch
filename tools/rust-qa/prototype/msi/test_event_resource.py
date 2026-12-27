"""Check the component contract for each installer recipe and the private compiler receipt binding."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
import xml.etree.ElementTree as ET


build = runpy.run_path(str(Path(__file__).with_name('build.py')))
NS = {'w':'http://wixtoolset.org/schemas/v4/wxs'}


class EventResource(unittest.TestCase):
    def test_isolated_standalone_candidate_keeps_the_historical_versions(self):
        new = runpy.run_path(str(Path(__file__).with_name('build_event_update.py')))
        recipe = new['_base_recipe']()
        self.assertEqual(recipe.VERSIONS, {new['ARCHIVE']: ('0.1.4', new['RESOURCE']['revision'])})
        self.assertNotIn(new['ARCHIVE'], build['VERSIONS'])
        self.assertNotIn(new['ARCHIVE'], build['EVENT_PACKAGES'])
        self.assertEqual(recipe.guid('product 0.1.4'), '{AE770D0F-3583-512C-9B5A-12A7ED6CE2AE}')
        self.assertEqual(recipe.guid('product 0.1.3'), '{9015D383-314B-5531-824A-48CD9A7CDEEC}')

    def test_native_source_belongs_to_one_shared_component_in_each_package(self):
        for template in ('WXS','SUCCESSOR_WXS','MINOR_WXS'):
            with self.subTest(template=template), tempfile.TemporaryDirectory() as work:
                source = build['package_source'](Path(work),build[template],event_resource=True)
                root = ET.parse(source)
                component, = root.findall('.//w:Component[@Id="NativeEventLog"]',NS)
                self.assertEqual(component.get('Guid'),'6F1882D0-CAD8-5D56-A7DD-FD0641674E2F')
                self.assertEqual(len(root.findall('.//w:Feature/w:ComponentRef[@Id="NativeEventLog"]',NS)),1)
                binary, = component.findall('w:File', NS)
                self.assertEqual((binary.get('Name'),binary.get('KeyPath')),(build['EVENT_DLL'],'yes'))
                registry, = root.findall('.//w:RegistryKey',NS)
                self.assertEqual(registry.get('Key'),r'SYSTEM\CurrentControlSet\Services\EventLog\Immich Folder Watch\Immich Folder Watch Rust')
                self.assertEqual([(v.get('Name'),v.get('Value')) for v in registry],
                                 [('EventMessageFile','[#EventMessages]'),('TypesSupported','7')])
                self.assertFalse(root.findall('.//w:RemoveRegistryKey',NS))

    def test_message_dll_and_compiler_receipt_must_both_match(self):
        with tempfile.TemporaryDirectory() as work:
            dll, compiler = (Path(work)/name for name in (build['EVENT_DLL'],'compiler.json'))
            dll.write_bytes(b'private fixture')
            sha = build['digest'](dll)
            compiler.write_text(json.dumps(dict(revision='a'*40,target='x86_64-pc-windows-msvc',
                                  dll=dict(name=dll.name,sha256=sha,size=dll.stat().st_size))))
            approved = dict(revision='a'*40,dllSha256=sha,compilerSha256=build['digest'](compiler))
            check = build['check_event_resource']
            self.assertEqual(check((dll,compiler),approved)['sha256'],sha)
            with self.assertRaises(ValueError):
                check((compiler,dll),approved)
            with self.assertRaises(FileNotFoundError):
                check((Path(work)/'absent.dll',compiler),approved)
            dll.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                check((dll,compiler),approved)


if __name__ == '__main__':
    unittest.main()
