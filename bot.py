"""
bot.py — Telegram Userbot Core Engine
--------------------------------------
Runs under YOUR personal Telegram account.

Control the bot LIVE by sending commands to your own "Saved Messages" chat.

──────────────────────────────────────────
  📱 LIVE COMMANDS  (send to yourself)
──────────────────────────────────────────
  /help                    → Show all commands
  /status                  → Show current config
  /pause                   → Pause auto-replies
  /resume                  → Resume auto-replies

  /addsender @username     → Allow a sender
  /removesender @username  → Remove a sender
  /addchat @chat           → Allow a chat/group
  /removechat @chat        → Remove a chat/group

  /settime 9:00 21:00      → Set active hours (IST, 24h)
  /setreply Your message   → Change default reply text
  /setunavailable Your msg → Change outside-hours reply

  /keywords                → List all keyword replies
  /addkeyword word | reply → Add a keyword reply
  /removekeyword word      → Remove a keyword reply
──────────────────────────────────────────
"""

import asyncio
import json
import logging
import os
import random
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.types import User

# ─────────────────────────────────────────────────────────
#  Load environment variables
# ─────────────────────────────────────────────────────────
load_dotenv()

API_ID         = int(os.getenv("API_ID", "0"))
API_HASH       = os.getenv("API_HASH", "")
STRING_SESSION = os.getenv("STRING_SESSION", "")

IST = ZoneInfo("Asia/Kolkata")

# ─────────────────────────────────────────────────────────
#  ✏️  DEFAULT CONFIGURATION  (also editable live via commands)
# ─────────────────────────────────────────────────────────

# Only messages FROM these @usernames trigger a reply. Empty = ALL senders.
ALLOWED_SENDERS: list[str] = [
    # "@alice",
    # "@bob_trader",
]

# Only messages IN these chats are processed. Empty = ALL chats.
ALLOWED_CHATS: list[str | int] = [
    # "@mychannel",
    # "@mygroup",
]

# Active IST hours (24-hour format)
ACTIVE_START_HOUR, ACTIVE_START_MINUTE = 9,  0   # 9:00 AM IST
ACTIVE_END_HOUR,   ACTIVE_END_MINUTE   = 21, 0   # 9:00 PM IST

# Keyword → Reply mapping  (case-insensitive)
KEYWORD_REPLIES: dict[str, str] = {
    "hello":     "Hey there! 👋 I'll get back to you shortly.",
    "hi":        "Hi! 😊 Give me a moment.",
    "help":      "Sure, I'll help! What do you need?",
    "price":     "I'll send you the pricing details shortly.",
    "invoice":   "I'll send you the invoice right away!",
    "available": "Let me check my schedule and get back to you.",
}

DEFAULT_REPLY = (
    "Thanks for reaching out! 🙏 "
    "I'm a bit busy right now — I'll get back to you as soon as possible."
)

UNAVAILABLE_REPLY = (
    "🕐 I'm currently unavailable right now.\n"
    "I'll get back to you during my active hours (9 AM – 9 PM IST). 🙏"
)

REPLY_DELAY_MIN  = 3
REPLY_DELAY_MAX  = 8
COOLDOWN_SECONDS = 30

# Scheduled messages — (hour_IST, minute_IST, chat, text)
SCHEDULED_MESSAGES: list[tuple[int, int, str | int, str]] = [
    # (9, 0, "me", "🌅 Good morning!"),
]

# ─────────────────────────────────────────────────────────
#  Persistence — config.json
# ─────────────────────────────────────────────────────────
# If running in Docker, CONFIG_PATH=/app/data/config.json (mounted volume).
# Locally, falls back to the same directory as bot.py.
CONFIG_FILE = Path(os.getenv("CONFIG_PATH", str(Path(__file__).parent / "config.json")))

def load_config():
    """Load saved config from config.json and override the defaults above."""
    global ALLOWED_SENDERS, ALLOWED_CHATS, KEYWORD_REPLIES
    global DEFAULT_REPLY, UNAVAILABLE_REPLY
    global ACTIVE_START_HOUR, ACTIVE_START_MINUTE, ACTIVE_END_HOUR, ACTIVE_END_MINUTE
    if not CONFIG_FILE.exists():
        return
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        ALLOWED_SENDERS      = data.get("allowed_senders",   ALLOWED_SENDERS)
        ALLOWED_CHATS        = data.get("allowed_chats",     ALLOWED_CHATS)
        KEYWORD_REPLIES      = data.get("keyword_replies",   KEYWORD_REPLIES)
        DEFAULT_REPLY        = data.get("default_reply",     DEFAULT_REPLY)
        UNAVAILABLE_REPLY    = data.get("unavailable_reply", UNAVAILABLE_REPLY)
        ACTIVE_START_HOUR    = data.get("active_start_hour",   ACTIVE_START_HOUR)
        ACTIVE_START_MINUTE  = data.get("active_start_minute", ACTIVE_START_MINUTE)
        ACTIVE_END_HOUR      = data.get("active_end_hour",     ACTIVE_END_HOUR)
        ACTIVE_END_MINUTE    = data.get("active_end_minute",   ACTIVE_END_MINUTE)
        log.info(f"💾  Config loaded from {CONFIG_FILE}")
    except Exception as ex:
        log.warning(f"⚠️  Could not load config.json: {ex}")

def save_config():
    """Persist current runtime config to config.json."""
    data = {
        "allowed_senders":    ALLOWED_SENDERS,
        "allowed_chats":      ALLOWED_CHATS,
        "keyword_replies":    KEYWORD_REPLIES,
        "default_reply":      DEFAULT_REPLY,
        "unavailable_reply":  UNAVAILABLE_REPLY,
        "active_start_hour":  ACTIVE_START_HOUR,
        "active_start_minute":ACTIVE_START_MINUTE,
        "active_end_hour":    ACTIVE_END_HOUR,
        "active_end_minute":  ACTIVE_END_MINUTE,
    }
    CONFIG_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info(f"💾  Config saved to {CONFIG_FILE}")

# ─────────────────────────────────────────────────────────
#  Runtime state  (modified live by commands)
# ─────────────────────────────────────────────────────────
_bot_paused          = False
_recent_replies: dict[int, float] = {}
_resolved_sender_ids: set[int]    = set()
_resolved_chat_ids:   set[int]    = set()
_my_id: int | None                = None  # filled at startup

# ─────────────────────────────────────────────────────────
#  Logging
# ─────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
log = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────
#  Telethon client
# ─────────────────────────────────────────────────────────
client = TelegramClient(StringSession(STRING_SESSION), API_ID, API_HASH)

# Port for the health-check HTTP server (Render sets PORT automatically)
HEALTH_PORT = int(os.getenv("PORT", "10000"))


# ─────────────────────────────────────────────────────────
#  Health-check HTTP server (keeps Render / any free host alive)
# ─────────────────────────────────────────────────────────

async def health_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    """Minimal HTTP handler — replies 200 OK to any request."""
    try:
        await reader.read(1024)   # consume the request
    except Exception:
        pass
    response = (
        b"HTTP/1.1 200 OK\r\n"
        b"Content-Type: text/plain\r\n"
        b"Content-Length: 2\r\n"
        b"\r\n"
        b"OK"
    )
    writer.write(response)
    await writer.drain()
    writer.close()


async def run_health_server():
    """Start a lightweight TCP/HTTP server on HEALTH_PORT."""
    server = await asyncio.start_server(health_handler, "0.0.0.0", HEALTH_PORT)
    log.info(f"🟢  Health-check server listening on port {HEALTH_PORT}")
    async with server:
        await server.serve_forever()


# ─────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────

def is_within_active_hours() -> bool:
    now = datetime.now(IST)
    start = now.replace(hour=ACTIVE_START_HOUR, minute=ACTIVE_START_MINUTE, second=0, microsecond=0)
    end   = now.replace(hour=ACTIVE_END_HOUR,   minute=ACTIVE_END_MINUTE,   second=0, microsecond=0)
    return start <= now < end


def build_reply(text: str) -> str:
    lower = text.lower()
    for keyword, response in KEYWORD_REPLIES.items():
        if keyword in lower:
            return response
    return DEFAULT_REPLY


async def resolve_ids():
    """Resolve @usernames to numeric IDs at startup."""
    global _resolved_sender_ids, _resolved_chat_ids
    for username in ALLOWED_SENDERS:
        try:
            e = await client.get_entity(username)
            _resolved_sender_ids.add(e.id)
            log.info(f"    ✅  Sender {username} → {e.id}")
        except Exception as ex:
            log.warning(f"    ⚠️  Could not resolve sender {username}: {ex}")
    for chat in ALLOWED_CHATS:
        if isinstance(chat, int):
            _resolved_chat_ids.add(chat)
        else:
            try:
                e = await client.get_entity(chat)
                _resolved_chat_ids.add(e.id)
                log.info(f"    ✅  Chat {chat} → {e.id}")
            except Exception as ex:
                log.warning(f"    ⚠️  Could not resolve chat {chat}: {ex}")


# ─────────────────────────────────────────────────────────
#  COMMAND PANEL — listens to YOUR own Saved Messages
# ─────────────────────────────────────────────────────────

async def send_me(text: str):
    """Send a message to your own Saved Messages."""
    await client.send_message("me", text)


@client.on(events.NewMessage(outgoing=True))
async def handle_command(event: events.NewMessage.Event):
    """
    Handles commands YOU send to yourself (Saved Messages).
    Outgoing messages to any other chat are ignored.
    """
    global _bot_paused, DEFAULT_REPLY, UNAVAILABLE_REPLY
    global ACTIVE_START_HOUR, ACTIVE_START_MINUTE, ACTIVE_END_HOUR, ACTIVE_END_MINUTE

    # Only process messages sent to Saved Messages (yourself)
    if event.chat_id != _my_id:
        return

    text = (event.raw_text or "").strip()
    if not text.startswith("/"):
        return

    parts = text.split(None, 2)
    cmd   = parts[0].lower()

    # ── /help ─────────────────────────────────────────────
    if cmd == "/help":
        await send_me(
            "🤖 **Userbot Command Panel**\n\n"
            "`/status`                   → Current config\n"
            "`/pause`                    → Pause auto-replies\n"
            "`/resume`                   → Resume auto-replies\n\n"
            "`/listchats`                → List all groups/channels with IDs\n"
            "`/findchat name`            → Find a chat by display name\n\n"
            "`/addsender @user`          → Allow a sender\n"
            "`/removesender @user`       → Remove a sender\n"
            "`/addchat @chat or ID`      → Allow a chat (use ID for private)\n"
            "`/removechat @chat or ID`   → Remove a chat\n\n"
            "`/settime 9:00 21:00`       → Set active IST hours\n"
            "`/setreply Your message`    → Change default reply\n"
            "`/setunavailable Your msg`  → Change out-of-hours reply\n\n"
            "`/keywords`                 → List keyword replies\n"
            "`/addkeyword word | reply`  → Add keyword reply\n"
            "`/removekeyword word`       → Remove keyword reply"
        )

    # ── /status ───────────────────────────────────────────
    elif cmd == "/status":
        now_ist = datetime.now(IST)
        senders = list(_resolved_sender_ids) or ["ALL"]
        chats   = list(_resolved_chat_ids)   or ["ALL"]
        state   = "⏸️ PAUSED" if _bot_paused else "▶️ ACTIVE"
        in_hours = "✅ YES" if is_within_active_hours() else "❌ NO (outside hours)"
        await send_me(
            f"📊 **Bot Status**\n\n"
            f"State     : {state}\n"
            f"Time (IST): {now_ist.strftime('%H:%M')} — in active window? {in_hours}\n"
            f"Window    : {ACTIVE_START_HOUR:02d}:{ACTIVE_START_MINUTE:02d} – {ACTIVE_END_HOUR:02d}:{ACTIVE_END_MINUTE:02d} IST\n\n"
            f"Allowed senders : {senders}\n"
            f"Allowed chats   : {chats}\n\n"
            f"Default reply:\n_{DEFAULT_REPLY}_\n\n"
            f"Unavailable reply:\n_{UNAVAILABLE_REPLY}_"
        )

    # ── /pause ────────────────────────────────────────────
    elif cmd == "/pause":
        _bot_paused = True
        await send_me("⏸️ Bot **paused**. No auto-replies will be sent.")

    # ── /resume ───────────────────────────────────────────
    elif cmd == "/resume":
        _bot_paused = False
        await send_me("▶️ Bot **resumed**. Auto-replies are active again.")

    # ── /listchats ────────────────────────────────────────
    elif cmd == "/listchats":
        await send_me("⏳ Fetching your chats… (this may take a few seconds)")
        lines = []
        async for dialog in client.iter_dialogs():
            entity = dialog.entity
            name   = dialog.name or "(no name)"
            cid    = entity.id
            # Groups and channels have negative IDs or use access_hash
            from telethon.tl.types import Channel, Chat as TGChat
            if isinstance(entity, Channel):
                ctype = "📢 Channel" if entity.broadcast else "👥 Group"
                cid_display = f"-100{entity.id}"
            elif isinstance(entity, TGChat):
                ctype = "👥 Group"
                cid_display = str(-entity.id)
            else:
                ctype = "👤 DM"
                cid_display = str(entity.id)
            username_part = f" (@{entity.username})" if getattr(entity, 'username', None) else " (no @username)"
            lines.append(f"{ctype} | `{cid_display}` | **{name}**{username_part}")
            if len(lines) >= 30:   # cap at 30 to avoid huge messages
                break
        if lines:
            chunks = [lines[i:i+15] for i in range(0, len(lines), 15)]
            for chunk in chunks:
                await send_me("📋 **Your Chats:**\n\n" + "\n".join(chunk))
        else:
            await send_me("No chats found.")

    # ── /findchat <name> ──────────────────────────────────
    elif cmd == "/findchat" and len(parts) >= 2:
        search = text[len("/findchat"):].strip().lower()
        await send_me(f"🔍 Searching for chats matching: **{search}**…")
        found = []
        async for dialog in client.iter_dialogs():
            if search in (dialog.name or "").lower():
                entity = dialog.entity
                from telethon.tl.types import Channel, Chat as TGChat
                if isinstance(entity, Channel):
                    ctype = "📢 Channel" if entity.broadcast else "👥 Group"
                    cid_display = f"-100{entity.id}"
                elif isinstance(entity, TGChat):
                    ctype = "👥 Group"
                    cid_display = str(-entity.id)
                else:
                    ctype = "👤 DM"
                    cid_display = str(entity.id)
                username_part = f" (@{entity.username})" if getattr(entity, 'username', None) else ""
                found.append(
                    f"{ctype} | `{cid_display}` | **{dialog.name}**{username_part}\n"
                    f"  → To allow: `/addchat {cid_display}`"
                )
        if found:
            await send_me("✅ **Found:**\n\n" + "\n\n".join(found))
        else:
            await send_me(f"❌ No chat found matching **{search}**.\nTry `/listchats` to see all.")

    # ── /addsender @username ──────────────────────────────
    elif cmd == "/addsender" and len(parts) >= 2:
        username = parts[1]
        try:
            entity = await client.get_entity(username)
            _resolved_sender_ids.add(entity.id)
            ALLOWED_SENDERS.append(username)
            save_config()
            await send_me(f"✅ Sender **{username}** (ID: `{entity.id}`) added to allow-list.")
        except Exception as ex:
            await send_me(f"❌ Could not find user `{username}`: {ex}")

    # ── /removesender @username ───────────────────────────
    elif cmd == "/removesender" and len(parts) >= 2:
        username = parts[1]
        try:
            entity = await client.get_entity(username)
            _resolved_sender_ids.discard(entity.id)
            if username in ALLOWED_SENDERS:
                ALLOWED_SENDERS.remove(username)
            save_config()
            await send_me(f"🗑️ Sender **{username}** removed from allow-list.")
        except Exception as ex:
            await send_me(f"❌ Could not find user `{username}`: {ex}")

    # ── /addchat @chat or numeric ID ─────────────────────
    elif cmd == "/addchat" and len(parts) >= 2:
        target = parts[1]
        try:
            if target.lstrip('-').isdigit():
                chat_id_int = int(target)
                _resolved_chat_ids.add(chat_id_int)
                ALLOWED_CHATS.append(chat_id_int)
                save_config()
                await send_me(f"✅ Chat ID `{target}` added to allow-list.")
            else:
                entity = await client.get_entity(target)
                _resolved_chat_ids.add(entity.id)
                ALLOWED_CHATS.append(target)
                save_config()
                await send_me(f"✅ Chat **{target}** (ID: `{entity.id}`) added to allow-list.")
        except Exception as ex:
            await send_me(f"❌ Could not add chat `{target}`: {ex}")

    # ── /removechat @chat or numeric ID ──────────────────
    elif cmd == "/removechat" and len(parts) >= 2:
        target = parts[1]
        try:
            if target.lstrip('-').isdigit():
                chat_id_int = int(target)
                _resolved_chat_ids.discard(chat_id_int)
                if chat_id_int in ALLOWED_CHATS:
                    ALLOWED_CHATS.remove(chat_id_int)
                save_config()
                await send_me(f"🗑️ Chat ID `{target}` removed from allow-list.")
            else:
                entity = await client.get_entity(target)
                _resolved_chat_ids.discard(entity.id)
                if target in ALLOWED_CHATS:
                    ALLOWED_CHATS.remove(target)
                save_config()
                await send_me(f"🗑️ Chat **{target}** removed from allow-list.")
        except Exception as ex:
            await send_me(f"❌ Could not remove chat `{target}`: {ex}")

    # ── /settime 9:00 21:00 ───────────────────────────────
    elif cmd == "/settime" and len(parts) >= 3:
        try:
            sh, sm = map(int, parts[1].split(":"))
            eh, em = map(int, parts[2].split(":"))
            ACTIVE_START_HOUR, ACTIVE_START_MINUTE = sh, sm
            ACTIVE_END_HOUR,   ACTIVE_END_MINUTE   = eh, em
            save_config()
            await send_me(
                f"✅ Active window updated: **{sh:02d}:{sm:02d} – {eh:02d}:{em:02d} IST**"
            )
        except Exception:
            await send_me("❌ Invalid format. Use: `/settime 9:00 21:00`")

    # ── /setreply <message> ───────────────────────────────
    elif cmd == "/setreply" and len(parts) >= 2:
        DEFAULT_REPLY = text[len("/setreply"):].strip()
        save_config()
        await send_me(f"✅ Default reply updated:\n_{DEFAULT_REPLY}_")

    # ── /setunavailable <message> ─────────────────────────
    elif cmd == "/setunavailable" and len(parts) >= 2:
        UNAVAILABLE_REPLY = text[len("/setunavailable"):].strip()
        save_config()
        await send_me(f"✅ Unavailable reply updated:\n_{UNAVAILABLE_REPLY}_")

    # ── /keywords ─────────────────────────────────────────
    elif cmd == "/keywords":
        if not KEYWORD_REPLIES:
            await send_me("📭 No keyword replies configured.")
        else:
            lines = "\n".join(f"  `{k}` → {v}" for k, v in KEYWORD_REPLIES.items())
            await send_me(f"🔑 **Keyword Replies:**\n\n{lines}")

    # ── /addkeyword word | reply ──────────────────────────
    elif cmd == "/addkeyword" and len(parts) >= 2:
        body = text[len("/addkeyword"):].strip()
        if "|" not in body:
            await send_me("❌ Format: `/addkeyword word | your reply text`")
        else:
            kw, reply = body.split("|", 1)
            KEYWORD_REPLIES[kw.strip().lower()] = reply.strip()
            await send_me(f"✅ Keyword **{kw.strip()}** → _{reply.strip()}_")

    # ── /removekeyword word ───────────────────────────────
    elif cmd == "/removekeyword" and len(parts) >= 2:
        kw = parts[1].lower().strip()
        if kw in KEYWORD_REPLIES:
            del KEYWORD_REPLIES[kw]
            await send_me(f"🗑️ Keyword **{kw}** removed.")
        else:
            await send_me(f"❌ Keyword `{kw}` not found.")

    else:
        await send_me(f"❓ Unknown command: `{cmd}`\nSend `/help` to see all commands.")


# ─────────────────────────────────────────────────────────
#  Event handler: incoming messages
# ─────────────────────────────────────────────────────────
@client.on(events.NewMessage(incoming=True))
async def handle_incoming(event: events.NewMessage.Event):
    """Fired whenever YOU receive a new message."""

    # Don't reply to yourself (Saved Messages)
    if event.chat_id == _my_id:
        return

    if _bot_paused:
        return

    sender = await event.get_sender()
    if not isinstance(sender, User) or sender.bot:
        return

    sender_id   = sender.id
    chat_id     = event.chat_id
    sender_name = f"{sender.first_name or ''} {sender.last_name or ''}".strip() or f"ID:{sender_id}"

    # ── Filter 1: Allowed senders ──────────────────────────
    if _resolved_sender_ids and sender_id not in _resolved_sender_ids:
        log.info(f"⛔  Sender {sender_name} not in allow-list — skipped.")
        return

    # ── Filter 2: Allowed chats ────────────────────────────
    if _resolved_chat_ids and chat_id not in _resolved_chat_ids:
        log.info(f"⛔  Chat {chat_id} not in allow-list — skipped.")
        return

    # ── Filter 3: Cooldown ─────────────────────────────────
    loop_time = asyncio.get_event_loop().time()
    if loop_time - _recent_replies.get(chat_id, 0) < COOLDOWN_SECONDS:
        log.info(f"⏱️  Cooldown active for chat {chat_id} — skipped.")
        return

    log.info(f"📩  {sender_name} ({sender_id}) in chat {chat_id}: {event.text[:80]!r}")

    # ── Filter 4: Time window ──────────────────────────────
    if not is_within_active_hours():
        now_ist = datetime.now(IST)
        log.info(f"🌙  Outside active hours ({now_ist.strftime('%H:%M IST')}) — silently ignored.")
        return

    # ── Build and send reply ───────────────────────────────
    reply_text = build_reply(event.text or "")
    delay = random.uniform(REPLY_DELAY_MIN, REPLY_DELAY_MAX)
    log.info(f"⏳  Waiting {delay:.1f}s…")
    await asyncio.sleep(delay)

    await event.reply(reply_text)
    _recent_replies[chat_id] = asyncio.get_event_loop().time()
    log.info(f"✅  Replied to {sender_name}: {reply_text[:60]!r}")


# ─────────────────────────────────────────────────────────
#  Scheduler: recurring messages (IST-based)
# ─────────────────────────────────────────────────────────
async def scheduler_loop():
    fired_today: set[tuple[int, int]] = set()
    while True:
        now_ist = datetime.now(IST)
        slot = (now_ist.hour, now_ist.minute)
        for hour, minute, chat_id, message in SCHEDULED_MESSAGES:
            if (hour, minute) == slot and slot not in fired_today:
                try:
                    await client.send_message(chat_id, message)
                    fired_today.add(slot)
                    log.info(f"📤  Scheduled message sent to {chat_id}")
                except Exception as ex:
                    log.error(f"Scheduler error: {ex}")
        if now_ist.hour == 0 and now_ist.minute == 0:
            fired_today.clear()
        await asyncio.sleep(60)


# ─────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────
async def main():
    global _my_id

    if not API_ID or not API_HASH or not STRING_SESSION:
        raise RuntimeError("Missing credentials! Check your .env file.")

    log.info("🚀  Starting Telegram Userbot…")
    await client.start()

    me = await client.get_me()
    _my_id = me.id
    log.info(f"✅  Logged in as: {me.first_name} (@{me.username}) — ID: {me.id}")

    # Load persisted config BEFORE resolving IDs
    load_config()
    await resolve_ids()

    now_ist = datetime.now(IST)
    log.info(f"🕐  IST: {now_ist.strftime('%H:%M')} | Window: "
             f"{ACTIVE_START_HOUR:02d}:{ACTIVE_START_MINUTE:02d}–{ACTIVE_END_HOUR:02d}:{ACTIVE_END_MINUTE:02d}")
    log.info(f"👤  Senders: {ALLOWED_SENDERS or 'ALL'}  |  💬 Chats: {ALLOWED_CHATS or 'ALL'}")

    if SCHEDULED_MESSAGES:
        asyncio.create_task(scheduler_loop())

    # Send a startup notice to Saved Messages
    await send_me(
        f"🤖 **Userbot started!**\n"
        f"Logged in as: {me.first_name}\n"
        f"Active: {ACTIVE_START_HOUR:02d}:{ACTIVE_START_MINUTE:02d} – {ACTIVE_END_HOUR:02d}:{ACTIVE_END_MINUTE:02d} IST\n\n"
        f"Send `/help` to see all live commands."
    )

    log.info("👂  Listening… | Send /help to Saved Messages to control the bot.")

    # Run the Telegram bot AND the health-check server concurrently
    await asyncio.gather(
        client.run_until_disconnected(),
        run_health_server(),
    )


if __name__ == "__main__":
    asyncio.run(main())
