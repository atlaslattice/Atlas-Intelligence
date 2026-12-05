"""Additive local preflight for the incumbent R02 whole-source Shredder.

No autonomous effect, identity grant, new broker/registry, original-receipt issuer,
new database, or production security decision. Importing this file performs no I/O.
The existing R02 reader / transactional-cut publisher are supplied by the caller.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Callable

SCHEMA = "atlas.shredder.primacy-offer/v1"
MAX_INPUT = 131072
MAX_CASES = 1024
HEX = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}\Z")

class PrimacyHold(ValueError):
    """A non-promoting, explicit local review HOLD."""
    def __init__(self, code):
        super().__init__(code)
        self.code=code

def ensure(ok, code):
    if not ok:
        raise PrimacyHold(code)

def _pairs(pairs):
    data={}
    for k,v in pairs:
        ensure(k not in data,"HOLD_DUPLICATE_DECODED_KEY")
        data[k]=v
    return data

def _no_constant(value):
    raise PrimacyHold("HOLD_NONFINITE_JSON")

def _check_wire_depth(src):
    # Bound container depth before invoking the recursive JSON decoder. Strings
    # (including escaped quotes/backslashes) are not structural delimiters.
    depth=0; quoted=False; escaped=False
    for ch in src:
        if quoted:
            if escaped: escaped=False
            elif ch=="\\": escaped=True
            elif ch=='"': quoted=False
        elif ch=='"': quoted=True
        elif ch in "[{":
            depth+=1
            ensure(depth<=21,"HOLD_DEPTH")
        elif ch in "]}": depth-=1
    # The decoder still validates syntax, matching delimiters and escapes.


def _bounded_int(token):
    # No accepted review fields require large integers. Keep small integers
    # compatible with the generic decoder and avoid runtime-dependent limits.
    ensure(len(token.lstrip("-"))<=640,"HOLD_INTEGER_BOUND")
    try:
        return int(token)
    except ValueError as exc:
        raise PrimacyHold("HOLD_INTEGER_BOUND") from exc


def _plain(raw):
    ensure(type(raw) is bytes and 0<len(raw)<=MAX_INPUT,"HOLD_RAW_INPUT_BOUND")
    try:
        src=raw.decode("utf-8",errors="strict")
        # Python's decoder refuses invalid UTF-8 and encoded surrogate sequences.
        _check_wire_depth(src)
        obj=json.loads(src,object_pairs_hook=_pairs,parse_constant=_no_constant,
                       parse_int=_bounded_int)
    except RecursionError as exc:
        raise PrimacyHold("HOLD_DEPTH") from exc
    except (UnicodeDecodeError,UnicodeEncodeError,json.JSONDecodeError) as exc:
        raise PrimacyHold("HOLD_INVALID_WIRE") from exc
    # Strings assembled from JSON escapes can contain unpaired surrogates.
    def inspect(o,depth=0):
        ensure(depth<=20,"HOLD_DEPTH")
        if type(o) is str:
            ensure(not any(0xD800<=ord(ch)<=0xDFFF for ch in o),"HOLD_SURROGATE")
        elif type(o) is list:
            ensure(len(o)<=MAX_CASES,"HOLD_LIST_BOUND")
            for x in o: inspect(x,depth+1)
        elif type(o) is dict:
            ensure(len(o)<=MAX_CASES,"HOLD_OBJECT_BOUND")
            for k,v in o.items():inspect(k,depth+1);inspect(v,depth+1)
        else:
            ensure(o is None or type(o) in (bool,int),"HOLD_UNTYPED_VALUE")
    inspect(obj)
    return obj

def _sha(s):
    return hashlib.sha256(s).hexdigest()

def _id(value):
    ensure(type(value) is str and ID.fullmatch(value) is not None,"HOLD_CASE_ID")
    return value

def _hash(value):
    ensure(type(value) is str and HEX.fullmatch(value) is not None,"HOLD_EXPECTED_SHA256")
    return value

def _case(c):
    ensure(type(c) is dict and set(c)=={"family","case","mode","expected","mandatory"},"HOLD_CASE_SCHEMA")
    _id(c["family"]);_id(c["case"]);_id(c["mode"])
    ensure(c["expected"] in ("ACCEPT","DENY") and type(c["mandatory"]) is bool,"HOLD_CASE_CONTRACT")
    return (c["family"],c["case"],c["mode"])

def _actual(o):
    ensure(type(o) is dict and set(o)=={"family","case","mode","outcome"},"HOLD_RESULT_SCHEMA")
    key=(_id(o["family"]),_id(o["case"]),_id(o["mode"]))
    ensure(o["outcome"] in ("PASS","DENIED","FAIL","HOLD","UNKNOWN"),"HOLD_RESULT_VALUE")
    return key,o["outcome"]

def _result_map(rows,expected):
    ensure(type(rows) is list and len(rows)==len(expected),"HOLD_SERVICE_DENOMINATOR")
    result={}
    for row in rows:
        key,status=_actual(row)
        ensure(key not in result,"HOLD_REPEATED_CASE")
        result[key]=status
    ensure(tuple(result)==tuple(expected),"HOLD_SERVICE_ORDER_OR_SUBJECT")
    return result

def _satisfied(expected,observed):
    return (expected=="ACCEPT" and observed=="PASS") or (expected=="DENY" and observed=="DENIED")

@dataclass(frozen=True)
class QualityReview:
    verdict: str
    case_count: int
    family_count: int
    gained: int
    denied_preserved: int
    local_evidence: str="CLIENT_PINNED_SYNTHETIC_NOT_HOST_AUTHORITY"


def assess(review_bytes:bytes, expected_review_sha256:str, offer_sha256:str,
           profile_sha256:str, *, current_scope:str="PUBLIC_SYNTHETIC_LOCAL") -> QualityReview:
    # Deliberately stop before even hashing the supplied source when the scope
    # would require private, protected or host-only authority.
    ensure(current_scope=="PUBLIC_SYNTHETIC_LOCAL","HOLD_SCOPE_BEFORE_INPUT")
    _hash(expected_review_sha256);_hash(offer_sha256);_hash(profile_sha256)
    ensure(type(review_bytes) is bytes and 0<len(review_bytes)<=MAX_INPUT,"HOLD_RAW_INPUT_BOUND")
    ensure(_sha(review_bytes)==expected_review_sha256,"HOLD_INDEPENDENT_REVIEW_PIN")
    r=_plain(review_bytes)
    ensure(type(r) is dict and set(r)=={"schema","operationId","offerSha256","profileSha256","cases","baseline","candidate","coverage"},"HOLD_REVIEW_SCHEMA")
    ensure(r["schema"]==SCHEMA and _id(r["operationId"]),"HOLD_REVIEW_EDITION")
    ensure(r["offerSha256"]==offer_sha256 and r["profileSha256"]==profile_sha256,"HOLD_SOURCE_OFFER_BINDING")
    ensure(type(r["coverage"]) is dict and set(r["coverage"])=={"scope","material","licenses","semanticIndependence"},"HOLD_COVERAGE_SCHEMA")
    ensure(r["coverage"]["scope"]=="PUBLIC_SYNTHETIC_LOCAL","HOLD_PROTECTED_SCOPE")
    # Distinct material/review conditions remain explicit even when the local
    # fixture is executable; they never authorize host publication.
    ensure(r["coverage"]["material"]=="LOCAL_SYNTHETIC_ONLY" and
           r["coverage"]["licenses"]=="UNKNOWN" and
           r["coverage"]["semanticIndependence"]=="UNVERIFIED", "HOLD_MATERIAL_OR_REVIEW_CLAIM")
    cases=r["cases"]
    ensure(type(cases) is list and 0<len(cases)<=MAX_CASES,"HOLD_CASE_DENOMINATOR")
    ordered={}
    for c in cases:
        k=_case(c)
        ensure(k not in ordered,"HOLD_CASE_DUPLICATE")
        ordered[k]=c
    baseline=_result_map(r["baseline"],ordered)
    candidate=_result_map(r["candidate"],ordered)
    gains=0; denies=0
    for k,c in ordered.items():
        a=_satisfied(c["expected"],baseline[k]);b=_satisfied(c["expected"],candidate[k])
        if a and not b:
            raise PrimacyHold("HOLD_MANDATORY_SERVICE_REGRESSION" if c["mandatory"] else "HOLD_PREDECESSOR_MODE_LOSS")
        # Quality nonregression alone is never enough for a mandatory service:
        # a failure that already existed in the baseline is still a failure.
        if c["mandatory"] and not b:
            raise PrimacyHold("HOLD_MANDATORY_SERVICE_UNSATISFIED")
        if candidate[k] in ("HOLD","UNKNOWN"):
            raise PrimacyHold("HOLD_CANDIDATE_UNKNOWN_SERVICE")
        if not a and b:gains+=1
        if c["expected"]=="DENY" and b:denies+=1
    verdict="LOCAL_IMPROVEMENT_CANDIDATE" if gains else "LOCAL_NONREGRESSION_ONLY"
    return QualityReview(verdict,len(ordered),len({key[0] for key in ordered}),gains,denies)


def qualify_and_publish(*, source, output, expected_offer, profile_path, expected_profile,
                        review_bytes, expected_review, original_publisher:Callable,
                        current_scope="PUBLIC_SYNTHETIC_LOCAL"):
    """Call ORIGINAL R02 publisher only after caller-pinned local preflight.

    This wrapper never becomes a native admission/registration/receipt issuer.
    The caller owns the publisher; it is not invoked on HOLD.
    """
    try:
        quality=assess(review_bytes,expected_review,expected_offer,expected_profile,current_scope=current_scope)
    except PrimacyHold as err:
        return {"schema":"atlas.shredder.crown-r03-result/v1", "status":err.code,
                "originalPublication":None,"hostAuthority":"NONE","sourceRead":False,"effect":"NONE"}
    original=original_publisher(source,output,expected_offer,profile_path,expected_profile)
    return {"schema":"atlas.shredder.crown-r03-result/v1", "status":quality.verdict,
            "quality":{"caseCount":quality.case_count,"families":quality.family_count,
                       "caseGains":quality.gained,"denialsPreserved":quality.denied_preserved,
                       "evidenceKind":quality.local_evidence},
            "originalPublication":original,"hostAuthority":"NONE","effect":"LOCAL_SOURCE_ARCHIVE_ONLY",
            "nativeCompilerBound":False,"m119RightsWitness":"UNKNOWN","originalGoldenTraceReturn":"UNKNOWN"}
