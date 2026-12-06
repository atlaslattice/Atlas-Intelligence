"""Exercise portable manifest evidence on actual synthetic files; no donor bodies."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import verify_orchard_metadata as v
from test_orchard_manifest_cli import digest, fixture


class EvidenceReport(unittest.TestCase):
    def test_evidence(self):
        for seed in range(12):
            with tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                roster, run, legacy = fixture(base, seed)
                rp = base / 'r01' / 'apple-distributions-roster.jsonl'
                mp = base / 'work' / 'run.json'
                lp = base / 'work' / 'pins' / f'r{seed}_508.paths.gz'
                r0, m0, l0 = rp.read_bytes(), mp.read_bytes(), lp.read_bytes()
                r1 = b' '.join(r0.splitlines(keepends=True))
                m1 = b' '+m0+b'\n'
                cases = [
                    ('legacy', False, None, r0, m0, '', False),
                    ('legacy-selected', False, (roster, run), r0, m0, '', False),
                    ('unanchored', True, None, r0, m0, '', False),
                    ('selected', True, (roster, run), r0, m0, '', False),
                    ('run-reserialized', True, None, r0, m1, '', False),
                    ('run-reselected', True, (roster, digest(m1)), r0, m1, '', False),
                    ('run-stale-pin', True, (roster, run), r0, m1, 'RUN_SELECTION_PIN', False),
                    ('roster-reserialized', True, None, r1, m0, '', False),
                    ('roster-reselected', True, (digest(r1), run), r1, m0, '', False),
                    ('roster-stale-pin', True, (roster, run), r1, m0, 'ROSTER_SELECTION_PIN', False),
                    ('late-ledger-denial', True, (roster, run), r0, m0, 'LEDGER_PIN', False),
                    ('replace-after-acquisition', True, (roster, run), r0, m0, '', True),
                ]
                for label, evidence, selected, rbytes, mbytes, error, replace in cases:
                    with self.subTest(seed=seed, label=label):
                        rp.write_bytes(rbytes)
                        mp.write_bytes(mbytes)
                        lp.write_bytes(l0+b'\0' if label == 'late-ledger-denial' else l0)
                        argv = [str(base)]
                        if evidence:
                            argv += ['--evidence-report']
                        if selected is not None:
                            argv += ['--manifest-pins', *selected]
                        stdout, stderr = io.StringIO(), io.StringIO()
                        original = v.read_ledger_snapshot
                        def acquire(path, **kwargs):
                            raw = original(path, **kwargs)
                            if replace and path.name == lp.name:
                                for target, content in ((rp, r1), (mp, m1)):
                                    new = target.with_suffix('.replacement')
                                    new.write_bytes(content)
                                    new.replace(target)
                            return raw
                        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
                             patch.object(v, 'read_ledger_snapshot', side_effect=acquire) as reads:
                            if error:
                                with self.assertRaises(SystemExit) as exc:
                                    v.main(argv)
                                self.assertEqual(exc.exception.code, 1)
                                self.assertIn(error, stderr.getvalue())
                                self.assertEqual(stdout.getvalue(), '')
                                self.assertEqual(reads.call_count, 509 if label == 'late-ledger-denial' else 0)
                                continue
                            v.main(argv)
                            self.assertEqual(reads.call_count, 509)
                        expected = dict(legacy)
                        if evidence:
                            expected['manifest_evidence'] = dict(
                                schema='atlas.orchard.metadata-evidence/v1',
                                roster_sha256=digest(rbytes), run_sha256=digest(mbytes),
                                selection='CALLER_PINS_MATCHED' if selected is not None else 'UNANCHORED',
                                owner_authenticated=False, freshness_verified=False, attempt_authenticated=False)
                        self.assertEqual(json.loads(stdout.getvalue()), expected)
                        self.assertEqual(stderr.getvalue(), '')
                        if replace:
                            self.assertEqual(rp.read_bytes(), r1)
                            self.assertEqual(mp.read_bytes(), m1)

    def test_api_config(self):
        for bad in (None, 0, 1, '', 'true', [], {}):
            with self.subTest(bad=bad), patch.object(v, 'open_snapshot_fd') as acquire:
                with self.assertRaisesRegex(ValueError, 'EVIDENCE_REPORT_CONFIG'):
                    v.verify('unused', evidence_report=bad)
                acquire.assert_not_called()


if __name__ == '__main__':
    unittest.main()
