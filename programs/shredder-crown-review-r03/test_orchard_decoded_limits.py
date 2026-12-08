"""Bounded gzip JSONL review tests; no donor bodies or host reservation."""
import gzip
import io
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import verify_orchard_metadata as guard


class DecodedLimitTests(unittest.TestCase):
    def test_144_adverse_rows_and_totals(self):
        # Distinct decoded inputs. The previous text iterator accepts each.
        for size in range(12, 24):
            for variant in range(6):
                line = b'"' + bytes([65 + variant]) * size + b'"\n'
                wire = gzip.compress(line, mtime=0)
                with self.subTest(kind='row', size=size, variant=variant):
                    with gzip.open(io.BytesIO(wire), 'rt', encoding='ascii') as old:
                        self.assertEqual(len(list(map(guard.strict_loads, old))), 1)
                    with self.assertRaisesRegex(ValueError, 'LEDGER_ROW_LIMIT'):
                        list(guard.iter_ledger_rows(wire, decoded_limit=1000,
                                                    row_limit=len(line)-1))
                second = b'"' + bytes([97 + variant]) * size + b'"\n'
                wire = gzip.compress(line + second, mtime=0)
                with self.subTest(kind='total', size=size, variant=variant):
                    with gzip.open(io.BytesIO(wire), 'rt', encoding='ascii') as old:
                        self.assertEqual(len(list(map(guard.strict_loads, old))), 2)
                    rows = guard.iter_ledger_rows(wire, decoded_limit=len(line+second)-1,
                                                  row_limit=1000)
                    self.assertEqual(next(rows), chr(65+variant)*size)
                    with self.assertRaisesRegex(ValueError, 'LEDGER_DECODED_LIMIT'):
                        next(rows)

    def test_exact_boundaries_and_multi_member(self):
        for raw in (b'1\n', b'1\r\n', b'1', b'1\n2\n'):
            wire = gzip.compress(raw, mtime=0)
            self.assertEqual(list(guard.iter_ledger_rows(wire, decoded_limit=len(raw),
                                                        row_limit=len(raw))),
                             [int(x) for x in raw.splitlines()])
        wire = gzip.compress(b'1\n', mtime=0) + gzip.compress(b'2\n', mtime=0)
        self.assertEqual(list(guard.iter_ledger_rows(wire, decoded_limit=4, row_limit=2)), [1, 2])
        self.assertEqual(list(guard.iter_ledger_rows(gzip.compress(b''), decoded_limit=0)), [])
        damaged = wire[:-1]
        with self.assertRaisesRegex(ValueError, '^LEDGER_GZIP_HOLD$') as caught:
            list(guard.iter_ledger_rows(damaged, decoded_limit=4, row_limit=2))
        self.assertIsInstance(caught.exception.__cause__, (EOFError, OSError))

    def test_probe_bounds_before_parse(self):
        wire = gzip.compress(b'"' + b'x' * 65536 + b'"\n', mtime=0)
        with patch.object(guard, 'strict_loads', side_effect=AssertionError('parser entered')):
            with self.assertRaisesRegex(ValueError, 'LEDGER_ROW_LIMIT'):
                list(guard.iter_ledger_rows(wire, decoded_limit=1000, row_limit=32))
        for bad in (True, -1, 1.5):
            with self.assertRaisesRegex(ValueError, 'LEDGER_LIMIT_CONFIG'):
                list(guard.iter_ledger_rows(wire, decoded_limit=bad))


class SnapshotTests(unittest.TestCase):
    def test_compressed_snapshot_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ledger.gz'
            for size in range(1, 13):
                for variant in range(12):
                    wire = gzip.compress(bytes(range(size)) + bytes([variant]), mtime=0)
                    path.write_bytes(wire)
                    with self.subTest(size=size, variant=variant):
                        self.assertEqual(guard.read_ledger_snapshot(path, compressed_limit=len(wire)), wire)
                        with self.assertRaisesRegex(ValueError, 'LEDGER_COMPRESSED_LIMIT'):
                            guard.read_ledger_snapshot(path, compressed_limit=len(wire)-1)
            path.write_bytes(b'')
            self.assertEqual(guard.read_ledger_snapshot(path, compressed_limit=0), b'')

    def test_compressed_snapshot_probe_and_config(self):
        class RecordingStream(io.BytesIO):
            def read(self, n=-1):
                sizes.append(n)
                return super().read(n)
        sizes = []
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ledger.gz'
            path.write_bytes(b'x' * 32)
            with patch.object(guard.os, 'fdopen', return_value=RecordingStream(b'x' * 33)):
                with self.assertRaisesRegex(ValueError, 'LEDGER_COMPRESSED_LIMIT'):
                    guard.read_ledger_snapshot(path, compressed_limit=32)
            self.assertEqual(sizes, [33])
            with patch.object(guard.os, 'open', side_effect=AssertionError('opened')):
                for bad in (True, -1, 1.5, None):
                    with self.assertRaisesRegex(ValueError, 'LEDGER_LIMIT_CONFIG'):
                        guard.read_ledger_snapshot(path, compressed_limit=bad)


if __name__ == '__main__':
    unittest.main()
