"""Selected metadata identity is not owner authority. No donor execution."""
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch
import verify_orchard_metadata as v


class LeafReached(Exception):
    pass


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture(seed):
    counts = dict(tracked_blobs=0, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=0)
    names = [f'r{seed}_{i}' for i in range(509)]
    roster = b''.join(json.dumps(dict(repo='apple-oss-distributions/'+name,
                                      id=str(i+1), visibility='public')).encode()+b'\n'
                      for i, name in enumerate(names))
    rows = [dict(repo=name, status='TRACKED_TREE_VERIFIED', commit='a'*40,
                 tree='b'*40, ledger_sha256='c'*64, **counts) for name in names]
    run = json.dumps(dict(results=rows, release_eligible=False, donor_executions=0,
                          canonical_writes=0, **counts)).encode()
    return roster, run


class ManifestSelection(unittest.TestCase):
    def test_selection_precedes_leaf_access(self):
        for seed in range(12):
            roster, run = fixture(seed)
            pins = (digest(roster), digest(run))
            cases = [
                ('legacy', None, roster, run, 'LEAF', 3),
                ('matched', pins, roster, run, 'LEAF', 3),
                ('wrong-roster', ('0'*64, pins[1]), roster, run, 'ROSTER_SELECTION_PIN', 1),
                ('wrong-run', (pins[0], '0'*64), roster, run, 'RUN_SELECTION_PIN', 2),
                ('reencoded-roster', pins, roster[:-1]+b' \n', run, 'ROSTER_SELECTION_PIN', 1),
                ('reencoded-run', pins, roster, run+b' ', 'RUN_SELECTION_PIN', 2),
                ('swapped', pins[::-1], roster, run, 'ROSTER_SELECTION_PIN', 1),
                ('partial', (pins[0], None), roster, run, 'MANIFEST_PIN_CONFIG', 0),
                ('short', (pins[0],), roster, run, 'MANIFEST_PIN_CONFIG', 0),
                ('uppercase', (pins[0].upper(), pins[1]), roster, run, 'MANIFEST_PIN_CONFIG', 0),
                ('mutable', list(pins), roster, run, 'MANIFEST_PIN_CONFIG', 0),
                ('invalid-type', (True, pins[1]), roster, run, 'MANIFEST_PIN_CONFIG', 0),
            ]
            for label, selection, roster_bytes, run_bytes, outcome, reads in cases:
                with self.subTest(seed=seed, label=label):
                    seen = []
                    def read(path, **kwargs):
                        seen.append(path.name)
                        if path.name == 'apple-distributions-roster.jsonl':
                            return roster_bytes
                        if path.name == 'run.json':
                            return run_bytes
                        raise LeafReached()
                    with patch.object(v, 'open_snapshot_fd', side_effect=[11,12,13,14]) as opened, \
                         patch.object(v.os, 'close') as closed, \
                         patch.object(v, 'read_metadata_snapshot', side_effect=read):
                        if outcome == 'LEAF':
                            with self.assertRaises(LeafReached):
                                v.verify(Path('.'), budget=object(), manifest_pins=selection)
                        else:
                            with self.assertRaisesRegex(ValueError, '^'+outcome+'$'):
                                v.verify(Path('.'), budget=object(), manifest_pins=selection)
                        self.assertEqual(len(seen), reads)
                        self.assertEqual(opened.call_count, 4 if reads else 0)
                        self.assertEqual(closed.call_count, opened.call_count)
                        self.assertEqual(seen[:2], ['apple-distributions-roster.jsonl', 'run.json'][:min(reads,2)])
                        if reads == 3:
                            self.assertEqual(seen[-1], f'r{seed}_0.json')


if __name__ == '__main__':
    unittest.main()
