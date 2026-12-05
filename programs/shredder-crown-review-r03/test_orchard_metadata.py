"""Synthetic regression for metadata ambiguity; never consumes donor bodies."""
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import verify_orchard_metadata as guard


class OrchardMetadataTests(unittest.TestCase):
    def test_full_synthetic_roster_and_144_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base/'r01').mkdir()
            pins = base/'work/pins'
            pins.mkdir(parents=True)
            roster_path = base/'r01/apple-distributions-roster.jsonl'
            run_path = base/'work/run.json'
            raw = b' tree fixture'
            oid = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            tree_bytes = b'100644 a\0'+bytes.fromhex(oid)
            tree = hashlib.sha1(b'tree '+str(len(tree_bytes)).encode()+b'\0'+tree_bytes).hexdigest()
            ledger = gzip.compress((json.dumps(['61','100644',oid,hashlib.sha256(raw).hexdigest(),len(raw),'TRACKED_BLOB'])+'\n').encode(), mtime=0)
            roster = []
            results = []
            for i in range(509):
                name = f'test{i}'
                roster.append(json.dumps(dict(repo='apple-oss-distributions/'+name,visibility='public',id=i+1)))
                r = dict(repo=name,status='TRACKED_TREE_VERIFIED',commit='a'*40,tree=tree,ledger_sha256=hashlib.sha256(ledger).hexdigest(),tracked_blobs=1,gitlink_holds=0,lfs_pointer_holds=0,expanded_bytes=len(raw))
                results.append(r)
                (pins/f'{name}.paths.gz').write_bytes(ledger)
                (pins/f'{name}.json').write_text(json.dumps(r,sort_keys=True,separators=(',',':'))+'\n')
            clean_roster = '\n'.join(roster)+'\n'
            run = dict(results=results,tracked_blobs=509,gitlink_holds=0,lfs_pointer_holds=0,expanded_bytes=509*len(raw),release_eligible=False,donor_executions=0,canonical_writes=0)
            clean_run = json.dumps(run)
            roster_path.write_text(clean_roster)
            run_path.write_text(clean_run)
            self.assertEqual(guard.verify(base)['metadata_roots'],509)
            self.assertEqual(guard.self_test(),144)
            for i in range(12):
                # 6 distinct duplicate/nonfinite roster mutations, tied to row i.
                for extra in ['"id": 99999, ', '"visibility": "private", ', '"repo": "wrong", ', '"extra": {"x": 1, "x": 2}, ', '"extra": NaN, ', '"extra": Infinity, ']:
                    lines = roster.copy()
                    lines[i] = '{'+extra+lines[i][1:]
                    roster_path.write_text('\n'.join(lines)+'\n')
                    with self.subTest(row=i, mutation=extra), self.assertRaises(ValueError):
                        guard.verify(base)
                roster_path.write_text(clean_roster)
                # 6 run-level authority/duplicate mutations; i identifies the extra metadata.
                variants = [dict(donor_executions=False),dict(canonical_writes=False),dict(donor_executions=0.0),dict(canonical_writes=0.0)]
                texts = [json.dumps(dict(run,case=i,**v)) for v in variants]
                texts += ['{"release_eligible":true,"case":'+str(i)+','+clean_run[1:], '{"case":'+str(i)+',"extra":-Infinity,'+clean_run[1:]]
                for j, bad in enumerate(texts):
                    run_path.write_text(bad)
                    with self.subTest(row=i, mutation=j), self.assertRaises(ValueError):
                        guard.verify(base)
                run_path.write_text(clean_run)
            self.assertEqual(guard.verify(base)['metadata_roots'],509)


if __name__ == '__main__':
    unittest.main()
