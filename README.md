# 🤖 Telegram Userbot

A personal Telegram automation bot that runs under **your own account** — auto-replies to messages, filters specific senders and chats, respects active hours, and is fully controllable via Telegram itself (no terminal needed after launch).

---

## ✨ Features

| Feature | Description |
|---|---|
| 📩 **Auto-Reply** | Automatically replies to incoming messages on your behalf |
| 👤 **Sender Filter** | Only react to messages from specific people |
| 💬 **Chat Filter** | Only monitor specific groups / channels / DMs |
| 🕐 **Time Window** | Silent outside your active IST hours |
| 🔑 **Keyword Replies** | Custom replies based on message keywords |
| 📱 **Live Control** | Change all settings via Saved Messages in Telegram |
| 💾 **Persistence** | All settings survive restarts via `config.json` |
| 📅 **Scheduler** | Send recurring messages at set IST times |
| 🐳 **Docker Ready** | One-command deployment anywhere |
| 🟢 **Keep-Alive** | Built-in health-check server for Render/cloud hosting |

---

## ⚠️ Important Warning

This is a **userbot** — it operates as *you*, not a bot account. Telegram enforces strict anti-spam rules:

- Do **not** use it to message strangers aggressively
- Keep reply delays realistic (3–8 seconds by default)
- Do **not** share your `STRING_SESSION` with anyone — it grants full access to your account
- Violations can result in a **permanent ban** of your phone number

---

## 📁 Project Structure

```
TelegramUserbot/
├── bot.py                  ← Main engine
├── generate_session.py     ← Run once locally to get STRING_SESSION
├── requirements.txt        ← Python dependencies
├── Dockerfile              ← Docker container definition
├── docker-compose.yml      ← Docker Compose config
├── .env.example            ← Template for credentials
├── .env                    ← Your real credentials (never commit this)
├── .gitignore
└── .dockerignore
```

---

## 🚀 Quick Start

### Step 1 — Get API Credentials

1. Go to **[my.telegram.org](https://my.telegram.org)** and log in with your phone number
2. Click **API development tools** → Create new application
3. Copy your **`api_id`** (integer) and **`api_hash`** (string)

### Step 2 — Generate String Session (run once locally)

```bash
pip install -r requirements.txt
python generate_session.py
```

Enter your API credentials when prompted. Telegram sends a code to your app — enter it. The script prints your `STRING_SESSION`.

### Step 3 — Configure `.env`

```bash
cp .env.example .env
```

Edit `.env`:

```env
API_ID=12345678
API_HASH=abcdef1234567890abcdef1234567890
STRING_SESSION=1BVtsO...   # long string from Step 2
```

### Step 4 — Run

**Locally:**
```bash
python bot.py
```

**With Docker:**
```bash
docker compose up -d
```

---

## 📱 Live Control via Saved Messages

Once running, open **Saved Messages** in Telegram (message yourself) and use these commands — **no restart required**:

### General
| Command | Description |
|---|---|
| `/help` | Show all commands |
| `/status` | Show current config |
| `/pause` | Pause auto-replies |
| `/resume` | Resume auto-replies |

### Filters
| Command | Description |
|---|---|
| `/addsender @username` | Only reply to this person |
| `/removesender @username` | Remove from allowed senders |
| `/addchat @chat` or `/addchat -100XXXXXXXXX` | Only monitor this chat |
| `/removechat @chat` | Remove from allowed chats |

### Discover Chats (for private groups with no @username)
| Command | Description |
|---|---|
| `/listchats` | List all your groups/channels with IDs |
| `/findchat name` | Search a chat by its display name |

### Replies
| Command | Description |
|---|---|
| `/setreply Your message` | Change default auto-reply |
| `/settime 9:00 21:00` | Change active IST hours |
| `/setunavailable Your msg` | Change out-of-hours reply *(currently disabled)* |

### Keywords
| Command | Description |
|---|---|
| `/keywords` | List all keyword replies |
| `/addkeyword word \| reply` | Add a keyword reply |
| `/removekeyword word` | Remove a keyword reply |

---

## ⚙️ Default Configuration

Edit these values in `bot.py` before first run (or change live via commands):

```python
# Only reply to these senders (@usernames). Empty = ALL.
ALLOWED_SENDERS = []

# Only monitor these chats. Empty = ALL.
ALLOWED_CHATS = []

# Active hours in IST (24-hour format)
ACTIVE_START_HOUR, ACTIVE_START_MINUTE = 9, 0    # 9:00 AM
ACTIVE_END_HOUR,   ACTIVE_END_MINUTE   = 21, 0   # 9:00 PM

# Human-like reply delay range (seconds)
REPLY_DELAY_MIN = 3
REPLY_DELAY_MAX = 8
```

---

## 🐳 Docker Deployment

```bash
# Build and start
docker compose up -d

# View logs
docker compose logs -f

# Stop
docker compose down

# Rebuild after code changes
docker compose up -d --build
```

Config changes (via `/addchat` etc.) are persisted in a Docker named volume — survives container restarts and rebuilds.

---

## ☁️ Deploying to Render

1. Push this repo to GitHub (`.env` stays local)
2. Go to [render.com](https://render.com) → New → **Web Service**
3. Connect your GitHub repo
4. Set:
   - **Environment:** Docker
   - **Health Check Path:** `/`
5. Add environment variables in Render dashboard:
   - `API_ID`
   - `API_HASH`
   - `STRING_SESSION`
6. Deploy

> **Tip:** Use **Background Worker** instead of Web Service on Render — it has no inactivity timeout and doesn't need the health check server.

The built-in health-check server runs on port `10000` to keep free-tier web services alive.

---

## 📦 Dependencies

```
telethon        # Telegram MTProto client
python-dotenv   # Load .env file
```

Install: `pip install -r requirements.txt`

---

## 🔒 Security

- **Never** commit `.env` or `config.json` to Git — both are in `.gitignore`
- **Never** share your `STRING_SESSION` — it is equivalent to your Telegram password
- If you suspect your session is compromised, terminate it at **Settings → Devices** in Telegram

---

## 📄 License

MIT — use freely, at your own risk.
