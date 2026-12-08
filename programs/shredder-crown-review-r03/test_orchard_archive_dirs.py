"""Full-verifier directory identity controls; no authenticated root claim."""
import gzip
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_orchard_metadata as guard


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode() + b'\n'


def fixture(base):
    (base / 'r01').mkdir(parents=True)
    pins = base / 'work/pins'
    pins.mkdir(parents=True)
    oid = 'a' * 40
    body = b'100644 a\0' + bytes.fromhex(oid)
    tree = hashlib.sha1(b'tree ' + str(len(body)).encode() + b'\0' + body).hexdigest()
    wire = gzip.compress(encode(['61', '100644', oid, 'b'*64, 1, 'TRACKED_BLOB']), mtime=0)
    roster, rows = [], []
    for i in range(509):
        name = f'test{i}'
        roster.append(encode(dict(repo='apple-oss-distributions/'+name, visibility='public', id=i+1)))
        receipt = dict(repo=name, status='TRACKED_TREE_VERIFIED', commit='c'*40,
                       tree=tree, ledger_sha256=hashlib.sha256(wire).hexdigest(),
                       tracked_blobs=1, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=1)
        rows.append(receipt)
        (pins / f'{name}.json').write_bytes(encode(receipt))
        (pins / f'{name}.paths.gz').write_bytes(wire)
    (base / 'r01/apple-distributions-roster.jsonl').write_bytes(b''.join(roster))
    (base / 'work/run.json').write_bytes(encode(dict(results=rows, tracked_blobs=509,
        gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=509, release_eligible=False,
        donor_executions=0, canonical_writes=0)))


@unittest.skipUnless(os.name == 'posix' and hasattr(os, 'O_NOFOLLOW') and
                     os.open in os.supports_dir_fd, 'requires POSIX directory descriptors')
class ArchiveDirectoryTests(unittest.TestCase):
    def test_144_directory_replacement_controls(self):
        with tempfile.TemporaryDirectory(dir='.') as tmp:
            parent = Path(tmp).absolute()
            base, other, parked = (parent / name for name in ('base', 'other', 'parked'))
            fixture(base)
            shutil.copytree(base, other)
            expected = guard.verify(base)
            for scope in ('', 'r01', 'work', 'work/pins'):
                for variant in range(18):
                    for missing_original in (False, True):
                        with self.subTest(scope=scope, variant=variant, missing=missing_original):
                            old, new = base / scope, other / scope
                            relative = {'': 'r01/apple-distributions-roster.jsonl',
                                        'r01': 'apple-distributions-roster.jsonl',
                                        'work': 'run.json',
                                        'work/pins': f'test{variant}.json'}[scope]
                            missing = (old if missing_original else new) / relative
                            saved = missing.read_bytes()
                            missing.unlink()
                            real_read = guard.read_metadata_snapshot
                            swapped = False

                            def swap(path, **kwargs):
                                nonlocal swapped
                                if not swapped:
                                    old.rename(parked)
                                    new.rename(old)
                                    swapped = True
                                return real_read(path, **kwargs)

                            try:
                                with patch.object(guard, 'read_metadata_snapshot', swap):
                                    if missing_original:
                                        with self.assertRaisesRegex(ValueError, '^REGULAR_FILE_OPEN_HOLD$'):
                                            guard.verify(base)
                                    else:
                                        self.assertEqual(guard.verify(base), expected)
                                self.assertTrue(swapped)
                            finally:
                                if swapped:
                                    old.rename(new)
                                    parked.rename(old)
                                missing.write_bytes(saved)
            self.assertEqual(guard.verify(base), expected)

    def test_descriptor_cleanup_on_partial_pin_and_read_failure(self):
        if not Path('/proc/self/fd').is_dir():
            self.skipTest('requires procfs descriptor observation')
        with tempfile.TemporaryDirectory(dir='.') as tmp:
            base = Path(tmp)
            (base / 'r01').mkdir()
            (base / 'work').mkdir()
            baseline = len(os.listdir('/proc/self/fd'))
            with self.assertRaisesRegex(ValueError, '^REGULAR_FILE_OPEN_HOLD$'):
                guard.verify(base)
            self.assertEqual(len(os.listdir('/proc/self/fd')), baseline)
            (base / 'work/pins').mkdir()
            with self.assertRaisesRegex(ValueError, '^REGULAR_FILE_OPEN_HOLD$'):
                guard.verify(base)
            self.assertEqual(len(os.listdir('/proc/self/fd')), baseline)


if __name__ == '__main__':
    unittest.main()
