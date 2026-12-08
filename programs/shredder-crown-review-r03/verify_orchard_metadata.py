"""Offline review guard for Apple ABCDE v1 metadata; never opens donor bodies.
No authority, rights, execution, or source-body certification is inferred.
"""
import gzip, hashlib, io, json, math, os, re, stat, sys, zlib
from pathlib import Path
from contextlib import ExitStack
from decimal import Decimal


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def hex_id(v, n):
    return isinstance(v, str) and len(v) == n and re.fullmatch(r'[0-9a-f]+', v) is not None


# Structural depth is independent of Git path depth and metadata byte caps.
# This is a provisional review limit, not a runtime resource reservation.
MAX_JSON_DEPTH = 64
# Provisional decimal integer token limit, independent of the CPython setting.
MAX_JSON_INTEGER_DIGITS = 640


def check_json_depth(raw):
    depth = 0
    in_string = False
    escaped_at = -1
    for match in re.finditer(r'["\\{}\[\]]', raw):
        token = match.group()
        if in_string:
            if match.start() == escaped_at:
                continue
            if token == '\\':
                escaped_at = match.start() + 1
            elif token == '"':
                in_string = False
        elif token == '"':
            in_string = True
        elif token in '[{':
            depth += 1
            need(depth <= MAX_JSON_DEPTH, 'JSON_DEPTH_LIMIT')
        elif token in ']}':
            depth = max(0, depth - 1)


def decode_metadata(raw, encoding, errors='strict'):
    # Keep the existing ingress encodings and scalar policy. Normalize only
    # byte-decoding failures; do not reinterpret or repair acquired bytes.
    try:
        return raw.decode(encoding, errors)
    except UnicodeDecodeError as exc:
        raise ValueError('JSON_ENCODING_HOLD') from exc


def strict_loads(raw):
    # Match json.loads byte/BOM decoding before inspecting structure.
    if isinstance(raw, (bytes, bytearray)):
        raw = decode_metadata(raw, json.detect_encoding(raw), 'surrogatepass')
    check_json_depth(raw)

    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError('NONFINITE_JSON_CONSTANT')

    def bounded_int(token):
        digits = len(token) - int(token.startswith("-"))
        need(digits <= MAX_JSON_INTEGER_DIGITS, "JSON_INTEGER_DIGITS_HOLD")
        return int(token)

    def finite_float(token):
        value = float(token)
        # A zero mantissa is legitimate, including signed zero; a nonzero
        # mantissa must not silently disappear through binary64 underflow.
        mantissa = re.split('[eE]', token, maxsplit=1)[0]
        need(math.isfinite(value) and (value != 0 or not re.search('[1-9]', mantissa)),
             'UNREPRESENTABLE_JSON_FLOAT')
        # Receipt bytes are reconstructed using json.dumps. Refuse a decimal
        # that would change numerical value when that float is serialized.
        # The zero-mantissa guard above already preserves zero and its sign.
        if value != 0:
            need(Decimal(token) == Decimal(repr(value)), 'JSON_FLOAT_ROUNDTRIP_HOLD')
        return value

    def scalar_strings(value):
        # JSON escape pairs decode to a scalar; lone surrogates do not.
        # Reject non-interoperable strings, including object keys, without
        # normalizing valid Unicode or modifying the acquired source bytes.
        if isinstance(value, str):
            need(re.search(r'[\ud800-\udfff]', value) is None, 'JSON_UNICODE_SCALAR_HOLD')
        elif isinstance(value, list):
            for item in value:
                scalar_strings(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                scalar_strings(key)
                scalar_strings(item)

    try:
        result = json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid_constant,
                            parse_float=finite_float, parse_int=bounded_int)
        scalar_strings(result)
        return result
    except json.JSONDecodeError as exc:
        raise ValueError('JSON_SYNTAX_HOLD') from exc
    except RecursionError as exc:
        # A caller may lower its interpreter recursion budget. Fail closed.
        raise ValueError('JSON_DEPTH_LIMIT') from exc


# Review-only limits, not an authenticated resource reservation.  Count
# decoded JSONL bytes, not the donor sizes declared inside ledger rows.
MAX_LEDGER_DECODED_BYTES = 256 * 1024 * 1024
MAX_LEDGER_ROW_BYTES = 1024 * 1024


MAX_LEDGER_COMPRESSED_BYTES = 64 * 1024 * 1024


# Local, fail-closed logical admission accounting; no host reservation or RAM claim.
class ReviewBudget:
    def __init__(self, wire_limit, decoded_limit):
        need(type(wire_limit) is int and wire_limit >= 0 and
             type(decoded_limit) is int and decoded_limit >= 0, 'AGGREGATE_CONFIG')
        self.wire_limit, self.decoded_limit = wire_limit, decoded_limit
        self.wire_bytes = self.decoded_bytes = 0

    def remaining(self, kind):
        return getattr(self, kind + '_limit') - getattr(self, kind + '_bytes')

    def admit(self, kind, amount):
        need(type(amount) is int and 0 <= amount <= self.remaining(kind),
             'AGGREGATE_' + kind.upper() + '_LIMIT')
        setattr(self, kind + '_bytes', getattr(self, kind + '_bytes') + amount)


def open_snapshot_fd(path, *, dir_fd=None, directory_only=False):
    # Walk from a pinned root/cwd descriptor; never follow a component symlink.
    path = Path(path)
    parts = path.parts[1:] if path.anchor else path.parts
    need((parts or directory_only) and '..' not in parts and
         (dir_fd is None or not path.anchor), 'REGULAR_FILE_PATH_HOLD')
    if not all(hasattr(os, f) for f in ('O_NOFOLLOW', 'O_NONBLOCK', 'O_CLOEXEC', 'O_DIRECTORY')) or os.open not in os.supports_dir_fd:
        raise ValueError('REGULAR_FILE_PLATFORM_HOLD')
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    directory = (os.dup(dir_fd) if dir_fd is not None else
                 os.open(path.anchor or '.', flags | os.O_DIRECTORY))
    try:
        for component in (parts if directory_only else parts[:-1]):
            child = os.open(component, flags | os.O_DIRECTORY, dir_fd=directory)
            os.close(directory)
            directory = child
        if directory_only:
            return os.dup(directory)
        return os.open(parts[-1], flags, dir_fd=directory)
    finally:
        os.close(directory)


def regular_snapshot(path, limit, reason, budget=None, *, dir_fd=None):
    # Reject symlinks throughout this acquisition and nonregular final files.
    # Concurrent writers and authenticated root selection remain outside scope.
    cap = limit if budget is None else min(limit, budget.remaining('wire'))
    try:
        fd = open_snapshot_fd(path, dir_fd=dir_fd)
    except OSError as exc:
        raise ValueError('REGULAR_FILE_OPEN_HOLD') from exc
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode), 'REGULAR_FILE_REQUIRED')
        need(before.st_nlink == 1, 'REGULAR_FILE_LINK_HOLD')
        # No body read on already-known oversize; sentinel catches growth.
        if budget is not None:
            need(before.st_size <= budget.remaining('wire'), 'AGGREGATE_WIRE_LIMIT')
        need(before.st_size <= limit, reason)
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(cap + 1)
        after = os.fstat(fd)
        need(after.st_nlink == 1, 'REGULAR_FILE_LINK_HOLD')
        if budget is not None:
            need(len(raw) <= budget.remaining('wire'), 'AGGREGATE_WIRE_LIMIT')
        need(len(raw) <= limit, reason)
        need(len(raw) == before.st_size == after.st_size and
             before.st_mtime_ns == after.st_mtime_ns and before.st_ctime_ns == after.st_ctime_ns,
             'REGULAR_FILE_CHANGED')
        if budget is not None:
            budget.admit('wire', len(raw))
        return raw
    finally:
        os.close(fd)


def read_ledger_snapshot(path, *, compressed_limit=MAX_LEDGER_COMPRESSED_BYTES, budget=None, dir_fd=None):
    need(type(compressed_limit) is int and compressed_limit >= 0, 'LEDGER_LIMIT_CONFIG')
    return regular_snapshot(path, compressed_limit, 'LEDGER_COMPRESSED_LIMIT', budget, dir_fd=dir_fd)


def iter_ledger_rows(compressed, *, decoded_limit=MAX_LEDGER_DECODED_BYTES,
                     row_limit=MAX_LEDGER_ROW_BYTES, budget=None):
    need(type(decoded_limit) is int and decoded_limit >= 0 and
         type(row_limit) is int and row_limit > 0, 'LEDGER_LIMIT_CONFIG')
    remaining = decoded_limit
    need(compressed.startswith(b'\x1f\x8b'), 'LEDGER_GZIP_HOLD')
    try:
        with gzip.open(io.BytesIO(compressed), 'rb') as stream:
            while True:
                # One sentinel byte distinguishes exact exhaustion from overflow.
                raw = stream.readline(min(remaining, row_limit,
                                          budget.remaining('decoded') if budget is not None else remaining) + 1)
                if not raw:
                    break
                need(len(raw) <= remaining, 'LEDGER_DECODED_LIMIT')
                need(len(raw) <= row_limit, 'LEDGER_ROW_LIMIT')
                if budget is not None:
                    budget.admit('decoded', len(raw))
                remaining -= len(raw)
                yield strict_loads(decode_metadata(raw, 'ascii'))
    except (gzip.BadGzipFile, EOFError, zlib.error) as exc:
        raise ValueError('LEDGER_GZIP_HOLD') from exc


def root_and_counts(rows):
    root = {}
    counts = dict(tracked_blobs=0, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=0)
    for row in rows:
        need(type(row) is list and len(row) == 6, 'ROW')
        path, mode, oid, digest, size, state = row
        need(isinstance(path, str) and len(path) % 2 == 0 and hex_id(path, len(path)), 'PATH_HEX')
        parts = bytes.fromhex(path).split(b'/')
        need(all(p not in (b'', b'.', b'..') and b'\0' not in p for p in parts), 'PATH')
        need(hex_id(oid, 40) and type(size) is int and size >= 0, 'OBJECT')
        if mode == '160000':
            need(state == 'GITLINK_HOLD' and digest is None and size == 0, 'GITLINK')
            counts['gitlink_holds'] += 1
        else:
            need(mode in ('100644', '100755', '120000') and hex_id(digest, 64), 'BLOB')
            need(state in ('TRACKED_BLOB', 'LFS_POINTER_HOLD'), 'STATE')
            counts['tracked_blobs'] += 1
            counts['expanded_bytes'] += size
            counts['lfs_pointer_holds'] += int(state == 'LFS_POINTER_HOLD')
        d = root
        for p in parts[:-1]:
            d = d.setdefault(p, {})
            need(type(d) is dict, 'COLLISION')
        need(parts[-1] not in d, 'DUPLICATE')
        d[parts[-1]] = (mode, oid)

    def entries(d):
        return iter(sorted(d.items(), key=lambda item: item[0] + (b'/' if type(item[1]) is dict else b'')))

    def append_entry(body, name, mode, oid):
        body.extend(mode.encode() + b' ' + name + b'\0' + bytes.fromhex(oid))

    # Postorder tree hashing with explicit frames: a metadata path may have
    # more components than the interpreter's recursion limit. Each completed
    # child is appended in its original Git byte-sort position.
    stack = [(entries(root), bytearray(), None)]
    while stack:
        remaining, body, parent_name = stack[-1]
        entry = next(remaining, None)
        if entry is None:
            oid = hashlib.sha1(b'tree ' + str(len(body)).encode() + b'\0' + body).hexdigest()
            stack.pop()
            if not stack:
                return oid, counts
            append_entry(stack[-1][1], parent_name, '40000', oid)
        else:
            name, value = entry
            if type(value) is dict:
                stack.append((entries(value), bytearray(), name))
            else:
                append_entry(body, name, *value)


# Provisional wire caps for review metadata, not measured production budgets.
MAX_ROSTER_BYTES = 4 * 1024 * 1024
MAX_RUN_BYTES = 16 * 1024 * 1024


def read_metadata_snapshot(path, *, limit, reason, budget=None, dir_fd=None):
    need(type(limit) is int and limit >= 0, 'METADATA_LIMIT_CONFIG')
    return regular_snapshot(path, limit, reason, budget, dir_fd=dir_fd)


# Caller-selected pins are evidence of byte identity only; they do not prove
# who selected them or authorize a release. None retains historical review.
def validate_manifest_pins(manifest_pins):
    if manifest_pins is None:
        return None
    need(type(manifest_pins) is tuple and len(manifest_pins) == 2 and
         all(hex_id(pin, 64) for pin in manifest_pins), 'MANIFEST_PIN_CONFIG')
    return manifest_pins


def check_manifest_pin(raw, pin, reason):
    if pin is not None:
        need(hashlib.sha256(raw).hexdigest() == pin, reason)


def verify(base, *, budget=None, manifest_pins=None, evidence_report=False):
    need(type(evidence_report) is bool, 'EVIDENCE_REPORT_CONFIG')
    manifest_pins = validate_manifest_pins(manifest_pins)
    # Pin the selected root and the three metadata directories before any body
    # read. Renaming/replacing their names cannot redirect subsequent reads.
    # This is local directory identity, not authenticated ownership or a
    # transaction against concurrent file replacement within those directories.
    with ExitStack() as stack:
        def pin(path, parent=None):
            try:
                fd = open_snapshot_fd(path, dir_fd=parent, directory_only=True)
            except OSError as exc:
                raise ValueError('REGULAR_FILE_OPEN_HOLD') from exc
            stack.callback(os.close, fd)
            return fd
        root = pin(base)
        roster = pin('r01', root)
        work = pin('work', root)
        pins = pin('pins', work)
        return _verify_pinned(roster, work, pins, budget=budget, manifest_pins=manifest_pins,
                              evidence_report=evidence_report)


def parse_roster_jsonl(raw):
    # JSON Lines is LF-framed (CRLF is valid JSON whitespace). Unicode
    # separators inside JSON strings are data, not record boundaries.
    lines = decode_metadata(raw, 'utf-8').split('\n')
    if lines[-1] == '':
        lines.pop()
    return [strict_loads(line) for line in lines]


def validate_run(run, names):
    need(type(run) is dict, 'RUN_SHAPE')
    rows = run.get('results')
    need(type(rows) is list and len(rows) == len(names) == 509, 'RUN_SCOPE')
    seen = set()
    count_keys = ('tracked_blobs', 'gitlink_holds', 'lfs_pointer_holds', 'expanded_bytes')
    allowed = set(names)
    declared = dict.fromkeys(count_keys, 0)
    for r in rows:
        need(type(r) is dict and type(r.get('repo')) is str, 'RUN_ROW_SHAPE')
        name = r['repo']
        need(name in allowed and name not in seen, 'RUN_SCOPE')
        seen.add(name)
        need(r.get('status') == 'TRACKED_TREE_VERIFIED' and hex_id(r.get('commit'), 40), 'RECEIPT')
        need(hex_id(r.get('tree'), 40) and hex_id(r.get('ledger_sha256'), 64), 'RUN_PIN')
        for k in count_keys:
            v = r.get(k)
            need(type(v) is int and v >= 0, 'COUNT')
            declared[k] += v
    for k, v in declared.items():
        need(type(run.get(k)) is int and run[k] == v, 'TOTAL')
    need(run.get('release_eligible') is False and all(type(run.get(k)) is int and run[k] == 0 for k in ('donor_executions', 'canonical_writes')), 'AUTHORITY')
    return rows


def _verify_pinned(roster_fd, work_fd, pins_fd, *, budget=None, manifest_pins=None,
                   evidence_report=False):
    roster_pin, run_pin = manifest_pins if manifest_pins is not None else (None, None)
    # Candidate requires explicit finite budget for full review. Defaults are
    # calibrated only for the retained 509-root Apple roster, not global policy.
    if budget is None:
        budget = ReviewBudget(64 * 1024 * 1024, 256 * 1024 * 1024)
    roster_raw = read_metadata_snapshot(Path('apple-distributions-roster.jsonl'),
                                        limit=MAX_ROSTER_BYTES, reason='ROSTER_BYTES_LIMIT', budget=budget, dir_fd=roster_fd)
    check_manifest_pin(roster_raw, roster_pin, 'ROSTER_SELECTION_PIN')
    roster = parse_roster_jsonl(roster_raw)
    names = []
    ids = set()
    for r in roster:
        need(type(r) is dict and type(r.get('repo')) is str, 'ROSTER_SHAPE')
        repo_id = r.get('id')
        if type(repo_id) is int and repo_id > 0:
            repo_id = str(repo_id)
        need(type(repo_id) is str and re.fullmatch(r'[1-9][0-9]*', repo_id) is not None, 'ROSTER_ID')
        m = re.fullmatch(r'apple-oss-distributions/([A-Za-z0-9_][A-Za-z0-9_.-]*)', r['repo'])
        need(m is not None and r.get('visibility') == 'public' and repo_id not in ids, 'ROSTER')
        names.append(m[1]); ids.add(repo_id)
    need(len(names) == len(set(n.casefold() for n in names)) == 509, 'ROSTER_COUNT')
    run_raw = read_metadata_snapshot(Path('run.json'), limit=MAX_RUN_BYTES,
                                     reason='RUN_BYTES_LIMIT', budget=budget, dir_fd=work_fd)
    check_manifest_pin(run_raw, run_pin, 'RUN_SELECTION_PIN')
    run = strict_loads(run_raw)
    rows = validate_run(run, names)
    totals = dict(tracked_blobs=0, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=0)
    for r in rows:
        name = r['repo']; p = Path(f'{name}.paths.gz')
        need(r['status'] == 'TRACKED_TREE_VERIFIED' and hex_id(r['commit'], 40), 'RECEIPT')
        expected = json.dumps(r, sort_keys=True, separators=(',', ':')).encode()+b'\n'
        actual = read_metadata_snapshot(Path(f'{name}.json'), limit=len(expected),
                                        reason='RECEIPT_BYTES', budget=budget, dir_fd=pins_fd)
        need(actual == expected, 'RECEIPT_BYTES')
        # Decode the same immutable compressed bytes that were hashed.
        compressed = read_ledger_snapshot(p, budget=budget, dir_fd=pins_fd)
        need(hashlib.sha256(compressed).hexdigest() == r['ledger_sha256'], 'LEDGER_PIN')
        root, counts = root_and_counts(iter_ledger_rows(compressed, budget=budget))
        need(root == r['tree'], 'TREE_ROOT')
        for k, v in counts.items():
            need(type(r[k]) is int and v == r[k], 'COUNT')
            totals[k] += v
    for k, v in totals.items():
        need(type(run[k]) is int and v == run[k], 'TOTAL')
    need(run['release_eligible'] is False and all(type(run[k]) is int and run[k] == 0 for k in ('donor_executions', 'canonical_writes')), 'AUTHORITY')
    report = dict(metadata_roots=509, **totals, body_replay=False, release_eligible=False)
    if evidence_report:
        # Hash the same immutable bytes already verified, never reopen paths.
        # A portable report distinguishes selected bytes from historical review.
        report['manifest_evidence'] = dict(
            schema='atlas.orchard.metadata-evidence/v1',
            roster_sha256=hashlib.sha256(roster_raw).hexdigest(),
            run_sha256=hashlib.sha256(run_raw).hexdigest(),
            selection='CALLER_PINS_MATCHED' if manifest_pins is not None else 'UNANCHORED',
            owner_authenticated=False, freshness_verified=False, attempt_authenticated=False)
    return report


def self_test():
    # Twelve distinct fixtures x twelve invalid modifications. No donor code.
    for i in range(12):
        good = [f'{i+1:02x}61', '100644', 'a'*40, 'b'*64, i, 'TRACKED_BLOB']
        root_and_counts([good])
        bad = []
        for j, v in [(0,''),(0,'2e2e'),(0,'610062'),(0,'61/62'),(1,'100600'),(2,'z'*40),(3,None),(4,True),(4,-1),(5,'AUTHORIZED'),(1,'160000')]:
            x = good.copy(); x[j] = v; bad.append([x])
        bad.append([good, good])
        for x in bad:
            try:
                root_and_counts(x)
            except ValueError:
                continue
            raise RuntimeError('invalid metadata accepted')
    return 144


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('base', type=Path)
    parser.add_argument('--manifest-pins', nargs=2, action='append',
                        metavar=('ROSTER_SHA256', 'RUN_SHA256'),
                        help='independently selected byte identities; not authorization')
    parser.add_argument('--evidence-report', action='store_true',
                        help='include acquired manifest digests and explicit selection status')
    args = parser.parse_args(argv)
    if args.manifest_pins is not None and len(args.manifest_pins) != 1:
        parser.error('MANIFEST_PIN_CONFIG: supply the pair exactly once')
    pins = None if args.manifest_pins is None else tuple(args.manifest_pins[0])
    try:
        pins = validate_manifest_pins(pins)
    except ValueError as exc:
        parser.error(str(exc))
    try:
        options = {'evidence_report': True} if args.evidence_report else {}
        report = dict(negative_controls=self_test(), **verify(args.base, manifest_pins=pins, **options))
    except ValueError as exc:
        parser.exit(1, f'verification HOLD: {exc}\n')
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
