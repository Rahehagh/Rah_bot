import os
import unittest
from unittest.mock import patch

from bot import command_tail, first_int_env, parse_admin_ids, parse_ids, load_admin_ids


class CommandTextTests(unittest.TestCase):
    class Message:
        def __init__(self, text):
            self.text = text

    def test_command_tail_preserves_paragraphs(self):
        message = self.Message("/draft first line\nsecond line")
        self.assertEqual(command_tail(message), "first line\nsecond line")


class EnvironmentParsingTests(unittest.TestCase):
    def test_admin_ids_are_numeric_and_multiple(self):
        self.assertEqual(parse_admin_ids("123, 456, nope"), {123, 456})

    def test_admin_alias_fallback(self):
        with patch.dict(os.environ, {"ADMIN_IDS": "bad", "ADMIN_ID": "456"}, clear=True):
            self.assertEqual(load_admin_ids(), {456})

    def test_id_lists_keep_negative_telegram_chat_ids(self):
        self.assertEqual(parse_ids("-100123, @channel"), {"-100123", "@channel"})

    def test_integer_environment_fallback(self):
        with patch.dict(os.environ, {"PORT": "invalid", "WEB_PORT": "8080"}, clear=True):
            self.assertEqual(first_int_env("PORT", "WEB_PORT", default=10000), 8080)

    def test_invalid_integer_uses_default(self):
        with patch.dict(os.environ, {"PORT": "0", "WEB_PORT": "-1"}, clear=True):
            self.assertEqual(first_int_env("PORT", "WEB_PORT", default=10000), 10000)


if __name__ == "__main__":
    unittest.main()


class CancelCommandRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_unknown_draft_replies_without_name_error(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        import bot

        reply = AsyncMock()
        update = SimpleNamespace(
            effective_message=SimpleNamespace(reply_text=reply),
            effective_user=SimpleNamespace(id=123),
        )
        context = SimpleNamespace(args=["987654321"], user_data={})
        with patch("bot.admin_only", return_value=True):
            await bot.cancel_command(update, context)

        reply.assert_awaited_once_with("پیش‌نویس منتظر با این شناسه پیدا نشد.")
