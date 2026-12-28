import os
import html
import sqlite3
import threading
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# ============ CONFIG ============
BOT_TOKEN = os.getenv("BOT_TOKEN", "8975807512:AAECQIU3ZhHdeUVgpRFjtHMHAUKzIoUbyWc")
ADMIN_IDS = {8248049273}
ADMIN_USERNAMES = ["saifali2123", "saifali12478"]

CHANNEL_1_ID = -1005709373505
CHANNEL_1_LINK = "https://t.me/+er2n6R3c8rM3NThl"

CHANNEL_2_ID = -1005996829676
CHANNEL_2_LINK = "https://t.me/+AeOcjiUy6X5mNWQ1"

GROUP_ID = -1003862483348
GROUP_LINK = "https://t.me/numtoinfosaifalihff"

DEFAULT_API_URL = "https://dimpiiix-num-info.vercel.app/search/number?number=9709773488&key=dimpiiix"

# Persistent path for Back4App volume
DB = os.getenv("DB_PATH", "/app/data/bot.db")

# ✦ Stylish Buttons
ADMIN_PANEL_BTN = "✦ 🛡️ Admin Panel"
BACK_MENU_BTN = "✦ 🏠 Main Menu"
HELP_SUPPORT_BTN = "✦ 🆘 Help & Support"

ADMIN_BROADCAST = "✦ 📢 Broadcast"
ADMIN_BAN = "✦ 🚫 Ban User"
ADMIN_UNBAN = "✦ ✅ Unban User"
ADMIN_ADD = "✦ ➕ Add New Button"
ADMIN_CHANGE_API = "✦ 🔗 API Change"
ADMIN_STATUS = "✦ 📊 Status"

ADMIN_BUTTONS = {
    ADMIN_BROADCAST, ADMIN_BAN, ADMIN_UNBAN,
    ADMIN_ADD, ADMIN_CHANGE_API, ADMIN_STATUS,
    BACK_MENU_BTN
}

DIVIDER = "✦━━━━━━━━━━━━━━✦"
BOX_LINE = "━━━━━━━━━━━━━━━"


# ============ DB ============
def db():
    db_dir = os.path.dirname(DB)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    return sqlite3.connect(DB)


def init_db():
    con = db()
    cur = con.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY, banned INTEGER DEFAULT 0)")
    cur.execute("CREATE TABLE IF NOT EXISTS buttons(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, digits INTEGER)")
    cur.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    cur.execute("INSERT OR IGNORE INTO buttons(name, digits) VALUES('Number Information', 10)")
    con.commit()
    con.close()


def is_banned(uid):
    con = db(); cur = con.cursor()
    cur.execute("SELECT banned FROM users WHERE user_id=?", (uid,))
    row = cur.fetchone(); con.close()
    return bool(row and row[0] == 1)


def add_user(uid):
    con = db()
    con.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (uid,))
    con.commit(); con.close()


def set_ban(uid, val):
    con = db()
    con.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (uid,))
    con.execute("UPDATE users SET banned=? WHERE user_id=?", (val, uid))
    con.commit(); con.close()


def get_buttons():
    con = db(); cur = con.cursor()
    cur.execute("SELECT id, name, digits FROM buttons ORDER BY id")
    rows = cur.fetchall(); con.close()
    return rows


def save_button(name, digits):
    con = db()
    con.execute("INSERT OR REPLACE INTO buttons(name, digits) VALUES(?,?)", (name, digits))
    con.commit(); con.close()


def all_users():
    con = db(); cur = con.cursor()
    cur.execute("SELECT user_id FROM users WHERE banned=0")
    rows = [r[0] for r in cur.fetchall()]; con.close()
    return rows


def total_users():
    con = db(); cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    n = cur.fetchone()[0]; con.close()
    return n


def banned_users():
    con = db(); cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users WHERE banned=1")
    n = cur.fetchone()[0]; con.close()
    return n


def active_users():
    con = db(); cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users WHERE banned=0")
    n = cur.fetchone()[0]; con.close()
    return n


def buttons_count():
    con = db(); cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM buttons")
    n = cur.fetchone()[0]; con.close()
    return n


def get_api_url():
    con = db(); cur = con.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    cur.execute("SELECT value FROM settings WHERE key='api_url'")
    row = cur.fetchone(); con.close()
    return row[0] if row else DEFAULT_API_URL


def save_api_url(url):
    con = db()
    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    con.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('api_url', ?)", (url,))
    con.commit(); con.close()


def is_admin(uid):
    return uid in ADMIN_IDS


# ============ CHANNEL CHECK ============
async def is_member(bot, chat_id, user_id):
    try:
        m = await bot.get_chat_member(chat_id, user_id)
        if m.status in ("member", "administrator", "creator"):
            return True
        if m.status == "restricted":
            return bool(getattr(m, "is_member", False))
        return False
    except Exception:
        return False


async def required_joined(bot, user_id):
    if is_admin(user_id):
        return True
    c1 = await is_member(bot, CHANNEL_1_ID, user_id)
    c2 = await is_member(bot, CHANNEL_2_ID, user_id)
    return c1 and c2


# ============ KEYBOARDS ============
def join_keyboard():
    rows = [
        [InlineKeyboardButton("💎 Join Main Channel", url=CHANNEL_1_LINK)],
        [InlineKeyboardButton("⚡ Join Backup Channel", url=CHANNEL_2_LINK)],
        [InlineKeyboardButton("🌐 Join Group (Optional)", url=GROUP_LINK)],
        [InlineKeyboardButton("✅ Verify Access", callback_data="verify_join")],
    ]
    return InlineKeyboardMarkup(rows)


def main_keyboard(user_id=None):
    names = [name for _, name, _ in get_buttons()]
    kb = []
    for i in range(0, len(names), 2):
        row = []
        for n in names[i:i+2]:
            if n.startswith("✦ "):
                row.append(KeyboardButton(n))
            else:
                row.append(KeyboardButton(f"✦ 🔎 {n}"))
        kb.append(row)
    kb.append([KeyboardButton(HELP_SUPPORT_BTN)])
    if user_id is not None and is_admin(user_id):
        kb.append([KeyboardButton(ADMIN_PANEL_BTN)])
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)


def admin_keyboard():
    kb = [
        [KeyboardButton(ADMIN_BROADCAST), KeyboardButton(ADMIN_STATUS)],
        [KeyboardButton(ADMIN_BAN), KeyboardButton(ADMIN_UNBAN)],
        [KeyboardButton(ADMIN_ADD), KeyboardButton(ADMIN_CHANGE_API)],
        [KeyboardButton(BACK_MENU_BTN)],
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)


def help_keyboard():
    rows = []
    for u in ADMIN_USERNAMES:
        rows.append([InlineKeyboardButton(f"💬 @{u}", url=f"https://t.me/{u}")])
    rows.append([
        InlineKeyboardButton("📢 Main Channel", url=CHANNEL_1_LINK),
        InlineKeyboardButton("⚡ Backup Channel", url=CHANNEL_2_LINK),
    ])
    rows.append([InlineKeyboardButton("🌐 Official Group", url=GROUP_LINK)])
    return InlineKeyboardMarkup(rows)


def strip_btn_prefix(text):
    for p in ("✦ 🔎 ", "🔎 ", "✦ "):
        if text.startswith(p):
            return text[len(p):].strip()
    return text.strip()


# ============ API ============
def call_api(number):
    try:
        url = get_api_url()
        parsed = urlparse(url)
        qs = parse_qs(parsed.query, keep_blank_values=True)
        qs["number"] = [number]
        new_query = urlencode(qs, doseq=True)
        full_url = urlunparse(parsed._replace(query=new_query))

        r = requests.get(full_url, timeout=15)
        data = r.json()
        if data.get("status") != "success":
            return None
        results = data.get("result") or []
        if not results:
            return None
        return results
    except Exception:
        return None


def esc(v):
    return html.escape(str(v)) if v is not None else ""


def _get_aadhaar(r):
    return r.get("aadhar") or r.get("aadhaar")


# ============ CUTE RECORD FORMAT (Screenshot Style) ============
def format_record_chunks(results, limit=3800):
    chunks = []
    current = ""

    for i, r in enumerate(results, 1):
        lines = [
            BOX_LINE,
            f"✨ <b>RECORD #{i}</b>",
            BOX_LINE,
        ]

        if r.get("name"):
            lines.append(f"👤 <b>Name:</b>  {esc(r['name'])}")
        if r.get("fname"):
            lines.append(f"👨 <b>Father:</b>  {esc(r['fname'])}")
        if r.get("num"):
            lines.append(f"📱 <b>Number:</b>  {esc(r['num'])}")
        if r.get("alt"):
            lines.append(f"📞 <b>Alt No:</b>  {esc(r['alt'])}")

        aadhar_val = _get_aadhaar(r)
        if aadhar_val:
            lines.append(f"🆔 <b>Aadhaar:</b>  {esc(aadhar_val)}")
        if r.get("circle"):
            lines.append(f"📡 <b>Circle:</b>  {esc(r['circle'])}")
        if r.get("address"):
            lines.append(f"🏠 <b>Address:</b>  {esc(r['address'])}")
        if r.get("email"):
            lines.append(f"📧 <b>Email:</b>  {esc(r['email'])}")

        lines.append(BOX_LINE)

        block = "<blockquote>" + "\n".join(lines) + "</blockquote>"
        candidate = f"{current}\n\n{block}" if current else block

        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = block

    if current:
        chunks.append(current)

    return chunks


# ============ HANDLERS ============
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    add_user(uid)
    context.user_data["admin_state"] = None
    context.user_data["pending_button"] = None

    if is_banned(uid):
        await update.message.reply_text(
            f"{DIVIDER}\n🚫 <b>ACCESS DENIED</b>\n{DIVIDER}\n"
            "<blockquote>Aapka account ban kiya gaya hai.</blockquote>",
            parse_mode="HTML"
        )
        return

    if not await required_joined(context.bot, uid):
        msg = (
            f"✦ <b>ACCESS REQUIRED</b>\n{DIVIDER}\n\n"
            "<blockquote>"
            "📢 <b>Main Channel:</b> Mandatory\n"
            "⚡ <b>Backup Channel:</b> Mandatory\n"
            "🌐 <b>Group:</b> Optional"
            "</blockquote>\n\n"
            "Join karke niche <b>Verify Access</b> dabao ✨"
        )
        await update.message.reply_text(msg, parse_mode="HTML", reply_markup=join_keyboard())
        return

    msg = (
        f"✦ <b>WELCOME TO LOOKUP</b>\n{DIVIDER}\n\n"
        "<blockquote>"
        "✅ <b>Status:</b>   Verified\n"
        "⚡ <b>Mode:</b>     Instant Search\n"
        "🛡️ <b>Admin:</b>    " + ("Enabled" if is_admin(uid) else "Standard") +
        "</blockquote>\n\n"
        f"{DIVIDER}\n"
        "👇 Niche se service button select karo ✨"
    )
    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=main_keyboard(uid))


async def verify_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id

    if not await required_joined(context.bot, uid):
        await q.edit_message_text(
            f"{DIVIDER}\n❌ <b>NOT VERIFIED</b>\n{DIVIDER}\n"
            "<blockquote>Required channels join nahi hue.</blockquote>",
            parse_mode="HTML",
            reply_markup=join_keyboard()
        )
        return

    await q.edit_message_text(
        f"{DIVIDER}\n✅ <b>VERIFIED</b>\n{DIVIDER}\n"
        "<blockquote>Menu unlock ho gaya ✨</blockquote>",
        parse_mode="HTML"
    )
    await q.message.reply_text("🏠 <b>Main Menu</b>", parse_mode="HTML", reply_markup=main_keyboard(uid))


async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    context.user_data["admin_state"] = None
    if not is_admin(uid):
        await update.message.reply_text(
            f"{DIVIDER}\n⛔ <b>UNAUTHORIZED</b>\n{DIVIDER}\n"
            f"<blockquote>Aap admin nahi hain.\nYour ID: <code>{uid}</code></blockquote>",
            parse_mode="HTML"
        )
        return
    await update.message.reply_text(
        f"🛡️ <b>ADMIN CONTROL CENTER</b>\n{DIVIDER}\n"
        "<blockquote>Select an action below ✨</blockquote>",
        parse_mode="HTML",
        reply_markup=admin_keyboard()
    )


async def handle_admin_input(update, context, text):
    state = context.user_data.get("admin_state")

    if state == "broadcast":
        sent = 0
        for uid in all_users():
            try:
                await context.bot.send_message(
                    uid,
                    f"📣 <b>ANNOUNCEMENT</b>\n{DIVIDER}\n"
                    f"<blockquote>{html.escape(text)}</blockquote>",
                    parse_mode="HTML"
                )
                sent += 1
            except Exception:
                pass
        context.user_data["admin_state"] = None
        await update.message.reply_text(
            f"{DIVIDER}\n📢 <b>BROADCAST COMPLETE</b>\n{DIVIDER}\n"
            f"<blockquote>Delivered: <code>{sent}</code></blockquote>",
            parse_mode="HTML",
            reply_markup=admin_keyboard()
        )
        return

    if state == "ban":
        try:
            uid = int(text)
            set_ban(uid, 1)
            await update.message.reply_text(
                f"{DIVIDER}\n🚫 <b>USER BANNED</b>\n{DIVIDER}\n"
                f"<blockquote>ID: <code>{uid}</code></blockquote>",
                parse_mode="HTML"
            )
        except ValueError:
            await update.message.reply_text("⚠️ Valid numeric User ID bhejo.")
        context.user_data["admin_state"] = None
        await update.message.reply_text("🛡️ <b>Admin Panel</b>", parse_mode="HTML", reply_markup=admin_keyboard())
        return

    if state == "unban":
        try:
            uid = int(text)
            set_ban(uid, 0)
            await update.message.reply_text(
                f"{DIVIDER}\n✅ <b>USER UNBANNED</b>\n{DIVIDER}\n"
                f"<blockquote>ID: <code>{uid}</code></blockquote>",
                parse_mode="HTML"
            )
        except ValueError:
            await update.message.reply_text("⚠️ Valid numeric User ID bhejo.")
        context.user_data["admin_state"] = None
        await update.message.reply_text("🛡️ <b>Admin Panel</b>", parse_mode="HTML", reply_markup=admin_keyboard())
        return

    if state == "add_name":
        context.user_data["new_button_name"] = text.strip()
        context.user_data["admin_state"] = "add_digits"
        await update.message.reply_text(
            "🔢 <b>Digits Kitne Honge?</b>\n"
            "<blockquote>Example: <code>10</code> ya <code>12</code></blockquote>",
            parse_mode="HTML"
        )
        return

    if state == "add_digits":
        try:
            digits = int(text.strip())
            if digits <= 0:
                raise ValueError
            name = context.user_data.get("new_button_name")
            save_button(name, digits)
            context.user_data["admin_state"] = None
            await update.message.reply_text(
                f"{DIVIDER}\n➕ <b>BUTTON ADDED</b>\n{DIVIDER}\n"
                f"<blockquote>Name: <code>{html.escape(name)}</code>\n"
                f"Digits: <code>{digits}</code></blockquote>",
                parse_mode="HTML",
                reply_markup=admin_keyboard()
            )
        except ValueError:
            await update.message.reply_text("⚠️ Sirf positive number do, jaise <code>12</code>.", parse_mode="HTML")
        return

    if state == "change_api":
        new_url = text.strip()
        if not (new_url.startswith("http://") or new_url.startswith("https://")):
            await update.message.reply_text(
                "⚠️ URL <code>http://</code> ya <code>https://</code> se shuru hona chahiye.",
                parse_mode="HTML"
            )
            return
        save_api_url(new_url)
        context.user_data["admin_state"] = None
        await update.message.reply_text(
            f"{DIVIDER}\n🔗 <b>API UPDATED</b>\n{DIVIDER}\n"
            f"<blockquote><code>{html.escape(new_url)}</code></blockquote>",
            parse_mode="HTML",
            reply_markup=admin_keyboard()
        )
        return


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text.strip()
    add_user(uid)

    if is_banned(uid):
        await update.message.reply_text(
            "<blockquote>🚫 Aap ban hain.</blockquote>",
            parse_mode="HTML"
        )
        return

    if context.user_data.get("admin_state") and is_admin(uid):
        await handle_admin_input(update, context, text)
        return

    # ✦ Help & Support
    if text == HELP_SUPPORT_BTN:
        msg = (
            f"✦ <b>HELP & SUPPORT</b>\n{DIVIDER}\n\n"
            "<blockquote>"
            "📌 <b>How to Use:</b>\n"
            "1️⃣ Required channels join karo\n"
            "2️⃣ <b>Verify Access</b> dabao\n"
            "3️⃣ Service button select karo\n"
            "4️⃣ Number bhejo aur result paao\n\n"
            f"👤 <b>Admins:</b> {' • '.join('@'+u for u in ADMIN_USERNAMES)}\n"
            "💬 <b>Contact:</b> Neeche buttons se ✨"
            "</blockquote>"
        )
        await update.message.reply_text(msg, parse_mode="HTML", reply_markup=help_keyboard())
        return

    if is_admin(uid) and text == ADMIN_PANEL_BTN:
        context.user_data["pending_button"] = None
        await update.message.reply_text(
            f"🛡️ <b>ADMIN CONTROL CENTER</b>\n{DIVIDER}\n"
            "<blockquote>Manage users, buttons & API ✨</blockquote>",
            parse_mode="HTML",
            reply_markup=admin_keyboard()
        )
        return

    if is_admin(uid) and text in ADMIN_BUTTONS:
        if text == BACK_MENU_BTN:
            context.user_data["admin_state"] = None
            await update.message.reply_text("🏠 <b>Main Menu</b>", parse_mode="HTML", reply_markup=main_keyboard(uid))
        elif text == ADMIN_BROADCAST:
            context.user_data["admin_state"] = "broadcast"
            await update.message.reply_text("📢 Broadcast message bhejo.")
        elif text == ADMIN_BAN:
            context.user_data["admin_state"] = "ban"
            await update.message.reply_text("🚫 Ban karne wale user ka ID bhejo.")
        elif text == ADMIN_UNBAN:
            context.user_data["admin_state"] = "unban"
            await update.message.reply_text("✅ Unban karne wale user ka ID bhejo.")
        elif text == ADMIN_ADD:
            context.user_data["admin_state"] = "add_name"
            await update.message.reply_text("➕ Naye button ka naam bhejo.")
        elif text == ADMIN_CHANGE_API:
            context.user_data["admin_state"] = "change_api"
            current = get_api_url()
            await update.message.reply_text(
                f"🔗 <b>Current API</b>\n<blockquote><code>{html.escape(current)}</code></blockquote>\n\n"
                "Naya API URL bhejo.",
                parse_mode="HTML"
            )
        elif text == ADMIN_STATUS:
            msg = (
                f"✦ <b>BOT STATUS</b>\n{DIVIDER}\n\n"
                "<blockquote>"
                f"👥 <b>Total Users:</b>   <code>{total_users()}</code>\n"
                f"✅ <b>Active Users:</b>  <code>{active_users()}</code>\n"
                f"🚫 <b>Banned Users:</b>  <code>{banned_users()}</code>\n"
                f"🔘 <b>Total Buttons:</b> <code>{buttons_count()}</code>\n"
                f"🔗 <b>API:</b> <code>{html.escape(get_api_url())}</code>"
                "</blockquote>"
            )
            await update.message.reply_text(msg, parse_mode="HTML", reply_markup=admin_keyboard())
        return

    if not await required_joined(context.bot, uid):
        await update.message.reply_text(
            "<blockquote>⚠️ Pehle required channels join karo.</blockquote>",
            parse_mode="HTML",
            reply_markup=join_keyboard()
        )
        return

    clean_text = strip_btn_prefix(text)
    button_map = {name: digits for _, name, digits in get_buttons()}
    if clean_text in button_map:
        digits = button_map[clean_text]
        context.user_data["pending_button"] = clean_text
        context.user_data["pending_digits"] = digits
        await update.message.reply_text(
            f"✦ <b>{html.escape(clean_text)}</b>\n{DIVIDER}\n"
            f"<blockquote>{digits} digit ka number bhejo ✨</blockquote>",
            parse_mode="HTML"
        )
        return

    pending = context.user_data.get("pending_button")
    if pending:
        digits = context.user_data.get("pending_digits", 0)
        if not text.isdigit() or len(text) != digits:
            await update.message.reply_text(
                f"<blockquote>⚠️ Sirf <code>{digits}</code> digit ka number bhejo.</blockquote>",
                parse_mode="HTML"
            )
            return

        status_msg = await update.message.reply_text(
            f"✦ <b>SEARCH</b>\n{DIVIDER}\n"
            f"<blockquote>🔢 <b>Number:</b> <code>{esc(text)}</code>\n"
            f"⏳ <b>Status:</b> Fetching records...</blockquote>",
            parse_mode="HTML"
        )

        results = call_api(text)
        context.user_data["pending_button"] = None
        context.user_data["pending_digits"] = None

        if not results:
            await status_msg.edit_text(
                f"{DIVIDER}\n❌ <b>NO RECORDS FOUND</b>\n{DIVIDER}\n"
                f"<blockquote>🔢 <b>Number:</b> <code>{esc(text)}</code>\n"
                f"💡 <b>Note:</b> Try another number.</blockquote>",
                parse_mode="HTML"
            )
            return

        await status_msg.delete()

        header = (
            f"✦ <b>RESULT</b>\n{DIVIDER}\n"
            "<blockquote>"
            f"🔢 <b>Searched:</b> <code>{esc(text)}</code>\n"
            f"📊 <b>Total Records:</b> <code>{len(results)}</code>"
            "</blockquote>"
        )
        await update.message.reply_text(header, parse_mode="HTML")

        chunks = format_record_chunks(results)
        total_chunks = len(chunks)
        for idx, chunk in enumerate(chunks, 1):
            if total_chunks > 1:
                await update.message.reply_text(
                    f"📄 <b>Part {idx}/{total_chunks}</b>\n\n{chunk}",
                    parse_mode="HTML"
                )
            else:
                await update.message.reply_text(chunk, parse_mode="HTML")

        # ✦ Comeback Footer
        await update.message.reply_text(
            f"{DIVIDER}\n"
            "   ✦  <b>T H A N K S</b>  ✦\n"
            f"{DIVIDER}\n"
            "<blockquote>"
            "💫 <b>Aapka result kaisa laga?</b>\n"
            "🔁 Aur search karne ke liye button dabao\n"
            "🆘 Koi problem ho to Help & Support me aao\n\n"
            "🙏 <b>Comeback kaisa laga? 😎</b>"
            "</blockquote>",
            parse_mode="HTML",
            reply_markup=main_keyboard(uid)
        )
        return

    await update.message.reply_text(
        "👇 Button select karo ✨",
        reply_markup=main_keyboard(uid)
    )


# ============ HEALTH SERVER (For Back4App) ============
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        pass


def start_health_server():
    port = int(os.getenv("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()


def build_application():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CallbackQueryHandler(verify_join, pattern="^verify_join$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    return app


def main():
    start_health_server()
    app = build_application()
    print("✦ Bot chalu...")
    app.run_polling()


if __name__ == "__main__":
    main()
