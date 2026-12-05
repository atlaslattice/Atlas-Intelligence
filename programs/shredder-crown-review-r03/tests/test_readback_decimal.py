"""Exact decimal readback comparisons; no new source writer or authority."""
import json
from pathlib import Path
import sys
import unittest
from decimal import Decimal

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from publication_readback_r03 import _strict_json, _same_json, _same_row
from crown_primacy_r03 import PrimacyHold

class DecimalReadback(unittest.TestCase):
    def test_144_binary64_collisions(self):
        for i in range(1,49):
            pairs=[(f'{i}.00000000000000000000000001',f'{i}.00000000000000000000000002'),
                   (f'0e-{i}',f'-0e-{i}'),
                   (f'{i}e-400',f'{i+1}e-400')]
            for a,b in pairs:
                with self.subTest(i=i,a=a,b=b):
                    self.assertEqual(json.loads(a),json.loads(b))
                    left=_strict_json(('{"kind":"gitlink","external":['+a+']}').encode())
                    right=_strict_json(('{"kind":"gitlink","external":['+b+']}').encode())
                    self.assertFalse(_same_json(left,right))
                    self.assertFalse(_same_row(left,right))

    def test_equivalent_decimal_values_and_distinct_types(self):
        for a,b in [('1.0','1.00'),('0.0','0e-1'),('-0.0','-0.00'),
                    ('1e-400','10e-401'),('1.25','125e-2')]:
            with self.subTest(a=a,b=b):
                self.assertTrue(_same_json(_strict_json(a.encode()),_strict_json(b.encode())))
        self.assertFalse(_same_json(_strict_json(b'1'),_strict_json(b'1.0')))
        self.assertFalse(_same_json(_strict_json(b'true'),_strict_json(b'1')))
        self.assertEqual(_strict_json(b'1e-10000'),Decimal('1e-10000'))

    def test_bounds_and_inherited_unicode_behavior(self):
        for token,code in [('1e309','HOLD_INVALID_UNICODE'),('1e-10001','HOLD_DECIMAL_BOUND'),
                           ('1.'+'0'*640,'HOLD_DECIMAL_BOUND'),
                           ('1e-99999999999999999999999999999','HOLD_DECIMAL_BOUND'),
                           ('{"x":"\\ud800","n":0.25}','HOLD_INVALID_UNICODE'),
                           ('{"n":0.25,"n":0.5}','HOLD_DUPLICATE_DECODED_KEY'),
                           ('NaN','HOLD_NONFINITE_JSON')]:
            with self.subTest(token=token[:80]):
                with self.assertRaisesRegex(PrimacyHold,code):
                    _strict_json(token.encode())

if __name__=='__main__':unittest.main()
