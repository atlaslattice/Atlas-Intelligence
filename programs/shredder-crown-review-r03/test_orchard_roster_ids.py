"""Qualify canonical decimal roster identity and controlled row-shape denials."""
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_orchard_metadata as guard


class RosterIdentityTests(unittest.TestCase):
    def test_roster_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'r01').mkdir()
            pins = base / 'work/pins'
            pins.mkdir(parents=True)
            roster_path = base / 'r01/apple-distributions-roster.jsonl'
            oid = hashlib.sha1(b'blob 1\0x').hexdigest()
            tree_bytes = b'100644 x\0' + bytes.fromhex(oid)
            tree = hashlib.sha1(b'tree ' + str(len(tree_bytes)).encode() + b'\0' + tree_bytes).hexdigest()
            ledger = gzip.compress((json.dumps(['78', '100644', oid, hashlib.sha256(b'x').hexdigest(), 1, 'TRACKED_BLOB']) + '\n').encode(), mtime=0)
            roster, results = [], []
            for i in range(509):
                name = f'test{i}'
                roster.append(dict(repo='apple-oss-distributions/' + name, visibility='public', id=1000+i))
                row = dict(repo=name, status='TRACKED_TREE_VERIFIED', commit='a'*40, tree=tree,
                           ledger_sha256=hashlib.sha256(ledger).hexdigest(), tracked_blobs=1,
                           gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=1)
                results.append(row)
                (pins / f'{name}.paths.gz').write_bytes(ledger)
                (pins / f'{name}.json').write_text(json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n')
            (base / 'work/run.json').write_text(json.dumps(dict(results=results, tracked_blobs=509,
                gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=509, release_eligible=False,
                donor_executions=0, canonical_writes=0)))

            def write(index, row):
                rows = roster.copy()
                rows[index] = row
                roster_path.write_text(''.join(json.dumps(r) + '\n' for r in rows))

            for i in range(0, 509, 46):
                original = roster[i]
                # Seven hashable but invalid IDs, two unhashable IDs,
                # and three malformed row shapes. All must refuse before run acquisition.
                invalid = [dict(original, id=v) for v in (False, True, 0, -i-1, i+0.5, '0'+str(1000+i), None, [], {})]
                invalid += [None, {k: v for k, v in original.items() if k != 'id'}, dict(original, repo=123)]
                for j, row in enumerate(invalid):
                    write(i, row)
                    with self.subTest(index=i, mutation=j), patch.object(guard, 'read_metadata_snapshot', wraps=guard.read_metadata_snapshot) as read:
                        with self.assertRaisesRegex(ValueError, '^ROSTER(?:_ID|_SHAPE)?$'):
                            guard.verify(base)
                        self.assertEqual(read.call_count, 1)
                write(i, dict(original, id=2000+i))
                self.assertEqual(guard.verify(base)['metadata_roots'], 509)
                write(i, dict(original, id=str(original['id'])))
                self.assertEqual(guard.verify(base)['metadata_roots'], 509)
                write(i, dict(original, id=str(roster[(i+1)%509]['id'])))
                with patch.object(guard, 'read_metadata_snapshot', wraps=guard.read_metadata_snapshot) as read:
                    with self.assertRaisesRegex(ValueError, '^ROSTER            self.assertEqual(guard.verify(base)['metadata_roots'], 509)


if __name__ == '__main__':
    unittest.main()
):
                        guard.verify(base)
                    self.assertEqual(read.call_count, 1)
                write(i, original)
            self.assertEqual(guard.verify(base)['metadata_roots'], 509)


if __name__ == '__main__':
    unittest.main()
