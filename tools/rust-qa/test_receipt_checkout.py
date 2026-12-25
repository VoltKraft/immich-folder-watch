"""Cross-platform worker receipts hash the checkout bytes before compilation."""
from pathlib import Path
import subprocess
import sys
import unittest

QA = Path(__file__).resolve().parent
sys.path.insert(0, str(QA))
import workspace_sources as worker


class ReceiptCheckout(unittest.TestCase):
    def test_native_and_offline_sources_have_fixed_checkout_bytes(self):
        paths = [*worker.http.sources(), *worker.yaml_inputs(), *worker.mapping_inputs()]
        names = [p.relative_to(worker.ROOT).as_posix() for p in paths]
        output = subprocess.check_output(
            ["git", "check-attr", "-z", "text", "eol", "--", *names],
            cwd=worker.ROOT,
        ).decode().split("\0")
        attributes = {}
        for name, key, value in zip(output[::3], output[1::3], output[2::3]):
            attributes.setdefault(name, {})[key] = value
        for path, name in zip(paths, names):
            with self.subTest(path=name):
                attrs = attributes[name]
                if attrs["text"] != "unset":
                    self.assertEqual(attrs["eol"], "lf")
                    self.assertNotIn(b"\r\n", path.read_bytes())


if __name__ == "__main__":
    unittest.main()
