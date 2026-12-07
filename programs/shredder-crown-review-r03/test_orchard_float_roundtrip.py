"""Qualify decimal-value preservation across canonical JSON receipts."""
import json
import math
import unittest
from decimal import Decimal
import verify_orchard_metadata as v


class FloatRoundtrip(unittest.TestCase):
    def test_decimal_roundtrip(self):
        for i in range(1, 13):
            cases = [
                (f'{i}.25', True), (f'-{i}.25', True),
                (f'{i}2500e-4', True), ('-0.000e100', True),
                ('5e-324', True), (f'{i}.0', True),
                (f'{i}.0000000000000000001', False),
                (f'-{i}.0000000000000000001', False),
                (f'{2**54+4*i+1}.0', False), ('4e-324', False),
                ('1e-999', False), ('1e999', False),
            ]
            for token, expected in cases:
                with self.subTest(seed=i, token=token):
                    raw = '{"aux":' + token + '}'
                    if not expected:
                        with self.assertRaises(ValueError):
                            v.strict_loads(raw)
                        continue
                    obj = v.strict_loads(raw)
                    serialized = json.dumps(obj, sort_keys=True, separators=(',', ':'))
                    reread = json.loads(serialized, parse_float=Decimal)
                    self.assertEqual(reread['aux'], Decimal(token))
                    if token.startswith('-0.'):
                        self.assertEqual(math.copysign(1, obj['aux']), -1)
                        self.assertTrue(reread['aux'].is_signed())


if __name__ == '__main__':
    unittest.main()
