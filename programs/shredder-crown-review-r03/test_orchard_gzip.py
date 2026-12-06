"""Qualify gzip framing without reading donor bodies or granting release eligibility."""
import gzip
import json
import unittest

import verify_orchard_metadata as guard


class GzipFraming(unittest.TestCase):
    def test_member_framing(self):
        for i in range(12):
            row = [f'{i+1:02x}61', '100644', 'a'*40, 'b'*64, i, 'TRACKED_BLOB']
            raw = json.dumps(row).encode('ascii') + b'\n'
            packed = gzip.compress(raw, mtime=0)
            valid = [
                (packed, [row]),
                (gzip.compress(raw[:i+1], mtime=0) + gzip.compress(raw[i+1:], mtime=0), [row]),
                (packed + b'\0' * (i+1), [row]),
                (gzip.compress(b'', mtime=0), []),
            ]
            invalid = [b'', b'bad' + packed, packed[:2], packed[:-9], packed[:-1],
                       packed[:-8] + bytes([packed[-8] ^ 1]) + packed[-7:],
                       packed[:-4] + bytes([packed[-4] ^ 1]) + packed[-3:],
                       packed + b'bad']
            for j, (blob, expected) in enumerate(valid):
                with self.subTest(i=i, valid=j):
                    budget = guard.ReviewBudget(len(blob), len(raw))
                    self.assertEqual(list(guard.iter_ledger_rows(blob, budget=budget)), expected)
                    self.assertEqual(budget.decoded_bytes, len(raw) if expected else 0)
            for j, blob in enumerate(invalid):
                with self.subTest(i=i, invalid=j):
                    budget = guard.ReviewBudget(len(blob), len(raw))
                    with self.assertRaisesRegex(ValueError, '^LEDGER_GZIP_HOLD$'):
                        list(guard.iter_ledger_rows(blob, budget=budget))
                    self.assertLessEqual(budget.decoded_bytes, len(raw))

    def test_preserve_budget_denials(self):
        raw = b'[1]\n'
        blob = gzip.compress(raw, mtime=0)
        for kwargs, reason in [({'decoded_limit': 3}, 'LEDGER_DECODED_LIMIT'),
                               ({'row_limit': 3}, 'LEDGER_ROW_LIMIT'),
                               ({'budget': guard.ReviewBudget(len(blob), 3)}, 'AGGREGATE_DECODED_LIMIT')]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, '^'+reason+'$'):
                list(guard.iter_ledger_rows(blob, **kwargs))


if __name__ == '__main__':
    unittest.main()
