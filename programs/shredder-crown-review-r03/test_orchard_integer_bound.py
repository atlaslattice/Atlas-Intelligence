"""Stable integer token admission across supported CPython digit settings."""
import json
import sys
import unittest
from verify_orchard_metadata import strict_loads


class IntegerBound(unittest.TestCase):
    def test_integer_matrix(self):
        previous = sys.get_int_max_str_digits()
        try:
            for setting in (640, 4300, 0):
                sys.set_int_max_str_digits(setting)
                for seed in range(12):
                    # 12 distinct digit patterns; no integer-to-string operation
                    # on over-limit inputs, including under the 640-digit setting.
                    digits = str(seed % 9 + 1) + str(seed % 10) * 639
                    oversized = digits + str(seed % 10)
                    far = digits + '7' * (4000 + seed)
                    cases = [
                        (digits, True), ('-' + digits, True),
                        (digits[:-1], True), ('-' + digits[:-1], True),
                        (oversized, False), ('-' + oversized, False),
                        (far, False), ('-' + far, False),
                        ('0', True), ('-0', True),
                        (str(2**53 + seed), True), (str(2**127 + seed), True),
                    ]
                    for index, (token, allowed) in enumerate(cases):
                        raw = ('{"n":' + token + '}').encode('utf-8')
                        with self.subTest(setting=setting, seed=seed, case=index):
                            if not allowed:
                                with self.assertRaisesRegex(ValueError, '^JSON_INTEGER_DIGITS_HOLD$'):
                                    strict_loads(raw)
                            else:
                                obj = strict_loads(raw)
                                self.assertIs(type(obj['n']), int)
                                self.assertEqual(obj['n'], int(token))
                                self.assertEqual(strict_loads(json.dumps(obj)), obj)
        finally:
            sys.set_int_max_str_digits(previous)


if __name__ == '__main__':
    unittest.main()
