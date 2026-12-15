import unittest

from bot import parse_admin_ids


class AdminIdParsingTests(unittest.TestCase):
    def test_parses_multiple_numeric_ids(self):
        self.assertEqual(parse_admin_ids("123, 456"), {123, 456})

    def test_ignores_invalid_values(self):
        self.assertEqual(parse_admin_ids("123, nope, , 456x"), {123})

    def test_empty_value_returns_empty_set(self):
        self.assertEqual(parse_admin_ids(""), set())


if __name__ == "__main__":
    unittest.main()
