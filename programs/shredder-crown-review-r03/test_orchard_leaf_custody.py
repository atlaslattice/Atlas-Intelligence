"""Qualify leaf replacement against the already acquired run, not atomic custody."""
import gzip
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_orchard_metadata as guard
from test_orchard_archive_dirs import encode, fixture


@unittest.skipUnless(os.name == 'posix' and hasattr(os, 'O_NOFOLLOW') and
                     os.open in os.supports_dir_fd, 'requires POSIX directory descriptors')
class LeafCustodyTests(unittest.TestCase):
    def test_144_leaf_replacement_controls(self):
        with tempfile.TemporaryDirectory(dir='.') as tmp:
            base = Path(tmp).absolute()
            fixture(base)
            pins = base / 'work/pins'
            expected = guard.verify(base)
            for index in (0, 1, 2, 11, 42, 127, 255, 256, 384, 500, 507, 508):
                for suffix, reader, mismatch in (
                    ('.json', 'read_metadata_snapshot', 'RECEIPT_BYTES'),
                    ('.paths.gz', 'read_ledger_snapshot', 'LEDGER_PIN'),
                ):
                    leaf = pins / (f'test{index}' + suffix)
                    original = leaf.read_bytes()
                    if suffix == '.json':
                        altered = json.loads(original)
                        altered['commit'] = 'd' * 40
                        changed = encode(altered)
                        self.assertEqual(len(changed), len(original))
                    else:
                        # Valid gzip and unchanged Git tree; only the declared
                        # body SHA256 changes. The compressed pin must reject it.
                        altered = json.loads(gzip.decompress(original))
                        altered[3] = 'e' * 64
                        changed = gzip.compress(encode(altered), mtime=0)
                    self.assertNotEqual(changed, original)
                    for mode, error in (
                        ('changed-before', mismatch),
                        ('identical-before', None),
                        ('missing-before', 'REGULAR_FILE_OPEN_HOLD'),
                        ('symlink-before', 'REGULAR_FILE_OPEN_HOLD'),
                        ('changed-after', None),
                        ('identical-after', None),
                    ):
                        with self.subTest(index=index, suffix=suffix, mode=mode):
                            real = getattr(guard, reader)
                            fired = False
                            replacement = pins / '.replacement'
                            alternate = pins / '.alternate'

                            def replace():
                                if mode == 'missing-before':
                                    leaf.unlink()
                                elif mode == 'symlink-before':
                                    alternate.write_bytes(original)
                                    replacement.symlink_to(alternate.name)
                                    os.replace(replacement, leaf)
                                else:
                                    replacement.write_bytes(changed if mode.startswith('changed') else original)
                                    os.replace(replacement, leaf)

                            def intercept(path, **kwargs):
                                nonlocal fired
                                if path != Path(leaf.name):
                                    return real(path, **kwargs)
                                self.assertFalse(fired)
                                self.assertIsNotNone(kwargs.get('dir_fd'))
                                fired = True
                                if mode.endswith('-before'):
                                    replace()
                                    return real(path, **kwargs)
                                raw = real(path, **kwargs)
                                replace()
                                return raw

                            try:
                                with patch.object(guard, reader, intercept):
                                    if error is None:
                                        self.assertEqual(guard.verify(base), expected)
                                    else:
                                        with self.assertRaisesRegex(ValueError, '^' + error + '$'):
                                            guard.verify(base)
                                self.assertTrue(fired)
                            finally:
                                leaf.unlink(missing_ok=True)
                                leaf.write_bytes(original)
                                replacement.unlink(missing_ok=True)
                                alternate.unlink(missing_ok=True)
            self.assertEqual(guard.verify(base), expected)


if __name__ == '__main__':
    unittest.main()
