"""Validate the entire run manifest before any receipt/ledger acquisition."""
import copy
import unittest
from unittest.mock import patch
import verify_orchard_metadata as guard


class RunPreflightTests(unittest.TestCase):
    def setUp(self):
        self.names = [f'test{i}' for i in range(509)]
        rows = [dict(repo=n, status='TRACKED_TREE_VERIFIED', commit='a'*40,
                     tree='b'*40, ledger_sha256='c'*64, tracked_blobs=1,
                     gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=2)
                for n in self.names]
        self.run = dict(results=rows, tracked_blobs=509, gitlink_holds=0,
                        lfs_pointer_holds=0, expanded_bytes=1018,
                        release_eligible=False, donor_executions=0, canonical_writes=0)

    def test_144_malformed_rows(self):
        for i in range(0, 509, 46):
            original = self.run['results'][i]
            other = self.names[(i+1) % 509]
            missing = lambda k: {a: b for a, b in original.items() if a != k}
            mutations = [None, [], missing('repo'), dict(original, repo=[]),
                         dict(original, repo=other), dict(original, status='AUTHORIZED'),
                         dict(original, commit='z'*40), dict(original, tree='z'*40),
                         dict(original, ledger_sha256='z'*64), missing('tracked_blobs'),
                         dict(original, tracked_blobs=True), dict(original, expanded_bytes=-1)]
            for j, row in enumerate(mutations):
                self.run['results'][i] = row
                with self.subTest(index=i, mutation=j):
                    with self.assertRaisesRegex(ValueError, '^(RUN_ROW_SHAPE|RUN_SCOPE|RECEIPT|RUN_PIN|COUNT)$'):
                        guard.validate_run(self.run, self.names)
            self.run['results'][i] = original
            self.assertIs(guard.validate_run(self.run, self.names), self.run['results'])

    def test_top_level_and_authority(self):
        bad = [None, [], {}, dict(self.run, results={}), dict(self.run, results=[]),
               dict(self.run, tracked_blobs=True), dict(self.run, expanded_bytes=1019),
               dict(self.run, release_eligible=0), dict(self.run, release_eligible=True),
               dict(self.run, donor_executions=False), dict(self.run, canonical_writes=1),
               {k:v for k,v in self.run.items() if k != 'canonical_writes'}]
        for i, run in enumerate(bad):
            with self.subTest(index=i), self.assertRaisesRegex(ValueError, '^(RUN_SHAPE|RUN_SCOPE|TOTAL|AUTHORITY)$'):
                guard.validate_run(run, self.names)
        reversed_run = dict(self.run, results=list(reversed(self.run['results'])))
        self.assertIs(guard.validate_run(reversed_run, self.names), reversed_run['results'])
        before = copy.deepcopy(self.run)
        guard.validate_run(self.run, self.names)
        self.assertEqual(self.run, before)


if __name__ == '__main__':
    unittest.main()
