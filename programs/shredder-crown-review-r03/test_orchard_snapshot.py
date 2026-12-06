"""Full synthetic roster: ledger pin and decoder must use the same bytes."""
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_orchard_metadata as guard


def ledger(oid):
    row = ['61', '100644', oid, 'b'*64, 1, 'TRACKED_BLOB']
    return gzip.compress((json.dumps(row)+'\n').encode(), mtime=0)


def tree(oid):
    raw = b'100644 a\0'+bytes.fromhex(oid)
    return hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


class OrchardSnapshotTests(unittest.TestCase):
    def test_ledger_swap(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base/'r01').mkdir()
            pins = base/'work/pins'
            pins.mkdir(parents=True)
            original = ledger('a'*40)
            roster, rows = [], []
            for i in range(509):
                name = f'test{i}'
                roster.append(dict(repo='apple-oss-distributions/'+name, visibility='public', id=i+1))
                rows.append(dict(repo=name, status='TRACKED_TREE_VERIFIED', commit='c'*40,
                                 tree=tree('a'*40), ledger_sha256=hashlib.sha256(original).hexdigest(),
                                 tracked_blobs=1, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=1))
                (pins/f'{name}.paths.gz').write_bytes(original)
            (base/'r01/apple-distributions-roster.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in roster))
            run = dict(results=rows, tracked_blobs=509, gitlink_holds=0, lfs_pointer_holds=0,
                       expanded_bytes=509, release_eligible=False, donor_executions=0, canonical_writes=0)

            def write_receipt(i):
                (pins/f'test{i}.json').write_bytes(json.dumps(rows[i], sort_keys=True, separators=(',', ':')).encode()+b'\n')

            def write_run():
                (base/'work/run.json').write_text(json.dumps(run))

            for i in range(509):
                write_receipt(i)
            write_run()
            self.assertEqual(guard.verify(base)['metadata_roots'], 509)
            read_snapshot = guard.read_ledger_snapshot
            for i in range(12):
                target = pins/f'test{i}.paths.gz'
                for j in range(12):
                    oid = f'{i*12+j+1:040x}'
                    replacement = ledger(oid)
                    rows[i]['tree'] = tree(oid)
                    write_receipt(i)
                    write_run()
                    target.write_bytes(original)

                    def swap(path, **kwargs):
                        # Substitute only after the real bounded acquisition.
                        data = read_snapshot(path, **kwargs)
                        if path.name == target.name:
                            target.write_bytes(replacement)
                        return data

                    with self.subTest(row=i, variant=j), patch.object(guard, 'read_ledger_snapshot', swap):
                        with self.assertRaisesRegex(ValueError, 'TREE_ROOT'):
                            guard.verify(base)
                    self.assertEqual(target.read_bytes(), replacement)
                target.write_bytes(original)
                rows[i]['tree'] = tree('a'*40)
                write_receipt(i)
            write_run()
            self.assertEqual(guard.verify(base)['metadata_roots'], 509)
            self.assertEqual(guard.self_test(), 144)


if __name__ == '__main__':
    unittest.main()
