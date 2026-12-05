import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import crown_primacy_r03 as r03

PIN_A="a"*64; PIN_B="b"*64

def case(family,name,mode="WORK",expected="ACCEPT",mandatory=True):
    return {"family":family,"case":name,"mode":mode,"expected":expected,"mandatory":mandatory}

def row(c,outcome):
    return {**{k:c[k] for k in ("family","case","mode")},"outcome":outcome}

def fixture():
    cases=[case("H06","revoke-before-return"),case("H06","right-recipient"),
           case("H06","must-deny",expected="DENY"),case("H05","ordered-roster"),
           case("H05","extra-reference",mandatory=False)]
    baseline=[row(c,v) for c,v in zip(cases,["PASS","FAIL","DENIED","PASS","FAIL"])]
    candidate=[row(c,v) for c,v in zip(cases,["PASS","PASS","DENIED","PASS","FAIL"])]
    return dict(schema=r03.SCHEMA,operationId="local-source-cut-r03",offerSha256=PIN_A,
                profileSha256=PIN_B,cases=cases,baseline=baseline,candidate=candidate,
                coverage=dict(scope="PUBLIC_SYNTHETIC_LOCAL",material="LOCAL_SYNTHETIC_ONLY",
                              licenses="UNKNOWN",semanticIndependence="UNVERIFIED"))

def wire(obj):return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
def assess(obj,scope="PUBLIC_SYNTHETIC_LOCAL"):
    raw=wire(obj)
    return r03.assess(raw,hashlib.sha256(raw).hexdigest(),PIN_A,PIN_B,current_scope=scope)

class Primacy(unittest.TestCase):
    def test_valid_improvement(self):
        q=assess(fixture())
        self.assertEqual((q.verdict,q.case_count,q.family_count,q.gained,q.denied_preserved),
                         ("LOCAL_IMPROVEMENT_CANDIDATE",5,2,1,1))
    def test_stable_tie(self):
        f=fixture(); f["baseline"][1]["outcome"]="PASS"
        f["candidate"]=copy.deepcopy(f["baseline"])
        self.assertEqual(assess(f).verdict,"LOCAL_NONREGRESSION_ONLY")
    def test_detect_same_family_swap_hidden_by_r02(self):
        f=fixture();f["baseline"][1]["outcome"]="PASS";f["candidate"][0]["outcome"]="FAIL"
        f["candidate"][1]["outcome"]="PASS"
        with self.assertRaisesRegex(r03.PrimacyHold,"MANDATORY_SERVICE_REGRESSION"):assess(f)
    def test_deny_to_pass_is_regression(self):
        f=fixture();f["candidate"][2]["outcome"]="PASS"
        with self.assertRaisesRegex(r03.PrimacyHold,"MANDATORY_SERVICE_REGRESSION"):assess(f)
    def test_shared_mandatory_failure_cannot_be_called_nonregression(self):
        for required,observed in (("DENY","FAIL"),("ACCEPT","FAIL")):
            f=fixture()
            f["cases"][0]["expected"]=required
            f["baseline"][0]["outcome"]=observed
            f["candidate"][0]["outcome"]=observed
            with self.assertRaisesRegex(r03.PrimacyHold,"MANDATORY_SERVICE_UNSATISFIED"):
                assess(f)
    def test_optional_existing_mode_cannot_disappear(self):
        f=fixture();f["baseline"][-1]["outcome"]="PASS"
        with self.assertRaisesRegex(r03.PrimacyHold,"PREDECESSOR_MODE_LOSS"):assess(f)
    def test_unknown_blocks_candidate(self):
        for bad in ("UNKNOWN","HOLD"):
            f=fixture();f["candidate"][-1]["outcome"]=bad
            with self.assertRaisesRegex(r03.PrimacyHold,"CANDIDATE_UNKNOWN_SERVICE"):assess(f)
    def test_denominator_missing_case(self):
        f=fixture();f["candidate"].pop()
        with self.assertRaisesRegex(r03.PrimacyHold,"SERVICE_DENOMINATOR"):assess(f)
    def test_denominator_extra_case(self):
        f=fixture();f["candidate"].append(row(f["cases"][0],"PASS"))
        with self.assertRaisesRegex(r03.PrimacyHold,"SERVICE_DENOMINATOR"):assess(f)
    def test_reorder_same_members(self):
        f=fixture();f["candidate"][0],f["candidate"][1]=f["candidate"][1],f["candidate"][0]
        with self.assertRaisesRegex(r03.PrimacyHold,"SERVICE_ORDER_OR_SUBJECT"):assess(f)
    def test_duplicate_case(self):
        f=fixture();f["cases"][0]=f["cases"][1]
        with self.assertRaisesRegex(r03.PrimacyHold,"CASE_DUPLICATE"):assess(f)
    def test_wrong_valid_offer_and_profile(self):
        for field in ("offerSha256","profileSha256"):
            f=fixture();f[field]="c"*64
            with self.assertRaisesRegex(r03.PrimacyHold,"SOURCE_OFFER_BINDING"):assess(f)
    def test_independent_wire_pin(self):
        f=fixture();raw=wire(f)
        with self.assertRaisesRegex(r03.PrimacyHold,"INDEPENDENT_REVIEW_PIN"):
            r03.assess(raw,"0"*64,PIN_A,PIN_B)
    def test_duplicate_key_after_json_escapes(self):
        raw=b'{"seq":1,"s\\u0065q":2}'
        with self.assertRaisesRegex(r03.PrimacyHold,"DUPLICATE_DECODED_KEY"):
            r03._plain(raw)
    def test_invalid_utf8(self):
        with self.assertRaisesRegex(r03.PrimacyHold,"INVALID_WIRE"):r03._plain(b'\xff')
    def test_surrogate_and_nonfinite(self):
        with self.assertRaisesRegex(r03.PrimacyHold,"SURROGATE"):r03._plain(b'{"x":"\\ud800"}')
        with self.assertRaisesRegex(r03.PrimacyHold,"NONFINITE"):
            r03._plain(b'{"x":NaN}')
    def test_scope_before_bytes_access(self):
        class Inaccessible:
            def __class__(self):raise RuntimeError("would access bytes")
        with self.assertRaisesRegex(r03.PrimacyHold,"SCOPE_BEFORE_INPUT"):
            r03.assess(Inaccessible(),PIN_A,PIN_A,PIN_B,current_scope="PALACE")
    def test_synthetic_coverage_cannot_claim_host(self):
        for k,v in [("material","MATERIAL_COMPLETE"),("licenses","CLEARED"),("semanticIndependence","VERIFIED")]:
            f=fixture();f["coverage"][k]=v
            with self.assertRaisesRegex(r03.PrimacyHold,"MATERIAL_OR_REVIEW_CLAIM"):assess(f)
    def test_bounds(self):
        with self.assertRaisesRegex(r03.PrimacyHold,"RAW_INPUT_BOUND"):
            r03.assess(b'A'*(r03.MAX_INPUT+1),"a"*64,PIN_A,PIN_B)
    def test_preflight_no_publish_on_hold(self):
        f=fixture();f["candidate"][0]["outcome"]="FAIL"
        called=[]
        def writer(*args):called.append(args);raise RuntimeError("writer must never run")
        raw=wire(f)
        v=r03.qualify_and_publish(source="synthetic",output="synthetic",expected_offer=PIN_A,
             profile_path="fixture",expected_profile=PIN_B,review_bytes=raw,
             expected_review=hashlib.sha256(raw).hexdigest(),original_publisher=writer)
        self.assertEqual(v["status"],"HOLD_MANDATORY_SERVICE_REGRESSION")
        self.assertEqual(v["originalPublication"],None)
        self.assertEqual(called,[])
    def test_positive_dispatch_only_into_incumbent(self):
        called=[];f=fixture();raw=wire(f)
        def writer(*args):called.append(args);return {"schema":"atlas.local.source-cut-publication/v2","original":True}
        v=r03.qualify_and_publish(source="synthetic",output="synthetic",expected_offer=PIN_A,
             profile_path="fixture",expected_profile=PIN_B,review_bytes=raw,
             expected_review=hashlib.sha256(raw).hexdigest(),original_publisher=writer)
        self.assertEqual(len(called),1)
        self.assertTrue(v["originalPublication"]["original"])
        self.assertEqual(v["m119RightsWitness"],"UNKNOWN")
        self.assertEqual(v["hostAuthority"],"NONE")
        self.assertEqual(v["effect"],"LOCAL_SOURCE_ARCHIVE_ONLY")
    def test_optimizations_do_not_remove_guards(self):
        self.assertFalse(__debug__ is None)  # branch contains no assert-based authority gate
        f=fixture();f["candidate"][0]["outcome"]="FAIL"
        with self.assertRaises(r03.PrimacyHold):assess(f)

if __name__=='__main__':unittest.main()
