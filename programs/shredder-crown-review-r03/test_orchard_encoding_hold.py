"""Cross-ingress byte-decoding regression; no donor bodies or external I/O."""
import gzip
import unittest
import verify_orchard_metadata as v


class EncodingHold(unittest.TestCase):
    def test_matrix(self):
        for i in range(12):
            prefix = ('{"v":"seed-%02d-' % i).encode('ascii')
            suffix = b'"}'
            valid = {'v': 'seed-%02d-é' % i}
            good = prefix + 'é'.encode('utf-8') + suffix
            escaped = prefix + b'\\u00e9' + suffix
            invalid = prefix + b'\xff' + suffix
            incomplete = prefix + b'\xc2' + suffix
            cases = [
                ('run-utf8', v.strict_loads, good, valid),
                ('run-utf16', v.strict_loads, good.decode().encode('utf-16'), valid),
                ('run-utf32', v.strict_loads, good.decode().encode('utf-32'), valid),
                ('run-invalid-utf8', v.strict_loads, invalid, None),
                ('run-invalid-utf16', v.strict_loads, good.decode().encode('utf-16') + b'\x00', None),
                ('run-invalid-utf32', v.strict_loads, good.decode().encode('utf-32') + b'\x00', None),
                ('roster-utf8', v.parse_roster_jsonl, good + b'\r\n', [valid]),
                ('roster-invalid', v.parse_roster_jsonl, invalid + b'\n', None),
                ('roster-incomplete', v.parse_roster_jsonl, incomplete + b'\n', None),
                ('ledger-escaped', lambda b: list(v.iter_ledger_rows(gzip.compress(b))), escaped + b'\n', [valid]),
                ('ledger-nonascii', lambda b: list(v.iter_ledger_rows(gzip.compress(b))), good + b'\n', None),
                ('ledger-invalid', lambda b: list(v.iter_ledger_rows(gzip.compress(b))), invalid + b'\n', None),
            ]
            for name, decode, raw, expected in cases:
                with self.subTest(seed=i, case=name):
                    if expected is None:
                        with self.assertRaisesRegex(ValueError, '^JSON_ENCODING_HOLD$') as caught:
                            decode(raw)
                        self.assertIsInstance(caught.exception.__cause__, UnicodeDecodeError)
                    else:
                        self.assertEqual(decode(raw), expected)

    def test_other_holds_unchanged(self):
        for raw, reason in [(b'"\\ud800"', 'JSON_UNICODE_SCALAR_HOLD'),
                            (b'"\xed\xa0\x80"', 'JSON_UNICODE_SCALAR_HOLD'),
                            (b'1' * 641, 'JSON_INTEGER_DIGITS_HOLD'),
                            (b'1.00000000000000000001', 'JSON_FLOAT_ROUNDTRIP_HOLD'),
                            (b'{"x":1,"x":2}', 'DUPLICATE_JSON_KEY')]:
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(ValueError, '^' + reason + '$'):
                    v.strict_loads(raw)
        with self.assertRaisesRegex(ValueError, '^LEDGER_GZIP_HOLD$'):
            list(v.iter_ledger_rows(b''))


if __name__ == '__main__':
    unittest.main()
