"""Qualify single-link metadata custody at both descriptor witnesses."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import verify_orchard_metadata as guard


class LinkCustodyTests(unittest.TestCase):
    def test_144_link_controls(self):
        for size in (0, 1, 2, 7, 31, 64, 127, 255, 512, 1024, 4096, 8192):
            for relative in (False, True):
                for case in ('single', 'removed', 'alias', 'alias_path', 'late_alias', 'unlinked'):
                    with self.subTest(size=size, relative=relative, case=case), tempfile.TemporaryDirectory() as tmp:
                        root = Path(tmp)
                        target, alias = root / 'target', root / 'alias'
                        body = b'x' * size
                        target.write_bytes(body)
                        if case in ('removed', 'alias', 'alias_path'):
                            os.link(target, alias)
                        if case == 'removed':
                            alias.unlink()
                        selected = alias if case == 'alias_path' else target
                        real_fstat = os.fstat
                        calls = 0
                        def witness(fd):
                            nonlocal calls
                            calls += 1
                            if calls == 2:
                                if case == 'late_alias':
                                    os.link(target, alias)
                                if case == 'unlinked':
                                    target.unlink()
                            return real_fstat(fd)
                        budget = guard.ReviewBudget(size, 0)
                        directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY) if relative else None
                        try:
                            path = Path(selected.name) if relative else selected
                            with patch.object(guard.os, 'fstat', side_effect=witness):
                                if case in ('single', 'removed'):
                                    self.assertEqual(guard.regular_snapshot(path, size, 'CAP', budget, dir_fd=directory), body)
                                    self.assertEqual(budget.wire_bytes, size)
                                    self.assertEqual(calls, 2)
                                else:
                                    with self.assertRaisesRegex(ValueError, '^REGULAR_FILE_LINK_HOLD$'):
                                        guard.regular_snapshot(path, size, 'CAP', budget, dir_fd=directory)
                                    self.assertEqual(budget.wire_bytes, 0)
                                    self.assertEqual(calls, 1 if case in ('alias', 'alias_path') else 2)
                        finally:
                            if directory is not None:
                                os.close(directory)


if __name__ == '__main__':
    unittest.main()
