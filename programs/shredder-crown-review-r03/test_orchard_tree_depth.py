"""Git tree serialization parity beyond Python call-stack depth; synthetic rows only."""
import hashlib
import sys
import unittest

import verify_orchard_metadata as guard


def entry(mode, name, oid):
    return mode.encode() + b' ' + name + b'\0' + bytes.fromhex(oid)


def tree(body):
    return hashlib.sha1(b'tree ' + str(len(body)).encode() + b'\0' + body).hexdigest()


def row(path, mode, oid, size):
    return [path.hex(), mode, oid, None if mode == '160000' else 'b'*64,
            0 if mode == '160000' else size,
            'GITLINK_HOLD' if mode == '160000' else 'TRACKED_BLOB']


def fixture(depth, variant):
    # A directory named a sorts between files a. and a0, not before both.
    # Non-UTF8 names and all four admitted leaf modes are exercised.
    mode = ('100644', '100755', '120000', '160000')[variant % 4]
    leaf = (b'file', b'\xff', b'\x80.z')[variant // 4]
    oid = f'{variant+1:040x}'
    size = variant+1
    middle = [b'd'] * (depth-1)
    path = b'/'.join([b'a', *middle, leaf])
    rows = [row(b'a0', '100644', 'e'*40, 3), row(path, mode, oid, size),
            row(b'a.', '100755', 'f'*40, 2)]
    child = tree(entry(mode, leaf, oid))
    for _ in middle:
        child = tree(entry('40000', b'd', child))
    expected = tree(entry('100755', b'a.', 'f'*40) +
                    entry('40000', b'a', child) + entry('100644', b'a0', 'e'*40))
    gitlink = int(mode == '160000')
    counts = dict(tracked_blobs=3-gitlink, gitlink_holds=gitlink,
                  lfs_pointer_holds=0, expanded_bytes=5+(0 if gitlink else size))
    return rows, (expected, counts)


class OrchardTreeDepthTests(unittest.TestCase):
    def test_144_deep_paths(self):
        for i in range(12):
            depth = sys.getrecursionlimit() + 50 + 13*i
            for variant in range(12):
                with self.subTest(depth=depth, variant=variant):
                    rows, expected = fixture(depth, variant)
                    self.assertEqual(guard.root_and_counts(rows), expected)

    def test_144_shallow_parity_and_input_order(self):
        for depth in range(1, 13):
            for variant in range(12):
                with self.subTest(depth=depth, variant=variant):
                    rows, expected = fixture(depth, variant)
                    self.assertEqual(guard.root_and_counts(rows), expected)
                    self.assertEqual(guard.root_and_counts(reversed(rows)), expected)

    def test_empty_and_inherited_rejections(self):
        self.assertEqual(guard.root_and_counts([]), (tree(b''), dict(
            tracked_blobs=0, gitlink_holds=0, lfs_pointer_holds=0, expanded_bytes=0)))
        self.assertEqual(guard.self_test(), 144)
        rows, _ = fixture(2, 0)
        collision = row(b'a', '100644', 'a'*40, 1)
        with self.assertRaisesRegex(ValueError, 'COLLISION'):
            guard.root_and_counts([collision, *rows])
        with self.assertRaisesRegex(ValueError, 'DUPLICATE'):
            guard.root_and_counts([*rows, collision])


if __name__ == '__main__':
    unittest.main()
