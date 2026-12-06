"""Offline JSON structural depth, wire encoding, and full verifier controls."""
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import verify_orchard_metadata as verifier


def nested(depth, pattern, scalar):
    opens = ['[' if pattern(i) else '{"k":' for i in range(depth)]
    closes = [']' if token == '[' else '}' for token in reversed(opens)]
    return ''.join(opens) + scalar + ''.join(closes)


class JsonDepthTests(unittest.TestCase):
    def test_144_boundary_pairs(self):
        for shape in range(12):
            pattern = lambda i: (i + shape) % (shape + 2) != 0
            for variant in range(12):
                scalar = json.dumps('[]{}' * variant + '\\"\\\\"' + str(shape))
                with self.subTest(shape=shape, variant=variant):
                    at = nested(verifier.MAX_JSON_DEPTH, pattern, scalar)
                    above = nested(verifier.MAX_JSON_DEPTH + 1, pattern, scalar)
                    encoding = ('utf-8', 'utf-8-sig', 'utf-16', 'utf-16-le',
                                'utf-16-be', 'utf-32', 'utf-32-le', 'utf-32-be')[variant % 8]
                    for wire in (at, at.encode(encoding), bytearray(at.encode(encoding))):
                        self.assertEqual(verifier.strict_loads(wire), json.loads(wire))
                    for wire in (above, above.encode(encoding), bytearray(above.encode(encoding))):
                        with self.assertRaisesRegex(ValueError, '^JSON_DEPTH_LIMIT$'):
                            verifier.strict_loads(wire)

    def test_144_deep_inputs_and_existing_controls(self):
        for shape in range(12):
            for variant in range(12):
                text = nested(1200 + variant, lambda i: (i + shape) % (shape + 2), '0')
                with self.subTest(shape=shape, variant=variant):
                    with self.assertRaisesRegex(ValueError, '^JSON_DEPTH_LIMIT$'):
                        verifier.strict_loads(text)
        for text, reason in [('{}x', 'Invalid'), ('{"a":1,"a":2}', 'DUPLICATE_JSON_KEY'),
                             ('NaN', 'NONFINITE_JSON_CONSTANT'), ('1e999', 'UNREPRESENTABLE_JSON_FLOAT'),
                             ('1e-999', 'UNREPRESENTABLE_JSON_FLOAT')]:
            with self.assertRaises(ValueError):
                verifier.strict_loads(text)
        self.assertEqual(verifier.self_test(), 144)
        self.assertEqual(verifier.strict_loads('["' + '[' * 5000 + '"]'), ['[' * 5000])

    def test_full_509_root_replay_and_ledger_boundary(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            (base / 'r01').mkdir()
            pins = base / 'work/pins'
            pins.mkdir(parents=True)
            roster, results = [], []
            row = ['61', '100644', 'a' * 40, 'b' * 64, 1, 'TRACKED_BLOB']
            root = hashlib.sha1(b'tree 29\0' + b'100644 a\0' + bytes.fromhex('a' * 40)).hexdigest()
            wire = gzip.compress((json.dumps(row) + '\n').encode(), mtime=0)
            for i in range(509):
                name = f'repo{i}'
                roster.append(dict(repo='apple-oss-distributions/' + name, visibility='public', id=i + 1))
                receipt = dict(repo=name, status='TRACKED_TREE_VERIFIED', commit='c' * 40,
                               ledger_sha256=hashlib.sha256(wire).hexdigest(), tree=root,
                               tracked_blobs=1, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=1)
                results.append(receipt)
                (pins / f'{name}.paths.gz').write_bytes(wire)
                (pins / f'{name}.json').write_bytes(json.dumps(receipt, sort_keys=True, separators=(',', ':')).encode() + b'\n')
            (base / 'r01/apple-distributions-roster.jsonl').write_text('\n'.join(map(json.dumps, roster)) + '\n')
            run = dict(results=results, tracked_blobs=509, gitlink_holds=0, lfs_pointer_holds=0,
                       expanded_bytes=509, release_eligible=False, donor_executions=0, canonical_writes=0)
            (base / 'work/run.json').write_text(json.dumps(run))
            self.assertEqual(verifier.verify(base), dict(metadata_roots=509, tracked_blobs=509,
                             gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=509,
                             body_replay=False, release_eligible=False))
            deep = nested(verifier.MAX_JSON_DEPTH + 1, lambda _: True, '0')
            with self.assertRaisesRegex(ValueError, '^JSON_DEPTH_LIMIT$'):
                list(verifier.iter_ledger_rows(gzip.compress((deep + '\n').encode())))


if __name__ == '__main__':
    unittest.main()
