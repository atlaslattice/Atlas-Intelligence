"""Real synthetic filesystem replay of the selected-manifest CLI, no donor bodies."""
import contextlib
import gzip
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import verify_orchard_metadata as v


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture(base, seed):
    (base / 'r01').mkdir()
    pins = base / 'work' / 'pins'
    pins.mkdir(parents=True)
    names = [f'r{seed}_{i}' for i in range(509)]
    roster = b''.join(json.dumps(dict(repo='apple-oss-distributions/'+name,
                                      id=str(i+1), visibility='public')).encode()+b'\n'
                      for i, name in enumerate(names))
    (base / 'r01' / 'apple-distributions-roster.jsonl').write_bytes(roster)
    # Independently construct the Git tree hash for a one-entry tree.
    name = f'fixture{seed}'.encode()
    oid = hashlib.sha1(f'blob {seed}\0'.encode()+b'x'*seed).hexdigest()
    body = b'100644 '+name+b'\0'+bytes.fromhex(oid)
    tree = hashlib.sha1(b'tree '+str(len(body)).encode()+b'\0'+body).hexdigest()
    ledger = gzip.compress(json.dumps([name.hex(), '100644', oid, digest(b'x'*seed),
                                      seed, 'TRACKED_BLOB']).encode()+b'\n', mtime=0)
    counts = dict(tracked_blobs=1, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=seed)
    rows = []
    for repo in names:
        row = dict(repo=repo, status='TRACKED_TREE_VERIFIED', commit='a'*40,
                   tree=tree, ledger_sha256=digest(ledger), **counts)
        rows.append(row)
        (pins / (repo+'.json')).write_bytes(json.dumps(row, sort_keys=True,
                                                separators=(',', ':')).encode()+b'\n')
        (pins / (repo+'.paths.gz')).write_bytes(ledger)
    totals = {k: value*509 for k, value in counts.items()}
    run = json.dumps(dict(results=rows, release_eligible=False, donor_executions=0,
                          canonical_writes=0, **totals)).encode()
    (base / 'work' / 'run.json').write_bytes(run)
    report = dict(negative_controls=144, metadata_roots=509, body_replay=False,
                  release_eligible=False, **totals)
    return digest(roster), digest(run), report


class ManifestCLI(unittest.TestCase):
    def test_cli(self):
        for seed in range(12):
            with tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                roster, run, report = fixture(base, seed)
                path = str(base)
                pair = ['--manifest-pins', roster, run]
                cases = [
                    ('legacy', [path], None, 0, 511, ''),
                    ('anchored', [path]+pair, (roster, run), 0, 511, ''),
                    ('option-first', pair+[path], (roster, run), 0, 511, ''),
                    ('wrong-roster', [path,'--manifest-pins','0'*64,run], ('0'*64,run), 1, 1, 'ROSTER_SELECTION_PIN'),
                    ('wrong-run', [path,'--manifest-pins',roster,'0'*64], (roster,'0'*64), 1, 2, 'RUN_SELECTION_PIN'),
                    ('swapped', [path,'--manifest-pins',run,roster], (run,roster), 1, 1, 'ROSTER_SELECTION_PIN'),
                    ('partial', [path,'--manifest-pins',roster], None, 2, 0, 'expected 2 arguments'),
                    ('uppercase', [path,'--manifest-pins',roster.upper(),run], None, 2, 0, 'MANIFEST_PIN_CONFIG'),
                    ('duplicate', [path]+pair+pair, None, 2, 0, 'MANIFEST_PIN_CONFIG'),
                    ('abbreviated', [path,'--manifest-pin',roster,run], None, 2, 0, 'unrecognized arguments'),
                    ('unknown', [path,'--unrecognized'], None, 2, 0, 'unrecognized arguments'),
                    ('no-base', pair, None, 2, 0, 'required'),
                ]
                for label, argv, selected, code, reads, error in cases:
                    with self.subTest(seed=seed,label=label):
                        stdout, stderr = io.StringIO(), io.StringIO()
                        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
                             patch.object(v, 'verify', wraps=v.verify) as verify, \
                             patch.object(v, 'read_metadata_snapshot', wraps=v.read_metadata_snapshot) as read, \
                             patch.object(v, 'read_ledger_snapshot', wraps=v.read_ledger_snapshot) as ledgers, \
                             patch.object(v, 'self_test', wraps=v.self_test) as self_test:
                            if code:
                                with self.assertRaises(SystemExit) as raised:
                                    v.main(argv)
                                self.assertEqual(raised.exception.code, code)
                                self.assertIn(error, stderr.getvalue())
                                self.assertEqual(stdout.getvalue(), '')
                            else:
                                v.main(argv)
                                self.assertEqual(json.loads(stdout.getvalue()), report)
                                self.assertEqual(stderr.getvalue(), '')
                            self.assertEqual(read.call_count, reads)
                            self.assertEqual(ledgers.call_count, 509 if code == 0 else 0)
                            self.assertEqual(self_test.call_count, int(code != 2))
                            if code == 2:
                                verify.assert_not_called()
                            else:
                                verify.assert_called_once_with(base, manifest_pins=selected)


if __name__ == '__main__':
    unittest.main()
