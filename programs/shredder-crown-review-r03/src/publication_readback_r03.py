"""Pure local readback check against *independent caller-held* R02 source pins.

This is not an original GoldenTrace emitter, M119 rights witness, or second writer.
Only checks trusted local output directories and independently pinned profile bytes.
"""
import hashlib
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
import zipfile

from crown_primacy_r03 import PrimacyHold, ensure, _check_wire_depth, _bounded_int

HEX64=re.compile(r"[0-9a-f]{64}\Z")
MAX_PROFILE=48*1024*1024
MAX_OBJECT=96*1024*1024
MAX_LOGICAL=850*1024*1024
MAX_ROWS=160000

def _sha_file(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def _int_text(value):
    ensure(type(value) is str and re.fullmatch(r'(0|[1-9][0-9]{0,38})',value) is not None,"HOLD_COUNT_CANON")
    n=int(value)
    ensure(n<(1<<128),"HOLD_COUNT_OVERFLOW")
    return n

def _bounded_decimal(token):
    # Retain exact decimal values instead of rounding through binary64.
    ensure(len(token)<=640,'HOLD_DECIMAL_BOUND')
    try:
        value=Decimal(token)
        # Preserve the previous refusal of binary64 overflow.
        ensure(value.is_finite() and math.isfinite(float(token)),'HOLD_INVALID_UNICODE')
        ensure(abs(value.as_tuple().exponent)<=10000,'HOLD_DECIMAL_BOUND')
    except (InvalidOperation,ValueError,OverflowError) as exc:
        if isinstance(exc,PrimacyHold): raise
        raise PrimacyHold('HOLD_DECIMAL_BOUND') from exc
    return value

def _strict_json(raw):
    # Caller retains bytes; same duplicate-key/Unicode boundary as R03 but
    # does not impose the small <=128KB quota on large source manifests.
    ensure(type(raw) is bytes and len(raw)<=MAX_PROFILE,"HOLD_PROFILE_BYTE_BOUND")
    def pair(z):
        d={}
        for k,v in z:
            ensure(k not in d,"HOLD_DUPLICATE_DECODED_KEY")
            d[k]=v
        return d
    def const(v): raise PrimacyHold("HOLD_NONFINITE_JSON")
    try:
        src=raw.decode('utf-8','strict')
        _check_wire_depth(src)
        o=json.loads(src,object_pairs_hook=pair,parse_constant=const,parse_int=_bounded_int,parse_float=_bounded_decimal)
    except RecursionError as e:raise PrimacyHold('HOLD_DEPTH') from e
    except (UnicodeError,json.JSONDecodeError) as e:raise PrimacyHold('HOLD_INVALID_WIRE') from e
    # UTF-8 round trip detects surrogates assembled from JSON escapes.
    # Decimal tokens are bounded and finite; conversion to strings is solely
    # for this throwaway Unicode check, never for comparison or publication.
    try:json.dumps(o,ensure_ascii=False,allow_nan=False,default=str).encode('utf8')
    except RecursionError as e:raise PrimacyHold('HOLD_DEPTH') from e
    except (UnicodeError,ValueError) as e:raise PrimacyHold('HOLD_INVALID_UNICODE') from e
    return o

def _same_json(left,right):
    if type(left) is not type(right): return False
    if type(left) is dict:
        return left.keys()==right.keys() and all(_same_json(left[k],right[k]) for k in left)
    if type(left) is list:
        return len(left)==len(right) and all(_same_json(a,b) for a,b in zip(left,right))
    if type(left) is Decimal:
        return left==right and (not left.is_zero() or left.is_signed()==right.is_signed())
    return left==right

def _same_row(candidate,row):
    if type(candidate) is not dict: return False
    if _same_json(candidate,row): return True
    if row.get('kind')=='blob': return False
    # Original non-body rows may omit these null placeholders; never overwrite.
    normalized=dict(candidate)
    for k in ('size','sha256'):
        if k in row and row[k] is None: normalized.setdefault(k,None)
    return _same_json(normalized,row)

def verify_original_archive(output_dir,*,expected_offer_sha256,expected_profile_sha256,profile_bytes,current_scope="PUBLIC_SYNTHETIC_LOCAL"):
    # Not suitable for hostile concurrent writers; only one trusted local
    # archive. No private-data fallback. All writes remain with R02 itself.
    ensure(current_scope=="PUBLIC_SYNTHETIC_LOCAL","HOLD_SCOPE_BEFORE_INPUT")
    for s in (expected_offer_sha256,expected_profile_sha256):
        ensure(type(s) is str and HEX64.fullmatch(s) is not None,"HOLD_PIN_SHAPE")
    ensure(type(profile_bytes) is bytes and 0<len(profile_bytes)<=MAX_PROFILE,"HOLD_PROFILE_BYTE_BOUND")
    ensure(hashlib.sha256(profile_bytes).hexdigest()==expected_profile_sha256,"HOLD_EXTERNAL_PROFILE_PIN")
    p=_strict_json(profile_bytes)
    ensure(type(p) is dict and set(p)=={'schema','inputSha256','scopes','occurrenceCount','logicalBytes','rows'}
           and p['schema']=='atlas.shredder.reviewed-roster/v1' and
           p['inputSha256']==expected_offer_sha256,"HOLD_EXTERNAL_PROFILE_SCHEMA")
    rows=p['rows']
    ensure(type(rows) is list and 0<len(rows)<=MAX_ROWS and
           len(rows)==_int_text(p['occurrenceCount']),"HOLD_INDEPENDENT_ROSTER_DENOMINATOR")
    actual_total=0
    for row in rows:
        ensure(type(row) is dict,"HOLD_EXPECTED_ROW")
        n=row.get('size')
        if row.get('kind')=='blob':
            ensure(type(n) is int and 0<=n<=MAX_OBJECT,"HOLD_EXPECTED_OBJECT_FIELD")
            actual_total+=n
        else:
            ensure(n is None and row.get('sha256') is None,"HOLD_EXPECTED_NONBODY_FIELD")
    ensure(type(p['scopes']) is list,"HOLD_SCOPE_NUMBER")
    ensure(actual_total==_int_text(p['logicalBytes']) and actual_total<=MAX_LOGICAL,"HOLD_LOGICAL_BYTES")
    base=Path(output_dir)
    ensure(base.is_dir() and not base.is_symlink(),"HOLD_PUBLICATION_MISSING")
    for name in ('publication.json','source-objects.zip','receipt.json'):
        ensure((base/name).is_file() and not (base/name).is_symlink(),"HOLD_PUBLICATION_FILE_MISSING")
    ensure((base/'publication.json').stat().st_size<=65536 and (base/'receipt.json').stat().st_size<=MAX_PROFILE,
           "HOLD_RECEIPT_WIRE_BOUND")
    rec=_strict_json((base/'publication.json').read_bytes())
    effect=_strict_json((base/'receipt.json').read_bytes())
    ensure(type(rec) is dict and rec.get('schema')=='atlas.local.source-cut-publication/v2' and
           rec.get('inputSha256')==expected_offer_sha256 and
           rec.get('reviewedRosterSha256')==expected_profile_sha256,"HOLD_PUBLICATION_CONTEXT_CHANGED")
    ensure(type(effect) is dict,"HOLD_OLD_RECEIPT_SCHEMA")
    a_sha=_sha_file(base/'source-objects.zip')
    receipt_sha=_sha_file(base/'receipt.json')
    ensure(rec.get('archiveSha256')==a_sha and rec.get('receiptSha256')==receipt_sha and
           effect.get('archive_sha256')==a_sha,"HOLD_LOCAL_DIGEST_ASSOCIATION")
    ensure(_same_json(effect.get('tracked_occurrences'),len(rows)) and
           _same_json(effect.get('logical_bytes'),actual_total) and effect.get('holds')==[],"HOLD_OLD_RECEIPT_COUNTS")
    verified={};member_set=set()
    with zipfile.ZipFile(base/'source-objects.zip') as z:
        names=z.namelist()
        ensure(len(names)==len(set(names)),"HOLD_DUPLICATE_ARCHIVE_MEMBER")
        ensure(len(names)<=MAX_ROWS+2,"HOLD_ARCHIVE_MEMBER_COUNT")
        ensure(all(i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) and
                   (i.external_attr>>16)&0o170000 in (0,0o100000) for i in z.infolist()),
                   "HOLD_ARCHIVE_MEMBER_TYPE")
        ensure('source-occurrences.jsonl' in names and 'source-scopes.json' in names,"HOLD_ARCHIVE_REQUIRED_MEMBERS")
        info=z.getinfo('source-occurrences.jsonl')
        ensure(info.file_size<=MAX_PROFILE,"HOLD_SOURCE_WIRE_BOUND")
        with z.open(info) as wire:
            for row in rows:
                ensure(type(row) is dict,"HOLD_EXPECTED_ROW")
                b=wire.readline(16385)
                ensure(b.endswith(b'\n') and len(b)<=16384,"HOLD_MISSING_OR_OVERSIZED_ORIGINAL_ROW")
                candidate=_strict_json(b)
                # Retain every type/field, including separate occurrences over
                # the same physical body. Only exact externally expected row passes.
                ensure(_same_row(candidate,row),
                       "HOLD_INDEPENDENT_ORDERED_ROW_MISMATCH")
                if row.get('kind')=='blob':
                    h=row.get('sha256');n=row.get('size')
                    ensure(type(h) is str and HEX64.fullmatch(h) is not None and type(n) is int and
                           0<=n<=MAX_OBJECT,"HOLD_EXPECTED_OBJECT_FIELD")
                    if h in verified:
                        ensure(verified[h]==n,"HOLD_SHARED_OBJECT_SIZE_CHANGED")
                    else:verified[h]=n
            ensure(wire.read(1)==b'',"HOLD_EXTRA_ORIGINAL_ROW")
        ensure(z.getinfo('source-scopes.json').file_size<=4*1024*1024,"HOLD_SCOPES_BYTE_BOUND")
        scopes=_strict_json(z.read('source-scopes.json'))
        ensure(type(scopes) is list and len(scopes)==len(p['scopes']),"HOLD_SCOPE_NUMBER")
        ensure(type(effect.get('verified_scopes')) is list and _same_json(scopes,effect['verified_scopes']),"HOLD_SCOPE_RECEIPT_MISMATCH")
        for j,s in enumerate(scopes):
            ensure(type(s) is dict and all(k in s for k in ('id','commit','tree')),
                   "HOLD_SCOPE_ORIGINAL_ROOT_MISMATCH")
            ensure(_same_json({k:s[k] for k in ('id','commit','tree')},p['scopes'][j]),"HOLD_SCOPE_ORIGINAL_ROOT_MISMATCH")
        expected_names={f'objects/{h}' for h in verified}|{'source-occurrences.jsonl','source-scopes.json'}
        ensure(set(names)==expected_names,"HOLD_COMPLETE_ARCHIVE_ROSTER")
        object_bytes=0
        for h,n in verified.items():
            info=z.getinfo('objects/'+h)
            ensure(info.file_size==n,"HOLD_OBJECT_LENGTH")
            with z.open(info) as stream:
                digest=hashlib.sha256()
                length=0
                while True:
                    block=stream.read(65536)
                    if not block:break
                    length+=len(block)
                    ensure(length<=MAX_OBJECT,"HOLD_OBJECT_OVERFLOW")
                    digest.update(block)
                ensure(length==n and digest.hexdigest()==h,"HOLD_ORIGINAL_OBJECT_BYTES")
                object_bytes+=length
    return {'schema':'atlas.shredder.original-readback-qualification/v1',
            'status':'LOCAL_ORIGINAL_BYTES_RECHECKED','sourceOccurrences':len(rows),
            'uniqueObjects':len(verified),'uniqueObjectBytes':object_bytes,
            'originalArchiveSha256':a_sha,'originalReceiptSha256':receipt_sha,
            'reviewProfileSha256':expected_profile_sha256,
            'hostAuthorized':False,'nativeCompilerVerified':False,
            'originalGoldenTraceReturn':'UNKNOWN','materialLicenses':'UNKNOWN',
            'verifiedAgainstIndependentCallerSuppliedProfile':True}
