"""
generate_session.py
-------------------
Run this ONCE on your LOCAL machine to generate a StringSession token.
The token lets cloud servers authenticate as YOU without re-entering SMS codes.

Usage:
    pip install telethon
    python generate_session.py

Copy the printed STRING_SESSION value into your .env file or cloud env vars.
"""

from telethon.sync import TelegramClient
from telethon.sessions import StringSession
import os

print("=" * 60)
print("  Telegram Userbot — String Session Generator")
print("=" * 60)
print()

API_ID   = int(input("Enter your API_ID   (from my.telegram.org): ").strip())
API_HASH =     input("Enter your API_HASH (from my.telegram.org): ").strip()

print()
print("A Telegram login code will be sent to your account.")
print("Enter it when prompted.\n")

with TelegramClient(StringSession(), API_ID, API_HASH) as client:
    session_string = client.session.save()

print()
print("=" * 60)
print("  ✅  SUCCESS — Copy the value below into your .env file")
print("=" * 60)
print()
print(f"STRING_SESSION={session_string}")
print()
print("Keep this value SECRET. It grants full access to your account.")
