"""Public synthetic wire regressions; no real publisher or source is accessed."""
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
if os.environ.get("ATLAS_CROWN_TEST_MODULE"):
    import importlib
    r=importlib.import_module(os.environ["ATLAS_CROWN_TEST_MODULE"])
else:
    import crown_primacy_r03 as r

A="a"*64; B="b"*64

class WireBounds(unittest.TestCase):
    def qualification(self,raw):
        calls=[]
        def writer(*args):
            calls.append(args)
            return {"synthetic":True}
        v=r.qualify_and_publish(source=None,output=None,expected_offer=A,
             profile_path=None,expected_profile=B,review_bytes=raw,
             expected_review=hashlib.sha256(raw).hexdigest(),original_publisher=writer)
        return v,calls

    def check_hold(self,raw,code):
        v,calls=self.qualification(raw)
        self.assertEqual(v["status"],code)
        self.assertIsNone(v["originalPublication"])
        self.assertIs(v["sourceRead"],False)
        self.assertEqual(v["effect"],"NONE")
        self.assertEqual(calls,[])

    def test_deep_arrays_and_objects(self):
        for i in range(36):
            n=1100+i
            for raw in (b"["*n+b"0"+b"]"*n,b'{"x":'*n+b'0'+b'}'*n):
                with self.subTest(n=n,kind=raw[:1]):
                    self.check_hold(raw,"HOLD_DEPTH")

    def test_long_integer_tokens(self):
        for i in range(36):
            n=4400+i
            for sign in (b"",b"-"):
                with self.subTest(n=n,sign=sign):
                    self.check_hold(b'{"x":'+sign+b"9"*n+b"}","HOLD_INTEGER_BOUND")

    def test_exact_container_depth(self):
        self.assertEqual(r._plain(b"["*20+b"0"+b"]"*20),json.loads(b"["*20+b"0"+b"]"*20))
        self.assertEqual(r._plain(b"["*21+b"]"*21),json.loads(b"["*21+b"]"*21))
        self.check_hold(b"["*21+b"0"+b"]"*21,"HOLD_DEPTH")
        self.check_hold(b"["*22+b"]"*22,"HOLD_DEPTH")

    def test_delimiters_inside_strings(self):
        obj={"x":'['*200+'"\\'+']'*200+'{'*200+'}'*200}
        self.assertEqual(r._plain(json.dumps(obj).encode()),obj)

    def test_integer_bound(self):
        self.assertEqual(r._plain(b"9"*640),int("9"*640))
        self.check_hold(b"9"*641,"HOLD_INTEGER_BOUND")

    def test_existing_wire_rejections(self):
        for raw,code in [(b'{"x":1,"x":2}',"HOLD_DUPLICATE_DECODED_KEY"),
                         (b'{"x":NaN}',"HOLD_NONFINITE_JSON"),
                         (b'{"x":"\\ud800"}',"HOLD_SURROGATE"),
                         (b'{"x":1.2}',"HOLD_UNTYPED_VALUE"),
                         (b'{"x":]',"HOLD_INVALID_WIRE")]:
            with self.subTest(code=code):self.check_hold(raw,code)

    def test_valid_review_dispatch_unchanged(self):
        c=dict(family="H06",case="required",mode="WORK",expected="DENY",mandatory=True)
        row=dict(family="H06",case="required",mode="WORK",outcome="DENIED")
        obj=dict(schema=r.SCHEMA,operationId="synthetic",offerSha256=A,profileSha256=B,
                 cases=[c],baseline=[row],candidate=[row],coverage=dict(scope="PUBLIC_SYNTHETIC_LOCAL",
                 material="LOCAL_SYNTHETIC_ONLY",licenses="UNKNOWN",semanticIndependence="UNVERIFIED"))
        v,calls=self.qualification(json.dumps(obj).encode())
        self.assertEqual(v["status"],"LOCAL_NONREGRESSION_ONLY")
        self.assertEqual(len(calls),1)
        self.assertEqual(v["hostAuthority"],"NONE")

if __name__=="__main__":unittest.main()
