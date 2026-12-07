"""Unicode scalar admission: preserve valid text; refuse lone surrogates."""
import json
import unittest
from verify_orchard_metadata import strict_loads


class UnicodeScalarTests(unittest.TestCase):
    def test_matrix(self):
        for i in range(12):
            high = chr(0xD800 + i)
            low = chr(0xDC00 + i)
            scalar = chr(0x10000 + i * 1025)
            escaped_high = '\\u%04x' % ord(high)
            escaped_low = '\\u%04x' % ord(low)
            paired = escaped_high + escaped_low
            cases = [
                ('escaped-high', '"' + escaped_high + '"', None),
                ('escaped-low', '"' + escaped_low + '"', None),
                ('nested-value', '{"a":["' + escaped_high + '"]}', None),
                ('nested-key', '[{"' + escaped_low + '":1}]', None),
                ('reversed-pair', '"' + escaped_low + escaped_high + '"', None),
                ('raw-str', '"' + high + '"', None),
                ('utf8-surrogate', ('"' + low + '"').encode('utf-8', 'surrogatepass'), None),
                ('utf16-surrogate', ('"' + high + '"').encode('utf-16', 'surrogatepass'), None),
                ('escaped-pair', '"' + paired + '"', scalar),
                ('raw-scalar', json.dumps(scalar, ensure_ascii=False).encode('utf-8'), scalar),
                ('scalar-key', '{"' + paired + '":1}', {scalar: 1}),
                ('literal-escape', json.dumps(escaped_high), escaped_high),
            ]
            for label, raw, expected in cases:
                with self.subTest(seed=i, case=label):
                    if expected is None:
                        with self.assertRaisesRegex(ValueError, '^JSON_UNICODE_SCALAR_HOLD$'):
                            strict_loads(raw)
                    else:
                        self.assertEqual(strict_loads(raw), expected)


if __name__ == '__main__':
    unittest.main()
