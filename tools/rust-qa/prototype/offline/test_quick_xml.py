"""Portable controls for the optional HTML data comparison."""
import hashlib
import io
import tarfile
import unittest
from unittest.mock import patch

import quick_xml as audit


INDEX = b'''<unicode>
<character id="U000A1">
<entity id="demo" set="xhtml1-lat1"/>
<entity id="demo" set="predefined"/>
<entity id="excluded" set="9573-2003-isogrk2"/>
</character>
<character id="U00120"><entity id="second" set="mmlalias"/></character>
<character id="U00061-00062"><entity id="pair" set="mmlalias"/></character>
</unicode>'''
TABLE = b'        b"demo" => "\\u{A1}",\r\n        b"second" => "\\u{12}",\r\n'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def crate(table):
    source = (b'pub const fn resolve_html5_entity(entity: &str) {\r\n'
              b'    let s = match entity.as_bytes() {\r\n' + table +
              b'        _ => return None,\r\n    };\r\n}')
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w:gz') as archive:
        item = tarfile.TarInfo('quick-xml-0.41.0/src/escape.rs')
        item.size = len(source)
        archive.addfile(item, io.BytesIO(source))
    return stream.getvalue()


class QuickXmlTests(unittest.TestCase):
    def test_exact_arms_with_historical_truncation(self):
        source = crate(TABLE)
        with patch.multiple(audit, INDEX=sha(INDEX), TABLE=sha(TABLE), CRATE=sha(source)):
            self.assertEqual(audit.verify(INDEX, source),
                             {'names': 2, 'groups': 2, 'bytes': len(TABLE), 'sha256': sha(TABLE)})

    def test_pin_each_input_and_the_regeneration(self):
        source = crate(TABLE)
        for key in ('INDEX', 'TABLE', 'CRATE'):
            values = dict(INDEX=sha(INDEX), TABLE=sha(TABLE), CRATE=sha(source))
            values[key] = sha(b'changed')
            with self.subTest(key=key), patch.multiple(audit, **values):
                with self.assertRaisesRegex(ValueError, 'SHA-256'):
                    audit.verify(INDEX, source)

    def test_unmatched_arm_or_changed_spacing(self):
        for changed in (TABLE + TABLE, TABLE.replace(b'\r\n', b'\n')):
            source = crate(changed)
            with patch.multiple(audit, INDEX=sha(INDEX), TABLE=sha(TABLE), CRATE=sha(source)):
                with self.assertRaisesRegex(ValueError, 'match arms differ'):
                    audit.verify(INDEX, source)


if __name__ == '__main__':
    unittest.main()
