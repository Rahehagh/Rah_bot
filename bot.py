import asyncio
import json
import logging
import os
import urllib.error
import urllib.request
from itertools import count
from pathlib import Path
from threading import Event, Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application, ApplicationBuilder, CallbackQueryHandler,
    CommandHandler, ContextTypes, MessageHandler, filters,
)

def first_env(*names, default=""):
    """Return the first non-empty environment value, in documented priority order."""
    for name in names:
        value = os.getenv(name)
        if value is not None and value.strip():
            return value.strip()
    return default


# Primary names are preferred; provider/legacy aliases are fallbacks.
def first_int_env(*names, default):
    for name in names:
        raw = os.getenv(name, "").strip()
        if raw.isdigit() and int(raw) > 0:
            return int(raw)
    return default


BOT_TOKEN = first_env("BOT_TOKEN", "TELEGRAM_BOT_TOKEN")
AI_API_KEY = first_env("OPENAI_API_KEY", "AI_API_KEY")
AI_BASE_URL = first_env("OPENAI_BASE_URL", default="https://api.openai.com/v1").rstrip("/")
AI_MODEL = first_env("OPENAI_MODEL", default="gpt-4o-mini")
PORT = first_int_env("PORT", "WEB_PORT", default=10000)
INSTITUTE_NAME = "مؤسسه پژوهشی تحقیقاتی راه حق"
CHANNEL_ID = first_env("CHANNEL_ID", "TELEGRAM_CHANNEL_ID")
DATA_DIR = Path(first_env("BOT_DATA_DIR", "DATA_DIR", default="."))
DATA_DIR.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE = DATA_DIR / "bot_settings.json"

def parse_admin_ids(raw_value):
    return {int(value.strip()) for value in raw_value.split(",") if value.strip().isdigit()}

def load_admin_ids():
    # Try the next alias if a higher-priority variable is empty or malformed.
    for name in ("ADMIN_IDS", "ADMIN_ID", "ADMIN_USER_ID"):
        parsed = parse_admin_ids(os.getenv(name, ""))
        if parsed:
            return parsed
    return set()


ADMIN_IDS = load_admin_ids()

DEFAULT_SETTINGS = {
    "drafts_enabled": True,
    "publishing_enabled": False,
    "search_enabled": False,
    "member_auto_reply": False,
    "auto_publish": False,
}
settings = DEFAULT_SETTINGS.copy()
try:
    if SETTINGS_FILE.exists():
        saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        for key in ("drafts_enabled", "publishing_enabled", "search_enabled"):
            if isinstance(saved.get(key), bool):
                settings[key] = saved[key]
except Exception:
    logging.exception("Could not load settings; safe defaults will be used.")

def save_settings():
    SETTINGS_FILE.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8"
    )

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
pending_drafts = {}
admin_chat_histories = {}
draft_counter = count(1)
service_ready = Event()


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        if not service_ready.is_set():
            self.send_response(503)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Rah-e-Hagh Bot is starting")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"Rah-e-Hagh Bot is ready")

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
    chat = update.effective_chat
    if is_admin(update) and chat and chat.type == "private":
        return True
    logger.warning(
        "Unauthorized command attempt. user_id=%s",
        update.effective_user.id if update.effective_user else "unknown",
    )
    return False


def panel_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 وضعیت سامانه", callback_data="status"),
         InlineKeyboardButton("⚙️ تنظیم قابلیت‌ها", callback_data="settings")],
        [InlineKeyboardButton("📝 ثبت پیش‌نویس", callback_data="draft_help"),
         InlineKeyboardButton("📂 پیش‌نویس‌های منتظر", callback_data="pending")],
        [InlineKeyboardButton("🔎 جست‌وجو", callback_data="search_info"),
         InlineKeyboardButton("❔ راهنما", callback_data="help")],
    ])


def settings_keyboard():
    def mark(key):
        return "روشن 🟢" if settings[key] else "خاموش ⚪"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"ثبت پیش‌نویس: {mark('drafts_enabled')}", callback_data="toggle:drafts_enabled")],
        [InlineKeyboardButton(f"انتشار با تأیید مدیر: {mark('publishing_enabled')}", callback_data="toggle:publishing_enabled")],
        [InlineKeyboardButton(f"موتور جست‌وجو: {mark('search_enabled')}", callback_data="toggle:search_enabled")],
        [InlineKeyboardButton("⬅️ بازگشت به پنل", callback_data="home")],
    ])


def status_text():
    channel = "تنظیم شده" if CHANNEL_ID else "تنظیم نشده"
    return (
        "📊 وضعیت مرکز کنترل راه حق\n\n"
        "ربات: فعال (در صورت موفق بودن استقرار)\n"
        f"مدیران مجاز: {len(ADMIN_IDS)}\n"
        f"کانال انتشار: {channel}\n"
        f"پیش‌نویس‌های در انتظار: {len(pending_drafts)}\n"
        f"ثبت پیش‌نویس: {'روشن' if settings['drafts_enabled'] else 'خاموش'}\n"
        f"انتشار پس از تأیید: {'روشن' if settings['publishing_enabled'] else 'خاموش'}\n"
        "پاسخ‌گویی خودکار به اعضا: همیشه خاموش\n"
        "انتشار خودکار: همیشه خاموش\n"
        "توجه: پیش‌نویس‌ها فعلاً در حافظه‌اند و با راه‌اندازی مجدد پاک می‌شوند."
    )


async def show_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    await message.reply_text(
        f"سلام و درود به محضر یگانه خالق هستی\n\n"
        f"مرکز کنترل مدیران {INSTITUTE_NAME}\n"
        "برای مدیریت از دکمه‌های زیر استفاده کنید.",
        reply_markup=panel_keyboard(),
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    await show_panel(update, context)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    await show_panel(update, context)


async def panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    await show_panel(update, context)


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    await update.effective_message.reply_text(status_text())


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query:
        return
    if query.from_user.id not in ADMIN_IDS or not query.message or query.message.chat.type != "private":
        await query.answer("دسترسی مجاز نیست.", show_alert=True)
        return
    await query.answer()
    data = query.data or ""

    if data == "home":
        await query.edit_message_text("مرکز کنترل مدیران راه حق", reply_markup=panel_keyboard())
    elif data == "status":
        await query.edit_message_text(status_text(), reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("⬅️ بازگشت", callback_data="home")]]
        ))
    elif data == "settings":
        await query.edit_message_text(
            "تنظیم قابلیت‌های قابل کنترل از داخل تلگرام:\n"
            "پاسخ خودکار اعضا و انتشار خودکار عمداً قابل فعال‌سازی نیستند.",
            reply_markup=settings_keyboard(),
        )
    elif data.startswith("toggle:"):
        key = data.split(":", 1)[1]
        if key in ("drafts_enabled", "publishing_enabled", "search_enabled"):
            settings[key] = not settings[key]
            save_settings()
            await query.edit_message_reply_markup(reply_markup=settings_keyboard())
    elif data == "pending":
        if not pending_drafts:
            text = "در حال حاضر پیش‌نویس منتظر تأیید وجود ندارد."
        else:
            text = "\n".join(
                ["پیش‌نویس‌های منتظر تأیید:"]
                + [f"#{i}: {item['text'].replace(chr(10), ' ')[:150]}" for i, item in pending_drafts.items()]
            )
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("⬅️ بازگشت", callback_data="home")]]
        ))
    elif data == "draft_help":
        await query.edit_message_text(
            "برای ثبت پیش‌نویس، دستور زیر را در همین گفت‌وگو بفرستید:\n"
            "/draft متن مطلب\n\n"
            "ثبت پیش‌نویس به معنی انتشار نیست.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ بازگشت", callback_data="home")]])
        )
    elif data == "search_info":
        await query.edit_message_text(
            "موتور جست‌وجوی واقعی هنوز به ربات متصل نشده است. "
            "روشن کردن این گزینه به‌تنهایی جست‌وجو انجام نمی‌دهد.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ بازگشت", callback_data="home")]])
        )
    elif data == "help":
        await query.edit_message_text(
            "/panel پنل اصلی\n/status وضعیت\n/draft متن ثبت پیش‌نویس\n"
            "/pending فهرست پیش‌نویس‌ها\n/approve شناسه انتشار با تأیید\n"
            "/cancel شناسه لغو پیش‌نویس\n/search عبارت (فعلاً غیرفعال)",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ بازگشت", callback_data="home")]])
        )


async def draft_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not settings["drafts_enabled"]:
        await update.effective_message.reply_text("ثبت پیش‌نویس از پنل تنظیمات غیرفعال است.")
        return
    content = " ".join(context.args).strip()
    if not content:
        await update.effective_message.reply_text("متن را بعد از دستور بنویسید: /draft متن اطلاعیه")
        return
    draft_id = next(draft_counter)
    pending_drafts[draft_id] = {"text": content, "created_by": update.effective_user.id}
    await update.effective_message.reply_text(
        f"پیش‌نویس شماره {draft_id} ثبت شد؛ هنوز منتشر نشده است.\n"
        f"برای انتشار پس از فعال بودن مجوز انتشار: /approve {draft_id}"
    )


async def pending_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not pending_drafts:
        await update.effective_message.reply_text("پیش‌نویسِ در انتظار وجود ندارد.")
        return
    lines = ["پیش‌نویس‌های در انتظار تأیید:"]
    for draft_id, item in pending_drafts.items():
        lines.append(f"#{draft_id}: {item['text'].replace(chr(10), ' ')[:180]}")
    await update.effective_message.reply_text("\n".join(lines))


async def approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("شناسه را مشخص کنید: /approve شناسه")
        return
    if not settings["publishing_enabled"]:
        await update.effective_message.reply_text("انتشار در تنظیمات پنل خاموش است. ابتدا آن را فعال کنید.")
        return
    if not CHANNEL_ID:
        await update.effective_message.reply_text("انتشار انجام نشد؛ CHANNEL_ID در تنظیمات Render ثبت نشده است.")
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
        f"پیش‌نویس شماره {draft_id} با تأیید مدیر منتشر شد. شناسه پیام: {sent.message_id}"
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
    if not settings["search_enabled"]:
        await update.effective_message.reply_text("جست‌وجو در پنل تنظیمات خاموش است.")
        return
    await update.effective_message.reply_text(
        "موتور جست‌وجو هنوز متصل نشده است؛ هیچ جست‌وجویی انجام نشد."
    )


async def ask_ai(messages):
    """Call an OpenAI-compatible chat-completions endpoint without exposing credentials."""
    if not AI_API_KEY:
        raise RuntimeError("کلید هوش مصنوعی تنظیم نشده است. متغیر OPENAI_API_KEY را در محیط سرور ثبت کنید.")
    payload = json.dumps({
        "model": AI_MODEL,
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": 900,
    }).encode("utf-8")
    request = urllib.request.Request(
        f"{AI_BASE_URL}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {AI_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    def send_request():
        with urllib.request.urlopen(request, timeout=45) as response:
            return json.loads(response.read().decode("utf-8"))

    result = await asyncio.to_thread(send_request)
    return result["choices"][0]["message"]["content"].strip()


SYSTEM_PROMPT = (
    "تو دستیار پژوهشی مؤسسه پژوهشی تحقیقاتی راه حق هستی. "
    "به فارسی روشن، محترمانه و دقیق پاسخ بده. "
    "میان واقعیتِ تأییدشده، فرضیه و دیدگاه پژوهشی تفاوت بگذار. "
    "ادعای تشخیص یا درمان پزشکی قطعی نکن و در موضوعات سلامت توصیه به جایگزینی پزشک نده. "
    "هیچ مطلبی را منتشر نکن و هیچ اقدام بیرونی را انجام‌شده جلوه نده."
)


async def admin_chat_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Free-form AI chat is available only to authorized admins in private chat."""
    if not is_admin(update) or not update.effective_chat or update.effective_chat.type != "private":
        return
    if not AI_API_KEY:
        await update.effective_message.reply_text(
            "گفت‌وگوی هوشمند هنوز فعال نشده است؛ مدیر می‌تواند پس از ثبت OPENAI_API_KEY در تنظیمات امن سرور دوباره امتحان کند."
        )
        return
    user_id = update.effective_user.id
    history = admin_chat_histories.setdefault(user_id, [{"role": "system", "content": SYSTEM_PROMPT}])
    history.append({"role": "user", "content": update.effective_message.text})
    try:
        # Keep the system instruction while limiting the conversation context.
        context_messages = [history[0]] + history[1:][-12:]
        answer = await ask_ai(context_messages)
    except Exception:
        logger.exception("Admin AI request failed")
        history.pop()
        await update.effective_message.reply_text(
            "ارتباط با سرویس هوش مصنوعی ناموفق بود. تنظیمات کلید، مدل و نشانی سرویس را بررسی کنید."
        )
        return
    history.append({"role": "assistant", "content": answer})
    admin_chat_histories[user_id] = [history[0]] + history[1:][-12:]
    await update.effective_message.reply_text(answer)


async def ask_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Members get a response only when they explicitly invoke /ask."""
    prompt = " ".join(context.args).strip()
    if not prompt:
        await update.effective_message.reply_text("برای فراخوانی صریح دستیار بنویسید: /ask پرسش شما")
        return
    if not AI_API_KEY:
        await update.effective_message.reply_text("سرویس هوش مصنوعی هنوز پیکربندی نشده است.")
        return
    try:
        answer = await ask_ai([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ])
        await update.effective_message.reply_text(answer)
    except Exception:
        logger.exception("Explicit member AI request failed")
        await update.effective_message.reply_text("فعلاً پاسخ‌گویی هوشمند در دسترس نیست. کمی بعد دوباره تلاش کنید.")


async def verify_telegram_connection(application: Application) -> None:
    identity = await application.bot.get_me()
    logger.info("Telegram connection verified for bot @%s", identity.username)
    service_ready.set()


def build_application() -> Application:
    if not BOT_TOKEN:
        raise RuntimeError("Bot token missing: set BOT_TOKEN or TELEGRAM_BOT_TOKEN.")
    if not ADMIN_IDS:
        raise RuntimeError("Admin ID missing: set ADMIN_IDS, ADMIN_ID, or ADMIN_USER_ID.")
    application = ApplicationBuilder().token(BOT_TOKEN).post_init(verify_telegram_connection).build()
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("panel", panel_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("draft", draft_command))
    application.add_handler(CommandHandler("pending", pending_command))
    application.add_handler(CommandHandler("approve", approve_command))
    application.add_handler(CommandHandler("cancel", cancel_command))
    application.add_handler(CommandHandler("search", search_command))
    application.add_handler(CommandHandler("ask", ask_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, admin_chat_handler))
    application.add_handler(CallbackQueryHandler(callback_handler))
    return application


def main():
    logger.info("Starting Rah-e-Hagh Bot...")
    start_health_server()
    application = build_application()
    logger.info("Rah-e-Hagh admin control bot is ready.")
    application.run_polling()


if __name__ == "__main__":
    main()
