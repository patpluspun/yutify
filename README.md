# Discord Local Radio Bot

A self-hosted, Dockerized Discord music bot that streams your local audio library (or `.m3u` playlist) into a dedicated voice channel. It sits in your target voice channel, automatically starts or resumes playback when someone joins, pauses when the channel empties, and provides interactive **Play/Pause**, **Skip**, **Shuffle**, and **Play Now** controls.

## Features
- **Automatic Voice Presence:** Joins your configured voice channel on startup, starts playing as soon as a listener enters, and pauses automatically when everyone leaves.
- **Metadata & Playlist Support:** Indexes ID3v2.4, Vorbis, and MP4 tags (`TITLE`, `ARTIST`, `ALBUM`, `DATE`) via `mutagen` (with automatic `YYYY-MM-DD_` filename prefix fallback), or loads tracks from an `.m3u` playlist.
- **Interactive Player UI:** Posts a **Now Playing** embed with recording date and clickable **Play/Pause**, **Skip**, and **Shuffle Queue** buttons in a designated text channel (including the voice channel's built-in text chat).
- **Interactive Search & Queue Commands:**
  - `!search <query>` — Search your library by artist, title, album, recording date (`YYYY-MM-DD`), or filename, with clickable **▶ 1 – ▶ 10** buttons for immediate playback.
  - `!play <query>` — Queue the top matching track to play next.
  - `!queue` — View the currently playing track and the next 10 upcoming tracks in rotation.
  - `!reload` — Re-scan your music folder or `.m3u` playlist without restarting the container.
- **Dockerized & Safe to Share:** Uses `.env` for all credentials, channel IDs, and local paths.

---

## Prerequisites
- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- A Discord account and a server where you have **Manage Server** permissions
- A local folder of audio files (`.mp3`, `.flac`, `.ogg`, `.wav`, `.m4a`, `.opus`)

---

## 1. Create the Discord Bot
1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**.
2. Open the **Bot** tab in the left sidebar:
   - Click **Reset Token** and copy your **Bot Token** (save this for your `.env` file).
   - *(Optional)* Toggle **Public Bot** **OFF** if you want to keep the bot private to your own servers.
   - Scroll down to **Privileged Gateway Intents** and enable both:
     - **Server Members Intent** *(required so the bot can detect when users join/leave the voice channel)*
     - **Message Content Intent** *(required for `!search`, `!play`, `!queue`, and `!reload` commands)*
   - Click **Save Changes**.
3. Open the **Installation** tab in the left sidebar:
   - Under **Installation Contexts**, ensure **Guild Install** is checked.
   - Under **Default Install Settings → Guild Install**, set **Scopes** to `bot` and select these **Permissions**:
     - `View Channels`
     - `Send Messages`
     - `Send Messages in Threads` *(required if using a voice channel's built-in text chat)*
     - `Embed Links`
     - `Connect`
     - `Speak`
     - `Use Voice Activity`
   - Click **Save Changes**, then copy the **Install Link** and open it in your browser to add the bot to your server.

---

## 2. Get Your Discord Channel IDs
1. In Discord, open **User Settings** (gear icon) → **Advanced** → toggle **Developer Mode** **ON**.
2. **Voice Channel ID (`VOICE_CHANNEL_ID`):** Right-click the voice channel where the bot should live and click **Copy Channel ID**.
3. **Control Text Channel ID (`CONTROL_TEXT_CHANNEL_ID`):** Right-click the text channel where you want the bot to post **Now Playing** cards and player buttons, then click **Copy Channel ID**.
   - You can use the **same ID as `VOICE_CHANNEL_ID`** to post player cards directly inside the voice channel's built-in text chat.
   - Leave blank if you do not want automatic Now Playing posts.

---

## 3. Configure & Run
1. Clone this repository and copy the example environment file:
   ```bash
   cp .env.example .env
   ```
2. Edit `.env` with your settings (**do not wrap values in quotes**):
   ```env
   DISCORD_TOKEN=your_bot_token_here
   VOICE_CHANNEL_ID=123456789012345678
   CONTROL_TEXT_CHANNEL_ID=123456789012345678
   HOST_MUSIC_DIR=/path/to/your/music/folder
   PLAYLIST_FILE=
   SHUFFLE_ON_START=true
   ```
   - `HOST_MUSIC_DIR`: Full path to your music folder on the host machine (mounted read-only into `/music` inside the container). Avoid symlinks pointing outside `HOST_MUSIC_DIR` (use hard links or real files).
   - `PLAYLIST_FILE`: *(Optional)* Path to an `.m3u` file relative to `HOST_MUSIC_DIR` (e.g., `playlists/chill.m3u`). If left blank, the bot indexes all audio files in `HOST_MUSIC_DIR` recursively.
3. Build and start the container:
   ```bash
   docker compose up -d --build
   ```
4. Verify it connected cleanly:
   ```bash
   docker compose logs -f
   ```

---

## Managing the Bot
- **Stop the bot:** `docker compose stop`
- **Start the bot:** `docker compose start`
- **Restart after code changes:** `docker compose up -d --build`
- **Reload newly added music:** Run `!reload` in any text channel the bot can read.

---

## Troubleshooting Notes
- **Voice Encryption (`davey`):** `discord.py==2.7.1` requires `davey>=0.1.0,<0.2.0` in `requirements.txt` for Discord's DAVE end-to-end voice encryption handshake. Newer `0.2.x` releases change key-derivation lifecycle calls and will cause silent audio.
- **Voice Channel Permissions:** Ensure the bot's role or user override on the target voice channel explicitly grants **Connect**, **Speak**, and **Use Voice Activity** (and **Send Messages in Threads** + **Embed Links** if using the voice channel's built-in chat).
