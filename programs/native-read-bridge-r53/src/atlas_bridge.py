"""Atlas R53 — LOCAL/SYNTHETIC, read-only boundary qualifier.

This is an *adjunct* for the incumbent Ariadne v0.7, M119, H06 and
habitatAction owner. It never authenticates, issues grants, imports private
content, launches a handler, emits a GoldenTrace receipt, or changes a project.
A positive fixture is LOCAL_SOURCE_QUALIFIED_ONLY, not host eligibility.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict, fields
from hashlib import sha256
from typing import Callable, Any
import json
import math
import re

ARIADNE_SHA = '07533cf7a6b6f567259962bf73efee9b22b47cbacb429499787800e07864e5a6'
COORD = re.compile(r'^H(0[1-9]|1[0-2])\.S(0[1-9]|1[0-2])\.N(0[1-9]|1[0-2])$')
SHA64 = re.compile(r'^[a-f0-9]{64}$')
WORK = 'WORK'
MAX_BYTES = 65536
MAX_DEPTH = 32
READ = 'READ'
HOLD = 'HOLD_UNVERIFIED'


def held(reason: str) -> dict:
    # No source identifiers, existence hints, byte counts or private hashes leak.
    return {'schema': 'atlas.native-read-bridge/local-r53', 'status': HOLD,
            'reason': reason, 'authority': 'NONE', 'effect': 'NONE',
            'host_authenticated': False}


def _pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError('duplicate decoded key')
        out[key] = value
    return out


def _nonfinite(x):
    raise ValueError('nonfinite')


def _inspect(obj: Any, depth: int = 0) -> None:
    if depth > MAX_DEPTH:
        raise ValueError('depth')
    if isinstance(obj, str):
        if any(0xd800 <= ord(c) <= 0xdfff for c in obj):
            raise ValueError('unpaired surrogate')
    elif type(obj) is dict:
        for k, v in obj.items():
            _inspect(k, depth + 1)
            _inspect(v, depth + 1)
    elif type(obj) is list:
        for v in obj:
            _inspect(v, depth + 1)
    elif type(obj) is float:
        if not math.isfinite(obj):
            raise ValueError('nonfinite float')
    elif obj is None or type(obj) in (bool, int):
        pass
    else:
        raise ValueError('non-JSON type')


def strict_source(raw: bytes, *, expected_digest: str, max_bytes: int = MAX_BYTES) -> dict:
    """Return inert parsed data only after bounded original-byte validation.

    Caller must preflight mode/rights *before* calling this function. It never
    computes authority or infers that supplied original bytes are authentic.
    """
    if type(raw) is not bytes or type(max_bytes) is not int or not 0 < max_bytes <= MAX_BYTES:
        raise ValueError('byte contract')
    if not 0 < len(raw) <= max_bytes or not SHA64.fullmatch(expected_digest):
        raise ValueError('byte budget or expected pin')
    if sha256(raw).hexdigest() != expected_digest:
        raise ValueError('source bytes differ')
    try:
        parsed = json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=_pairs,
                            parse_constant=_nonfinite)
        _inspect(parsed)
        if type(parsed) is not dict:
            raise ValueError('object required')
    except (UnicodeError, RecursionError, OverflowError, ValueError, TypeError) as exc:
        raise ValueError('strict source decoding') from exc
    return parsed


@dataclass(frozen=True)
class Selection:
    """Independent caller-retained intent; never inferred from retrieved data."""
    project_revision: str
    registry_sha256: str
    source_id: str
    source_sha256: str
    coordinate: str
    operation_id: str
    catalog_sha256: str
    recipient: str
    destination: str
    item_revision: str
    purpose: str
    rights_epoch: int
    attempt_id: str
    effect_class: str = READ


@dataclass(frozen=True)
class GrantObservation:
    """Only a synthetic placeholder until bound to authentic current M119."""
    selection: Selection
    allowed: bool
    stage: str
    observation_id: str
    current_epoch: int


def _selection_valid(x: Selection) -> bool:
    if type(x) is not Selection or x.registry_sha256 != ARIADNE_SHA or not COORD.fullmatch(x.coordinate):
        return False
    values = asdict(x)
    if any(type(values[k]) is not str or not values[k] for k in (
        'project_revision','source_id','operation_id','recipient','destination',
        'item_revision','purpose','attempt_id','effect_class')):
        return False
    if x.effect_class != READ or type(x.rights_epoch) is not int or x.rights_epoch < 0:
        return False
    return bool(SHA64.fullmatch(x.source_sha256) and SHA64.fullmatch(x.catalog_sha256))


def _same_expected(intent: Selection, expected: Selection) -> bool:
    # Independent immutable caller intent defeats coordinated re-pinning of
    # source, grant and receipt to some other valid original subject.
    return type(expected) is Selection and intent == expected


def _observed(grant: GrantObservation | None, expected: Selection, stage: str) -> bool:
    return (type(grant) is GrantObservation and grant.allowed is True and
            grant.stage == stage and grant.selection == expected and
            type(grant.current_epoch) is int and grant.current_epoch == expected.rights_epoch and
            type(grant.observation_id) is str and bool(grant.observation_id))


def qualify_read(*, mode: str, intent: Selection, independently_expected: Selection,
                 grant_observer: Callable[[str], GrantObservation | None] | None,
                 source_reader: Callable[[], bytes] | None,
                 require_host: bool = True) -> dict:
    """Scope+selection checks first; no actual handler or new M119 authority.

    require_host=True is the only production-facing mode and always HOLDS here
    because the current authenticated issuer callback/receipt is not bound.
    The synthetic demonstration mode only performs source checks and can never
    return authorized, dispatched, committed, or delivered statuses.
    """
    if mode != WORK:
        return held('PROTECTED_SCOPE')
    if not _selection_valid(intent) or not _same_expected(intent, independently_expected):
        return held('INDEPENDENT_INTENT_MISMATCH')
    if not callable(grant_observer) or not callable(source_reader):
        return held('HOST_M119_OR_SOURCE_UNBOUND')
    if require_host:
        # Don't inspect even public source until an actual trusted issuer is bound.
        return held('HOST_M119_UNBOUND')
    try:
        before = grant_observer('READ')
        if not _observed(before, independently_expected, 'READ'):
            return held('READ_UNAUTHORIZED')
        raw = source_reader()
        obj = strict_source(raw, expected_digest=intent.source_sha256)
        if obj.get('coordinate') != intent.coordinate or obj.get('source_id') != intent.source_id:
            return held('SOURCE_RECORD_MISMATCH')
        before_use = grant_observer('USE')
        if not _observed(before_use, independently_expected, 'USE'):
            return held('USE_REVOKED')
        final = grant_observer('RETURN')
        if not _observed(final, independently_expected, 'RETURN'):
            return held('RETURN_REVOKED')
    except Exception:
        # Local fixture callback failures cannot leak a stack/byte existence hint.
        return held('INPUT_OR_CALLBACK_UNVERIFIED')
    return {'schema': 'atlas.native-read-bridge/local-r53',
            'status': 'LOCAL_SOURCE_QUALIFIED_ONLY',
            'coordinate': intent.coordinate, 'source_id': intent.source_id,
            'source_sha256': intent.source_sha256,
            'source_bytes': len(raw), 'registry_sha256': ARIADNE_SHA,
            'rights_stages_checked': ['READ','USE','RETURN'],
            'authority': 'NONE', 'effect': 'NONE',
            'host_authenticated': False, 'goldentrace_issued': False,
            'native_georust_executed': False, 'neural_vector_queried': False}


def original_return_review(*, mode: str, expected: Selection,
                           original: dict | None, readback: dict | None,
                           final_grant: GrantObservation | None) -> dict:
    """Local receipt *association*, never an authentic original RETURN."""
    if mode != WORK:
        return held('PROTECTED_SCOPE')
    if not _selection_valid(expected) or not _observed(final_grant, expected, 'RETURN'):
        return held('RETURN_RIGHTS_UNBOUND')
    if type(original) is not dict or type(readback) is not dict:
        return held('ORIGINAL_RECEIPT_MISSING')
    required = ('operation_id','attempt_id','project_revision','source_id',
                'item_revision','recipient','destination','rights_epoch',
                'original_bytes_sha256','effect_status','writer_epoch')
    if any(key not in original or original[key] != readback.get(key) for key in required):
        return held('ORIGINAL_READBACK_MISMATCH')
    for k in required:
        if hasattr(expected, k) and original[k] != getattr(expected, k):
            return held('INDEPENDENT_RECEIPT_CONTEXT')
    if original.get('effect_status') == 'UNKNOWN':
        return held('ORIGINAL_EFFECT_UNKNOWN_NO_RETRY')
    if original.get('effect_status') not in ('COMMITTED_READ', 'READ_ONLY'):
        return held('ORIGINAL_EFFECT_INCOMPATIBLE')
    if original.get('receipt_kind') != 'ORIGINAL_OPERATION' or readback.get('receipt_kind') != 'ORIGINAL_READBACK':
        return held('WRONG_RECEIPT_KIND')
    if not SHA64.fullmatch(str(original.get('original_bytes_sha256', ''))):
        return held('ORIGINAL_BYTES_PIN_MISSING')
    return {'schema': 'atlas.native-read-bridge/local-r53',
            'status': 'LOCAL_ORIGINAL_ASSOCIATION_ONLY',
            'authority': 'NONE', 'effect': 'NONE',
            'original_operation_count_claimed': 0,
            'real_delivery_verified': False,
            'host_authenticated': False, 'receipt_issuer_attested': False}


def main() -> None:
    print(json.dumps({'status': 'HOST_M119_UNBOUND', 'project': 'atlas-work-union',
        'registry_sha256': ARIADNE_SHA, 'effect': 'NONE',
        'reason': 'run synthetic tests; real owner callback still missing'}, sort_keys=True))

if __name__ == '__main__':
    main()
