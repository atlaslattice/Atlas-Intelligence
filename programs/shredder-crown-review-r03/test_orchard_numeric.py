"""Source-free regression for the existing Orchard wire decoder."""
import math
import unittest

from verify_orchard_metadata import strict_loads


class OrchardNumericTests(unittest.TestCase):
    def test_overflow_and_underflow(self):
        # 12 exponents x 2 signs x 2 directions x 3 wire positions.
        for exponent in range(400, 412):
            for sign in ('', '-'):
                for direction in ('', '-'):
                    token = f'{sign}1e{direction}{exponent}'
                    for raw in (token, '['+token+']', '{"outer":{"x":'+token+'}}'):
                        with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, 'UNREPRESENTABLE_JSON_FLOAT'):
                            strict_loads(raw)

    def test_valid_and_inherited_controls(self):
        self.assertEqual(strict_loads('{"x":[0,1,1.25,1e-300]}'), {'x':[0,1,1.25,1e-300]})
        self.assertEqual(math.copysign(1, strict_loads('-0e-999')), -1)
        self.assertEqual(strict_loads('0e999'), 0.0)
        for raw in ('NaN','Infinity','-Infinity','{"x":1,"x":2}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict_loads(raw)


if __name__ == '__main__':
    unittest.main()
