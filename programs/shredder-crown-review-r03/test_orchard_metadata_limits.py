"""Wire acquisition checks using synthetic metadata only."""
import gzip
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_orchard_metadata as guard


class MetadataLimitTests(unittest.TestCase):
    def test_144_exact_and_over_limit_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'meta'
            for reason in ('ROSTER_BYTES_LIMIT', 'RUN_BYTES_LIMIT', 'RECEIPT_BYTES'):
                for size in range(1, 13):
                    for variant in range(4):
                        raw = bytes([65 + variant]) * size
                        with self.subTest(reason=reason, size=size, variant=variant):
                            path.write_bytes(raw)
                            self.assertEqual(guard.read_metadata_snapshot(path, limit=size, reason=reason), raw)
                            with self.assertRaisesRegex(ValueError, reason):
                                guard.read_metadata_snapshot(path, limit=size-1, reason=reason)

    def test_single_probe_and_invalid_config(self):
        requests = []
        class RecordingStream(io.BytesIO):
            def read(self, n=-1):
                requests.append(n)
                return super().read(n)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'meta'
            path.write_bytes(b'x' * 32)
            with patch.object(guard.os, 'fdopen', return_value=RecordingStream(b'x' * 33)):
                with self.assertRaisesRegex(ValueError, 'RUN_BYTES_LIMIT'):
                    guard.read_metadata_snapshot(path, limit=32, reason='RUN_BYTES_LIMIT')
            self.assertEqual(requests, [33])
            with patch.object(guard.os, 'open', side_effect=AssertionError('opened')):
                for bad in (True, -1, 1.5, None):
                    with self.assertRaisesRegex(ValueError, 'METADATA_LIMIT_CONFIG'):
                        guard.read_metadata_snapshot(path, limit=bad, reason='RUN_BYTES_LIMIT')
            path.write_bytes(b'')
            self.assertEqual(guard.read_metadata_snapshot(path, limit=0, reason='RUN_BYTES_LIMIT'), b'')

    def test_full_synthetic_roster_and_wired_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base/'r01').mkdir()
            pins = base/'work/pins'
            pins.mkdir(parents=True)
            roster_path = base/'r01/apple-distributions-roster.jsonl'
            run_path = base/'work/run.json'
            def encode(obj):
                return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()+b'\n'
            row = ['61', '100644', 'a'*40, 'b'*64, 1, 'TRACKED_BLOB']
            tree_body = b'100644 a\0' + bytes.fromhex('a'*40)
            tree = hashlib.sha1(b'tree ' + str(len(tree_body)).encode() + b'\0' + tree_body).hexdigest()
            wire = gzip.compress(encode(row), mtime=0)
            roster = []
            results = []
            for i in range(509):
                name = f'fixture-{i}'
                roster.append(encode(dict(repo='apple-oss-distributions/'+name, visibility='public', id=i+1)))
                receipt = dict(repo=name, status='TRACKED_TREE_VERIFIED', commit='c'*40,
                               ledger_sha256=hashlib.sha256(wire).hexdigest(), tree=tree,
                               tracked_blobs=1, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=1)
                results.append(receipt)
                (pins/f'{name}.json').write_bytes(encode(receipt))
                (pins/f'{name}.paths.gz').write_bytes(wire)
            roster_raw = b''.join(roster)
            run_raw = encode(dict(results=results, tracked_blobs=509, gitlink_holds=0,
                                  lfs_pointer_holds=0, expanded_bytes=509, release_eligible=False,
                                  donor_executions=0, canonical_writes=0))
            roster_path.write_bytes(roster_raw)
            run_path.write_bytes(run_raw)
            with patch.object(guard, 'MAX_ROSTER_BYTES', len(roster_raw)), patch.object(guard, 'MAX_RUN_BYTES', len(run_raw)):
                self.assertEqual(guard.verify(base), dict(metadata_roots=509, tracked_blobs=509,
                    gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=509, body_replay=False, release_eligible=False))
                roster_path.write_bytes(roster_raw+b' ')
                with patch.object(guard, 'strict_loads', side_effect=AssertionError('parser entered')):
                    with self.assertRaisesRegex(ValueError, 'ROSTER_BYTES_LIMIT'):
                        guard.verify(base)
                roster_path.write_bytes(roster_raw)
                run_path.write_bytes(run_raw+b' ')
                with self.assertRaisesRegex(ValueError, 'RUN_BYTES_LIMIT'):
                    guard.verify(base)
                run_path.write_bytes(run_raw)
                receipt_path = pins/'fixture-0.json'
                good = receipt_path.read_bytes()
                for bad in (good+b' ', good[:-1], b' '+good[1:]):
                    receipt_path.write_bytes(bad)
                    with self.assertRaisesRegex(ValueError, 'RECEIPT_BYTES'):
                        guard.verify(base)
                receipt_path.write_bytes(good)
                self.assertEqual(guard.verify(base)['metadata_roots'], 509)


if __name__ == '__main__':
    unittest.main()
