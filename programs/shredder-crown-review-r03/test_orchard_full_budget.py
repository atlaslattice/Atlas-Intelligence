"""Full 509-root logical-budget boundary regression; synthetic metadata only."""
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import verify_orchard_metadata as guard


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode() + b'\n'


def fixture(base, variant):
    (base / 'r01').mkdir()
    pins = base / 'work/pins'
    pins.mkdir(parents=True)
    roster, receipts = [], []
    decoded = 0
    last_wire = last_decoded = first_wire = first_receipt = 0
    totals = dict(tracked_blobs=1018, gitlink_holds=509,
                  lfs_pointer_holds=509, expanded_bytes=0)
    for i in range(509):
        name = f'fixture-{variant}-{i}'
        roster.append(encode(dict(repo='apple-oss-distributions/' + name,
                                  visibility='public', id=i+1)))
        a = f'a-{variant}-{i}'.encode()
        b = b'b'
        c = b'c'
        oid = hashlib.sha1(a).hexdigest()
        rows = [[a.hex(), '100644', oid, 'b'*64, variant+i, 'TRACKED_BLOB'],
                [b.hex(), '100755', 'c'*40, 'd'*64, variant, 'LFS_POINTER_HOLD'],
                [c.hex(), '160000', 'e'*40, None, 0, 'GITLINK_HOLD']]
        # Flat-tree oracle independent of the verifier's tree builder.
        body = (b'100644 ' + a + b'\0' + bytes.fromhex(oid) +
                b'100755 b\0' + bytes.fromhex('c'*40) +
                b'160000 c\0' + bytes.fromhex('e'*40))
        tree = hashlib.sha1(b'tree ' + str(len(body)).encode() + b'\0' + body).hexdigest()
        raw = b''.join(map(encode, rows))
        wire = gzip.compress(raw, mtime=0)
        receipt = dict(repo=name, status='TRACKED_TREE_VERIFIED', commit='f'*40,
                       ledger_sha256=hashlib.sha256(wire).hexdigest(), tree=tree,
                       tracked_blobs=2, gitlink_holds=1, lfs_pointer_holds=1,
                       expanded_bytes=2*variant+i)
        receipts.append(receipt)
        receipt_raw = encode(receipt)
        (pins / f'{name}.json').write_bytes(receipt_raw)
        (pins / f'{name}.paths.gz').write_bytes(wire)
        totals['expanded_bytes'] += 2*variant+i
        decoded += len(raw)
        if i == 0:
            first_wire, first_receipt = len(wire), len(receipt_raw)
        last_wire, last_decoded = len(wire), len(encode(rows[-1]))
        last_ledger_decoded = len(raw)
    roster_raw = b''.join(roster)
    run_raw = encode(dict(results=receipts, **totals, release_eligible=False,
                          donor_executions=0, canonical_writes=0))
    (base / 'r01/apple-distributions-roster.jsonl').write_bytes(roster_raw)
    (base / 'work/run.json').write_bytes(run_raw)
    # Independent filesystem-size oracle; fixture contains only metadata files.
    wire_total = sum(p.stat().st_size for p in base.rglob('*') if p.is_file())
    first_prefix = len(roster_raw) + len(run_raw) + first_receipt + first_wire
    report = dict(metadata_roots=509, **totals, body_replay=False, release_eligible=False)
    return wire_total, decoded, last_wire, last_decoded, last_ledger_decoded, first_prefix, report


class FullBudgetTests(unittest.TestCase):
    def test_144_full_scope_boundary_cases(self):
        for variant in range(1, 13):
            with tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                w, d, lw, ld, lall, fp, expected = fixture(base, variant)
                # Each tuple: label, wire cap, decoded cap, initial charges,
                # expected error (None for success), final admitted counters.
                cases = [
                    ('exact', w, d, 0, 0, None, w, d),
                    ('wire-plus-one', w+1, d, 0, 0, None, w, d),
                    ('decoded-plus-one', w, d+1, 0, 0, None, w, d),
                    ('both-plus-one', w+1, d+1, 0, 0, None, w, d),
                    ('wire-minus-one', w-1, d, 0, 0, 'AGGREGATE_WIRE_LIMIT', w-lw, d-lall),
                    ('decoded-minus-one', w, d-1, 0, 0, 'AGGREGATE_DECODED_LIMIT', w, d-ld),
                    ('both-minus-one', w-1, d-1, 0, 0, 'AGGREGATE_WIRE_LIMIT', w-lw, d-lall),
                    ('zero-wire', 0, d, 0, 0, 'AGGREGATE_WIRE_LIMIT', 0, 0),
                    ('zero-decoded', w, 0, 0, 0, 'AGGREGATE_DECODED_LIMIT', fp, 0),
                    ('precharged-exact', w+3, d+7, 3, 7, None, w+3, d+7),
                    ('precharged-wire-short', w+2, d+7, 3, 7, 'AGGREGATE_WIRE_LIMIT', w-lw+3, d-lall+7),
                    ('precharged-decoded-short', w+3, d+6, 3, 7, 'AGGREGATE_DECODED_LIMIT', w+3, d-ld+7),
                ]
                for label, wc, dc, wi, di, error, wa, da in cases:
                    with self.subTest(variant=variant, case=label):
                        budget = guard.ReviewBudget(wc, dc)
                        budget.admit('wire', wi)
                        budget.admit('decoded', di)
                        if error is None:
                            self.assertEqual(guard.verify(base, budget=budget), expected)
                        else:
                            with self.assertRaisesRegex(ValueError, '^' + error + '$'):
                                guard.verify(base, budget=budget)
                        self.assertEqual((budget.wire_bytes, budget.decoded_bytes), (wa, da))
                        self.assertGreaterEqual(budget.remaining('wire'), 0)
                        self.assertGreaterEqual(budget.remaining('decoded'), 0)


if __name__ == '__main__':
    unittest.main()
