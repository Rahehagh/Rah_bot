import os
import unittest
from unittest.mock import patch

from bot import first_env, load_admin_ids, parse_admin_ids


class AdminIdParsingTests(unittest.TestCase):
    def test_parses_multiple_numeric_ids(self):
        self.assertEqual(parse_admin_ids("123, 456"), {123, 456})

    def test_ignores_invalid_values(self):
        self.assertEqual(parse_admin_ids("123, nope, , 456x"), {123})

    def test_empty_value_returns_empty_set(self):
        self.assertEqual(parse_admin_ids(""), set())

    def test_admin_id_alias_is_used_when_primary_is_invalid(self):
        with patch.dict(os.environ, {"ADMIN_IDS": "not-an-id", "ADMIN_ID": "456"}, clear=True):
            self.assertEqual(load_admin_ids(), {456})


class EnvironmentFallbackTests(unittest.TestCase):
    def test_primary_value_has_priority(self):
        with patch.dict(os.environ, {"BOT_TOKEN": "primary", "TELEGRAM_BOT_TOKEN": "backup"}, clear=True):
            self.assertEqual(first_env("BOT_TOKEN", "TELEGRAM_BOT_TOKEN"), "primary")

    def test_alias_is_used_when_primary_is_missing(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "backup"}, clear=True):
            self.assertEqual(first_env("BOT_TOKEN", "TELEGRAM_BOT_TOKEN"), "backup")

    def test_empty_primary_does_not_block_alias(self):
        with patch.dict(os.environ, {"BOT_TOKEN": "  ", "TELEGRAM_BOT_TOKEN": "backup"}, clear=True):
            self.assertEqual(first_env("BOT_TOKEN", "TELEGRAM_BOT_TOKEN"), "backup")


if __name__ == "__main__":
    unittest.main()
