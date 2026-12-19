import os
import unittest
from unittest.mock import patch

from bot import SecretRedactingFormatter, first_env, first_int_env, load_admin_ids, parse_admin_ids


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

    def test_invalid_port_uses_next_alias(self):
        with patch.dict(os.environ, {"PORT": "not-a-number", "WEB_PORT": "8080"}, clear=True):
            self.assertEqual(first_int_env("PORT", "WEB_PORT", default=10000), 8080)

    def test_invalid_ports_use_default(self):
        with patch.dict(os.environ, {"PORT": "-1", "WEB_PORT": "0"}, clear=True):
            self.assertEqual(first_int_env("PORT", "WEB_PORT", default=10000), 10000)


class SecretRedactionTests(unittest.TestCase):
    def test_telegram_token_is_redacted_from_log_messages(self):
        import logging

        token = "bot1234567890:ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890abcdefghijk"
        formatter = SecretRedactingFormatter("%(message)s")
        record = logging.LogRecord("test", logging.ERROR, "", 1, f"Request failed for https://api.telegram.org/{token}/getMe", (), None)
        rendered = formatter.format(record)
        self.assertNotIn(token, rendered)
        self.assertIn("[REDACTED_TELEGRAM_TOKEN]", rendered)

    def test_malformed_token_value_is_redacted_from_invalid_token_error(self):
        import logging

        token = "f338f4ab897d5518e2f21c5bc1852adb"
        formatter = SecretRedactingFormatter("%(message)s")
        record = logging.LogRecord("test", logging.ERROR, "", 1, f"The token `{token}` was rejected by the server.", (), None)
        rendered = formatter.format(record)
        self.assertNotIn(token, rendered)
        self.assertIn("[REDACTED_TELEGRAM_TOKEN]", rendered)


if __name__ == "__main__":
    unittest.main()
