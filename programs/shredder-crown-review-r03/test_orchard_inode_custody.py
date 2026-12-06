"""Deterministic same-inode changes at snapshot boundaries; no atomicity claim."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_orchard_metadata as guard


@unittest.skipUnless(os.name == 'posix' and hasattr(os, 'O_NOFOLLOW') and
                     os.open in os.supports_dir_fd, 'requires POSIX descriptors')
class InodeCustodyTests(unittest.TestCase):
    def test_144_same_inode_controls(self):
        with tempfile.TemporaryDirectory(dir='.') as tmp:
            base = Path(tmp).absolute()
            leaf = base / 'snapshot'
            parent = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
            try:
                for size in (1, 2, 3, 7, 15, 31, 63, 127, 255, 511, 1023, 4097):
                    for relative in (False, True):
                        for mode in ('stable', 'overwrite-before', 'overwrite-after',
                                     'truncate', 'grow', 'restore-mtime'):
                            with self.subTest(size=size, relative=relative, mode=mode):
                                original = b'a' * size
                                leaf.write_bytes(original)
                                os.utime(leaf, ns=(1_000_000_000, 1_000_000_000))
                                # Separate actual inode timestamps even on millisecond clocks.
                                time.sleep(0.003)
                                start = leaf.stat()
                                real = os.fstat
                                seen = []
                                budget = guard.ReviewBudget(size * 2 + 2, 0)

                                def mutate():
                                    with leaf.open('r+b') as writer:
                                        if mode == 'truncate':
                                            writer.truncate(size - 1)
                                        elif mode == 'grow':
                                            writer.seek(0, os.SEEK_END)
                                            writer.write(b'b')
                                        else:
                                            writer.write(b'b' * size)
                                    if mode == 'restore-mtime':
                                        os.utime(leaf, ns=(start.st_atime_ns, start.st_mtime_ns))
                                    end = leaf.stat()
                                    self.assertEqual((start.st_dev, start.st_ino),
                                                     (end.st_dev, end.st_ino))
                                    if mode == 'restore-mtime':
                                        self.assertEqual(start.st_mtime_ns, end.st_mtime_ns)
                                        self.assertNotEqual(start.st_ctime_ns, end.st_ctime_ns)

                                def witness(fd):
                                    # The real fstat is retained; only schedule the writer.
                                    if len(seen) == 1 and mode == 'overwrite-after':
                                        mutate()
                                    st = real(fd)
                                    self.assertEqual((st.st_dev, st.st_ino),
                                                     (start.st_dev, start.st_ino))
                                    seen.append(st)
                                    if len(seen) == 1 and mode not in ('stable', 'overwrite-after'):
                                        mutate()
                                    return st

                                path = Path(leaf.name) if relative else leaf
                                with patch.object(guard.os, 'fstat', witness):
                                    if mode == 'stable':
                                        self.assertEqual(guard.regular_snapshot(
                                            path, size * 2 + 2, 'CAP', budget,
                                            dir_fd=parent if relative else None), original)
                                    else:
                                        with self.assertRaisesRegex(ValueError, '^REGULAR_FILE_CHANGED$'):
                                            guard.regular_snapshot(path, size * 2 + 2, 'CAP', budget,
                                                dir_fd=parent if relative else None)
                                self.assertEqual(len(seen), 2)
                                # Logical admission, not physical I/O: failed reads may consume bytes.
                                self.assertEqual(budget.wire_bytes, size if mode == 'stable' else 0)
            finally:
                os.close(parent)


if __name__ == '__main__':
    unittest.main()
