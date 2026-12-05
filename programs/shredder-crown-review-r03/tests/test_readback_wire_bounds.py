"""Synthetic large-manifest decoder regressions; no publisher or archive I/O."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from publication_readback_r03 import _strict_json
from crown_primacy_r03 import PrimacyHold

class ReadbackWireBounds(unittest.TestCase):
    def test_integer_and_depth_matrix(self):
        for i in range(36):
            n=4400+i; d=2000+i
            for raw,code in ((b'{"x":'+b'9'*n+b'}','HOLD_INTEGER_BOUND'),
                             (b'{"x":-'+b'9'*n+b'}','HOLD_INTEGER_BOUND'),
                             (b'['*d+b'0'+b']'*d,'HOLD_DEPTH'),
                             (b'{"x":'*d+b'0'+b'}'*d,'HOLD_DEPTH')):
                with self.subTest(i=i,code=code,kind=raw[:6]):
                    with self.assertRaisesRegex(PrimacyHold,code):
                        _strict_json(raw)

    def test_large_valid_manifest_and_finite_metadata(self):
        x={'rows':[{'id':i,'size':42,'path':'a'*128} for i in range(2000)],'seconds':0.25}
        raw=json.dumps(x).encode()
        self.assertGreater(len(raw),131072)
        self.assertEqual(_strict_json(raw),x)

    def test_boundary_and_quoted_delimiters(self):
        self.assertEqual(_strict_json(b'9'*640),int('9'*640))
        with self.assertRaisesRegex(PrimacyHold,'HOLD_INTEGER_BOUND'):
            _strict_json(b'9'*641)
        raw=b'['*21+b'0'+b']'*21
        self.assertEqual(_strict_json(raw),json.loads(raw))
        with self.assertRaisesRegex(PrimacyHold,'HOLD_DEPTH'):
            _strict_json(b'['*22+b'0'+b']'*22)
        x={'path':'[{}]'*500+'"\\'}
        self.assertEqual(_strict_json(json.dumps(x).encode()),x)

    def test_prior_rejections(self):
        for raw,code in ((b'{"x":1,"x":2}','HOLD_DUPLICATE_DECODED_KEY'),
                         (b'{"x":NaN}','HOLD_NONFINITE_JSON'),
                         (b'{"x":"\\ud800"}','HOLD_INVALID_UNICODE'),
                         (b'{"x":]','HOLD_INVALID_WIRE'),
                         (b'{"x":1e999}','HOLD_INVALID_UNICODE')):
            with self.subTest(code=code):
                with self.assertRaisesRegex(PrimacyHold,code):
                    _strict_json(raw)

if __name__=='__main__':unittest.main()
