"""Single-acquisition ancestor symlink regression; no archive authority claim."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_orchard_metadata as guard


@unittest.skipUnless(os.name == 'posix' and hasattr(os, 'O_NOFOLLOW') and
                     hasattr(os, 'O_DIRECTORY') and os.open in os.supports_dir_fd,
                     'requires POSIX descriptor-relative open')
class ParentPathTests(unittest.TestCase):
    def test_144_parent_alias_denials(self):
        with tempfile.TemporaryDirectory(dir='.') as tmp:
            base = Path(tmp)
            for depth in range(1, 13):
                for variant in range(12):
                    with self.subTest(depth=depth, variant=variant):
                        case = base / f'd{depth}-v{variant}'
                        case.mkdir()
                        parts = [f'p{i}' for i in range(depth)]
                        real = case.joinpath(*parts)
                        real.mkdir(parents=True)
                        body = bytes([variant]) * (depth + 1)
                        (real / 'meta').write_bytes(body)
                        good = real / 'meta'
                        if variant % 2:
                            good = good.absolute()
                        self.assertEqual(guard.regular_snapshot(good, len(body), 'LIMIT'), body)
                        index = variant % depth
                        parent = case.joinpath(*parts[:index])
                        alias = parent / 'alias'
                        target = parent / parts[index]
                        alias.symlink_to(target.absolute() if variant % 3 else target.name,
                                         target_is_directory=True)
                        bad = alias.joinpath(*parts[index + 1:], 'meta')
                        if variant % 2:
                            bad = bad.absolute()
                        with patch.object(guard.os, 'fdopen', side_effect=AssertionError('body read')):
                            with self.assertRaisesRegex(ValueError, '^REGULAR_FILE_OPEN_HOLD$'):
                                guard.regular_snapshot(bad, len(body), 'LIMIT')

    def test_dotdot_and_final_symlink(self):
        with tempfile.TemporaryDirectory(dir='.') as tmp:
            base = Path(tmp)
            (base / 'dir').mkdir()
            (base / 'meta').write_bytes(b'x')
            (base / 'alias').symlink_to('meta')
            with self.assertRaisesRegex(ValueError, '^REGULAR_FILE_PATH_HOLD$'):
                guard.regular_snapshot(base / 'dir' / '..' / 'meta', 1, 'LIMIT')
            with self.assertRaisesRegex(ValueError, '^REGULAR_FILE_OPEN_HOLD$'):
                guard.regular_snapshot(base / 'alias', 1, 'LIMIT')


if __name__ == '__main__':
    unittest.main()
