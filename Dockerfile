# ─────────────────────────────────────────────────────────
#  Dockerfile — Telegram Userbot
# ─────────────────────────────────────────────────────────

# Use slim Python image for a smaller footprint
FROM python:3.11-slim

# Set timezone to IST so time-window logic works correctly inside the container
ENV TZ=Asia/Kolkata
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && \
    ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && \
    echo $TZ > /etc/timezone && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install dependencies first (cached layer — only rebuilds if requirements change)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY bot.py .
COPY generate_session.py .

# Create a directory for persistent config (will be mounted as a volume)
RUN mkdir -p /app/data

# config.json is stored inside /app/data so it survives container restarts
ENV CONFIG_PATH=/app/data/config.json

# Expose health-check port (Render uses PORT env var, defaults to 10000)
EXPOSE 10000

# Run the bot
CMD ["python", "bot.py"]
