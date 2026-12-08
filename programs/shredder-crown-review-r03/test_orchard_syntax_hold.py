"""Stable JSON grammar refusal across metadata ingress; no donor bodies."""
import gzip
import json
import unittest
import verify_orchard_metadata as v


class SyntaxHold(unittest.TestCase):
    def test_matrix(self):
        for i in range(12):
            value = 'seed-%02d' % i
            good = ('{"v":"%s"}' % value).encode('ascii')
            inputs = [('valid', good),
                      ('missing-colon', good.replace(b':', b' ', 1)),
                      ('trailing-comma', good[:-1] + b',}'),
                      ('extra-document', good + b' {}')]
            readers = [('run', v.strict_loads, lambda x: x, {'v': value}),
                       ('roster', v.parse_roster_jsonl, lambda x: x + b'\n', [{'v': value}]),
                       ('ledger', lambda x: list(v.iter_ledger_rows(x)),
                        lambda x: gzip.compress(x + b'\n'), [{'v': value}])]
            for ingress, read, wrap, expected in readers:
                for name, raw in inputs:
                    with self.subTest(seed=i, ingress=ingress, case=name):
                        if name == 'valid':
                            self.assertEqual(read(wrap(raw)), expected)
                        else:
                            with self.assertRaisesRegex(ValueError, '^JSON_SYNTAX_HOLD$') as caught:
                                read(wrap(raw))
                            self.assertIsInstance(caught.exception.__cause__, json.JSONDecodeError)

    def test_other_holds_unchanged(self):
        cases = [(b'"\xff"', 'JSON_ENCODING_HOLD'),
                 (b'"\\ud800"', 'JSON_UNICODE_SCALAR_HOLD'),
                 (b'1' * 641, 'JSON_INTEGER_DIGITS_HOLD'),
                 (b'1.00000000000000000001', 'JSON_FLOAT_ROUNDTRIP_HOLD'),
                 (b'{"x":1,"x":2}', 'DUPLICATE_JSON_KEY'),
                 (b'NaN', 'NONFINITE_JSON_CONSTANT'),
                 (b'[' * 65 + b']' * 65, 'JSON_DEPTH_LIMIT'),
                 (b'1e999', 'UNREPRESENTABLE_JSON_FLOAT')]
        for raw, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, '^' + reason + '$'):
                v.strict_loads(raw)
        with self.assertRaisesRegex(ValueError, '^LEDGER_GZIP_HOLD$'):
            list(v.iter_ledger_rows(b''))


if __name__ == '__main__':
    unittest.main()
