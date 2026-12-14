

import logging
import os
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telegram import Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ---------------- CONFIGURATION ----------------

BOT_TOKEN = os.getenv("BOT_TOKEN")
PORT = int(os.getenv("PORT", "10000"))

INSTITUTE_NAME = "مؤسسه پژوهشی تحقیقاتی راه حق"

# ---------------- LOGGING ----------------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

# ---------------- HEALTH SERVER ----------------

class HealthHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"Rah-e-Hagh Bot is running")

    def log_message(self, format, *args):
        pass


def start_health_server():
    server = ThreadingHTTPServer(
        ("0.0.0.0", PORT),
        HealthHandler,
    )

    Thread(target=server.serve_forever, daemon=True).start()
    logger.info("Health server started on port %s", PORT)


# ---------------- BOT COMMANDS ----------------

async def start_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    message = (
        "سلام و درود به محضر یگانه خالق هستی 🌹\n\n"
        f"به {INSTITUTE_NAME} خوش آمدید.\n\n"
        "ربات راه حق فعال است و آماده دریافت پیام شماست."
    )

    await update.message.reply_text(message)


async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    await update.message.reply_text(
        "راهنمای ربات راه حق:\n"
        "/start - شروع ربات\n"
        "/help - راهنما\n\n"
        "برای ارسال پیام، متن خود را بنویسید."
    )


async def text_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not update.message or not update.message.text:
        return

    await update.message.reply_text(
        f"پیام شما دریافت شد:\n{update.message.text}"
    )


# ---------------- BOT REGISTRATION ----------------

def build_application() -> Application:

    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not configured.")

    application = ApplicationBuilder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))

    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_message,
        )
    )

    return application


# ---------------- MAIN ----------------

def main():

    logger.info("Starting Rah-e-Hagh Bot...")

    start_health_server()

    application = build_application()

    logger.info("Bot is ready.")

    application.run_polling()


if __name__ == "__main__":
    main()
