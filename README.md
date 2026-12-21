# Discord Local Radio Bot

A self-hosted, Dockerized Discord music bot that streams your local audio library (or `.m3u` playlist) into a dedicated voice channel. It sits deafened in your target voice channel, automatically starts or resumes playback when someone joins, pauses when the channel empties, and provides interactive **Play/Pause**, **Skip**, and **Shuffle** controls.

## Features
- **Automatic Voice Presence:** Joins your configured voice channel on startup, starts playing as soon as a listener enters, and pauses automatically when everyone leaves.
- **Metadata & Playlist Support:** Indexes ID3, Vorbis, and MP4 tags (`TITLE`, `ARTIST`, `ALBUM`) via `mutagen`, or loads tracks from an `.m3u` playlist.
- **Interactive Player UI:** Posts a **Now Playing** embed with clickable **Play/Pause**, **Skip**, and **Shuffle Queue** buttons in a designated text channel.
- **Text Commands:**
  - `!search <query>` — Search your library by artist, title, album, or filename.
  - `!play <query>` — Queue the top matching track to play next.
  - `!reload` — Re-scan your music folder or `.m3u` playlist without restarting the container.
- **Dockerized & Safe to Share:** Uses `.env` for all credentials, channel IDs, and local paths.

---

## Prerequisites
- [Docker](https://docker.com) and Docker Compose
- A Discord account and a server where you have **Manage Server** permissions
- A local folder of audio files (`.mp3`, `.flac`, `.ogg`, `.wav`, `.m4a`, `.opus`)

---

## 1. Create the Discord Bot
1. Go to the [Discord Developer Portal](https://discord.com) and click **New Application**.
2. Open the **Bot** tab in the left sidebar:
   - Click **Reset Token** and copy your **Bot Token** (save this for your `.env` file).
   - *(Optional)* Toggle **Public Bot** **OFF** if you want to keep the bot private to your own servers.
   - Scroll down to **Privileged Gateway Intents** and enable both:
     - **Server Members Intent** *(required so the bot can detect when users join/leave the voice channel)*
     - **Message Content Intent** *(required for `!search`, `!play`, and `!reload` commands)*
   - Click **Save Changes**.
3. Open the **Installation** tab in the left sidebar:
   - Under **Installation Contexts**, ensure **Guild Install** is checked.
   - Under **Default Install Settings → Guild Install**, set **Scopes** to `bot` and select these **Permissions**:
     - `View Channels`
     - `Send Messages`
     - `Embed Links`
     - `Connect`
     - `Speak`
   - Click **Save Changes**, then copy the **Install Link** and open it in your browser to add the bot to your server.

---

## 2. Get Your Discord Channel IDs
1. In Discord, open **User Settings** (gear icon) → **Advanced** → toggle **Developer Mode** **ON**.
2. **Voice Channel ID (`VOICE_CHANNEL_ID`):** Right-click the voice channel where the bot should live and click **Copy Channel ID**.
3. **Control Text Channel ID (`CONTROL_TEXT_CHANNEL_ID`):** Right-click the text channel where you want the bot to post **Now Playing** cards and player buttons, then click **Copy Channel ID**. *(Leave blank if you don't want automatic Now Playing posts.)*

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
   CONTROL_TEXT_CHANNEL_ID=987654321098765432
   HOST_MUSIC_DIR=/path/to/your/music/folder
   PLAYLIST_FILE=
   SHUFFLE_ON_START=true
   ```
   - `HOST_MUSIC_DIR`: Full path to your music folder on the host machine (mounted read-only into `/music` inside the container).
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

