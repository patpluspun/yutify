FROM python:3.11-slim

# Install FFmpeg and Opus libraries for Discord voice
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg libopus0 && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py .

# Default configurable variables (override in docker-compose.yml or docker run)
ENV DISCORD_TOKEN="" \
    VOICE_CHANNEL_ID="" \
    CONTROL_TEXT_CHANNEL_ID="" \
    MUSIC_DIR="/music" \
    PLAYLIST_FILE="" \
    SHUFFLE_ON_START="true"

CMD ["python", "-u", "bot.py"]
