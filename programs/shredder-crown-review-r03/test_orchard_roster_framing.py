"""Qualify LF-framed UTF-8 roster records without donor bodies."""
import json
import unittest
import verify_orchard_metadata as v


class RosterFraming(unittest.TestCase):
    def test_framing(self):
        for seed in range(12):
            a = {'id': seed + 1, 'repo': 'apple-oss-distributions/a', 'visibility': 'public'}
            b = dict(a, id=seed+100, repo='apple-oss-distributions/b')
            def enc(obj):
                return json.dumps(obj, ensure_ascii=False).encode('utf-8')
            x, y = enc(a), enc(b)
            cases = [
                ('LF', x+b'\n'+y+b'\n', [a,b]),
                ('CRLF', x+b'\r\n'+y+b'\r\n', [a,b]),
                ('no-final-LF', x+b'\n'+y, [a,b]),
                ('blank', x+b'\n\n'+y, None),
                ('double-final-LF', x+b'\n'+y+b'\n\n', None),
                ('CR-only', x+b'\r'+y, None),
                ('NEL-boundary', x+'\u0085'.encode()+y, None),
                ('LS-boundary', x+'\u2028'.encode()+y, None),
                ('PS-boundary', x+'\u2029'.encode()+y, None),
            ]
            for sep in ('\u0085', '\u2028', '\u2029'):
                obj = dict(a, note=f'before{sep}after-{seed}')
                cases.append(('embedded-'+hex(ord(sep)), enc(obj)+b'\n'+y, [obj,b]))
            for label, raw, expected in cases:
                with self.subTest(seed=seed, label=label):
                    if expected is None:
                        with self.assertRaises(ValueError):
                            v.parse_roster_jsonl(raw)
                    else:
                        self.assertEqual(v.parse_roster_jsonl(raw), expected)


if __name__ == '__main__':
    unittest.main()
