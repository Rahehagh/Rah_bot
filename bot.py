import logging
import os
from itertools import count
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telegram import Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
PORT = int(os.getenv("PORT", "10000"))
INSTITUTE_NAME = "مؤسسه پژوهشی تحقیقاتی راه حق"
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()

raw_admin_ids = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = {
    int(value.strip())
    for value in raw_admin_ids.split(",")
    if value.strip().isdigit()
}

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Drafts are deliberately kept in memory for this first, restricted release.
# A restart clears pending drafts; nothing is published automatically.
pending_drafts = {}
draft_counter = count(1)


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
    server = ThreadingHTTPServer(("0.0.0.0", PORT), HealthHandler)
    Thread(target=server.serve_forever, daemon=True).start()
    logger.info("Health server started on port %s", PORT)


def is_admin(update: Update) -> bool:
    user = update.effective_user
    return bool(user and user.id in ADMIN_IDS)


async def admin_only(update: Update) -> bool:
    if is_admin(update):
        return True
    # Intentionally stay silent for non-admin users.
    logger.warning(
        "Unauthorized command attempt. user_id=%s",
        update.effective_user.id if update.effective_user else "unknown",
    )
    return False


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    await update.effective_message.reply_text(
        f"سلام و درود به محضر یگانه خالق هستی\n\n"
        f"مرکز کنترل مدیران {INSTITUTE_NAME} فعال است.\n"
        "برای مشاهده فرمان‌ها /panel را بفرستید."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    await panel_command(update, context)


async def panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    await update.effective_message.reply_text(
        "مرکز کنترل مدیر راه حق\n\n"
        "/status - وضعیت ربات و تنظیمات\n"
        "/draft متن - ثبت پیش‌نویس برای بررسی\n"
        "/pending - مشاهده پیش‌نویس‌های در انتظار\n"
        "/approve شناسه - تأیید و انتشار پیش‌نویس\n"
        "/cancel شناسه - لغو پیش‌نویس\n"
        "/search عبارت - جست‌وجوی صریح مدیر (پس از اتصال موتور جست‌وجو)\n\n"
        "هیچ پیام عادی اعضا پاسخ داده نمی‌شود و هیچ مطلبی خودکار منتشر نمی‌شود."
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    channel_status = "تنظیم شده" if CHANNEL_ID else "تنظیم نشده"
    await update.effective_message.reply_text(
        "وضعیت مرکز کنترل\n"
        "ربات: در حال اجرا\n"
        f"شناسه مدیران مجاز: {len(ADMIN_IDS)}\n"
        f"کانال انتشار: {channel_status}\n"
        f"پیش‌نویس‌های در انتظار: {len(pending_drafts)}\n"
        "پاسخ‌گویی خودکار به اعضا: غیرفعال\n"
        "انتشار خودکار: غیرفعال"
    )


async def draft_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    content = " ".join(context.args).strip()
    if not content:
        await update.effective_message.reply_text(
            "متن پیش‌نویس را بعد از دستور بنویسید.\n"
            "نمونه: /draft متن اطلاعیه"
        )
        return

    draft_id = next(draft_counter)
    pending_drafts[draft_id] = {
        "text": content,
        "created_by": update.effective_user.id,
    }
    await update.effective_message.reply_text(
        f"پیش‌نویس شماره {draft_id} ثبت شد.\n"
        "هنوز منتشر نشده است. برای انتشار، دستور تأیید را جداگانه بفرستید:\n"
        f"/approve {draft_id}"
    )


async def pending_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not pending_drafts:
        await update.effective_message.reply_text("پیش‌نویسِ در انتظار وجود ندارد.")
        return

    lines = ["پیش‌نویس‌های در انتظار تأیید:"]
    for draft_id, item in pending_drafts.items():
        preview = item["text"].replace("\n", " ")[:180]
        lines.append(f"#{draft_id}: {preview}")
    await update.effective_message.reply_text("\n".join(lines))


async def approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("شناسه را مشخص کنید: /approve شناسه")
        return
    if not CHANNEL_ID:
        await update.effective_message.reply_text(
            "انتشار انجام نشد؛ متغیر CHANNEL_ID در تنظیمات Render ثبت نشده است."
        )
        return

    draft_id = int(context.args[0])
    item = pending_drafts.get(draft_id)
    if not item:
        await update.effective_message.reply_text("این پیش‌نویس وجود ندارد یا قبلاً تعیین تکلیف شده است.")
        return

    try:
        sent = await context.bot.send_message(chat_id=CHANNEL_ID, text=item["text"])
    except Exception:
        logger.exception("Publishing failed for draft %s", draft_id)
        await update.effective_message.reply_text(
            "انتشار ناموفق بود. دسترسی ربات به کانال و CHANNEL_ID را بررسی کنید؛ پیش‌نویس حفظ شد."
        )
        return

    del pending_drafts[draft_id]
    await update.effective_message.reply_text(
        f"پیش‌نویس شماره {draft_id} با تأیید مدیر منتشر شد.\n"
        f"شناسه پیام: {sent.message_id}"
    )


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("شناسه را مشخص کنید: /cancel شناسه")
        return
    draft_id = int(context.args[0])
    if pending_drafts.pop(draft_id, None) is None:
        await update.effective_message.reply_text("پیش‌نویس پیدا نشد.")
    else:
        await update.effective_message.reply_text(f"پیش‌نویس شماره {draft_id} لغو شد.")


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not context.args:
        await update.effective_message.reply_text("عبارت جست‌وجو را وارد کنید: /search عبارت")
        return
    await update.effective_message.reply_text(
        "درخواست جست‌وجو دریافت شد، اما موتور جست‌وجوی خارجی هنوز به ربات متصل نیست. "
        "هیچ جست‌وجویی انجام نشد."
    )


def build_application() -> Application:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not configured.")
    if not ADMIN_IDS:
        logger.error(
            "ADMIN_IDS is empty. The bot will start in locked mode; no user can access admin commands."
        )

    application = ApplicationBuilder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("panel", panel_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("draft", draft_command))
    application.add_handler(CommandHandler("pending", pending_command))
    application.add_handler(CommandHandler("approve", approve_command))
    application.add_handler(CommandHandler("cancel", cancel_command))
    application.add_handler(CommandHandler("search", search_command))
    return application


def main():
    logger.info("Starting Rah-e-Hagh Bot...")
    start_health_server()
    application = build_application()
    logger.info("Rah-e-Hagh admin control bot is ready.")
    application.run_polling()


if __name__ == "__main__":
    main()
