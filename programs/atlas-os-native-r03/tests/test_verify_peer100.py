"""Synthetic log controls; no claim of native execution or toolchain custody."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import tempfile
import unittest

SOURCE = Path(os.environ.get('ATLAS_PEER100_SOURCE', Path(__file__).resolve().parents[1] / 'tools' / 'verify_peer100.py'))
spec = importlib.util.spec_from_file_location('peer100', SOURCE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.lines = [f'PASS|{i+1:03}|{mod.FAMILIES[i//10]}|{i%10+1}' for i in range(100)]
        self.lines.append('SUMMARY|100|10001|LOCAL_C_SYNTHETIC_ONLY')
        self.paths = [self.root / f'{i}.txt' for i in range(3)]
        for p in self.paths:
            self.write(p, self.lines)
        (self.root / 'evidence').mkdir()
        mod.__file__ = str(self.root / 'tools' / 'verify_peer100.py')
        self.target = self.root / 'evidence' / 'peer_100_result.json'

    def write(self, p, lines):
        p.write_text('\n'.join(lines)+'\n', encoding='utf-8')

    def run_main(self, paths):
        with contextlib.redirect_stdout(io.StringIO()):
            mod.main(paths)

    def rejected(self, paths):
        with self.assertRaises((ValueError, AssertionError)):
            self.run_main(paths)
        self.assertFalse(self.target.exists())

    def mutate_all(self, index, replacement):
        lines = self.lines.copy()
        lines[index] = replacement
        for p in self.paths:
            self.write(p, lines)
        self.rejected(self.paths)

    def test_valid(self):
        self.run_main(self.paths)
        self.assertTrue(self.target.is_file())
        self.assertEqual(len(mod.verify_log(self.paths[0])['receipts']), 100)

    def test_wrong_case(self):
        self.mutate_all(0, self.lines[1])

    def test_missing_case(self):
        for p in self.paths:
            self.write(p, self.lines[1:])
        self.rejected(self.paths)

    def test_extra_case(self):
        for p in self.paths:
            self.write(p, self.lines[:1]+self.lines)
        self.rejected(self.paths)

    def test_wrong_summary_tag(self):
        self.mutate_all(-1, 'OTHER|100|10001|LOCAL_C_SYNTHETIC_ONLY')

    def test_wrong_summary_count(self):
        self.mutate_all(-1, 'SUMMARY|99|10001|LOCAL_C_SYNTHETIC_ONLY')

    def test_wrong_qualifier(self):
        self.mutate_all(-1, 'SUMMARY|100|10001|HOSTED')

    def test_insufficient_assertions(self):
        self.mutate_all(-1, 'SUMMARY|100|10000|LOCAL_C_SYNTHETIC_ONLY')

    def test_noncanonical_count(self):
        self.mutate_all(-1, 'SUMMARY|100|+10001|LOCAL_C_SYNTHETIC_ONLY')

    def test_mismatch(self):
        self.write(self.paths[-1], self.lines[:-1]+['SUMMARY|100|10002|LOCAL_C_SYNTHETIC_ONLY'])
        self.rejected(self.paths)

    def test_extra_input(self):
        extra = self.root/'extra.txt'
        self.write(extra, self.lines)
        self.rejected(self.paths+[extra])

    def test_reused_input(self):
        self.rejected([self.paths[0]]*3)

    def test_hardlink_alias(self):
        alias = self.root/'alias.txt'
        os.link(self.paths[0], alias)
        self.rejected([self.paths[0], alias, self.paths[2]])

    def test_symlink_alias(self):
        alias = self.root/'alias.txt'
        alias.symlink_to(self.paths[0])
        self.rejected([self.paths[0], alias, self.paths[2]])

if __name__ == '__main__':
    unittest.main()
