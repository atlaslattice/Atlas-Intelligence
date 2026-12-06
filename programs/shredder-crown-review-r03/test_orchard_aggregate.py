"""Offline review-only aggregate admission and regular-file controls."""
import gzip
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import os

import verify_orchard_metadata as guard


class AggregateTests(unittest.TestCase):
    def test_144_real_file_and_budget_controls(self):
        for size in range(1, 13):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                row = b'"' + b'x' * size + b'"\n'
                wire = gzip.compress(row, mtime=0)
                n, d = len(wire), len(row)
                p = base / 'ledger'
                p.write_bytes(wire)
                link = base / 'link'
                link.symlink_to(p)
                fifo = base / 'fifo'
                os.mkfifo(fifo)
                B = guard.ReviewBudget
                b = B(n, d)
                self.assertEqual(guard.read_ledger_snapshot(p, budget=b), wire)
                self.assertEqual(list(guard.iter_ledger_rows(wire, budget=b)), ['x' * size])
                self.assertEqual((b.wire_bytes, b.decoded_bytes), (n, d))
                for budget, reason in ((B(n-1, d), 'AGGREGATE_WIRE_LIMIT'),
                                       (B(n, d), 'LEDGER_COMPRESSED_LIMIT')):
                    limit = n if reason.startswith('AGGREGATE') else n-1
                    with patch.object(guard.os, 'fdopen', side_effect=AssertionError('body read')):
                        with self.assertRaisesRegex(ValueError, '^' + reason + '$'):
                            guard.read_ledger_snapshot(p, compressed_limit=limit, budget=budget)
                    self.assertEqual(budget.wire_bytes, 0)
                with patch.object(guard, 'strict_loads', side_effect=AssertionError('decode entered')):
                    with self.assertRaisesRegex(ValueError, '^AGGREGATE_DECODED_LIMIT$'):
                        list(guard.iter_ledger_rows(wire, budget=B(n, d-1)))
                b = B(2*n, 2*d)
                for _ in range(2):
                    guard.read_metadata_snapshot(p, limit=n, reason='META', budget=b)
                with self.assertRaisesRegex(ValueError, '^AGGREGATE_WIRE_LIMIT$'):
                    guard.read_ledger_snapshot(p, budget=b)
                for _ in range(2):
                    list(guard.iter_ledger_rows(wire, budget=b))
                with self.assertRaisesRegex(ValueError, '^AGGREGATE_DECODED_LIMIT$'):
                    list(guard.iter_ledger_rows(wire, budget=b))
                for target, reason in ((link, 'REGULAR_FILE_OPEN_HOLD'),
                                       (fifo, 'REGULAR_FILE_REQUIRED'),
                                       (base, 'REGULAR_FILE_REQUIRED'),
                                       (base/'absent', 'REGULAR_FILE_OPEN_HOLD')):
                    with self.assertRaisesRegex(ValueError, '^' + reason + '$'):
                        guard.read_ledger_snapshot(target)
                with self.assertRaisesRegex(ValueError, '^LEDGER_DECODED_LIMIT$'):
                    list(guard.iter_ledger_rows(wire, decoded_limit=d-1, budget=B(n, d)))
                with self.assertRaisesRegex(ValueError, '^LEDGER_ROW_LIMIT$'):
                    list(guard.iter_ledger_rows(wire, row_limit=d-1, budget=B(n, d)))
                self.assertEqual((b.wire_bytes, b.decoded_bytes), (2*n, 2*d))

    def test_growth_probe(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'ledger'
            p.write_bytes(b'abc')
            requests = []
            class Growth(io.BytesIO):
                def read(self, n=-1):
                    requests.append(n)
                    return super().read(n)
            with patch.object(guard.os, 'fdopen', return_value=Growth(b'abcd')):
                with self.assertRaisesRegex(ValueError, '^LEDGER_COMPRESSED_LIMIT$'):
                    guard.read_ledger_snapshot(p, compressed_limit=3)
            self.assertEqual(requests, [4])


if __name__ == '__main__':
    unittest.main()
