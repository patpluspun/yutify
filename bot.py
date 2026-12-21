import os
import re
import random
import asyncio
from pathlib import Path
from dataclasses import dataclass
import discord
from discord.ext import commands
from mutagen import File as MutagenFile

if not discord.opus.is_loaded():
    discord.opus.load_opus("libopus.so.0")

# --- ENV CONFIGURATION ---
TOKEN = os.getenv("DISCORD_TOKEN", "")
VOICE_CHANNEL_ID = int(os.getenv("VOICE_CHANNEL_ID", "0"))
CONTROL_CHANNEL_ID = int(os.getenv("CONTROL_TEXT_CHANNEL_ID", "0"))
MUSIC_DIR = Path(os.getenv("MUSIC_DIR", "/music"))
PLAYLIST_FILE = os.getenv("PLAYLIST_FILE", "").strip()
SHUFFLE_ON_START = os.getenv("SHUFFLE_ON_START", "true").lower() == "true"

AUDIO_EXTS = {".mp3", ".flac", ".ogg", ".wav", ".m4a", ".opus"}
DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_")


@dataclass
class Track:
    path: Path
    title: str
    artist: str
    album: str
    date: str

    @property
    def display_name(self) -> str:
        if self.artist and self.title:
            return f"{self.artist} - {self.title}"
        return self.title or self.path.stem


def read_metadata(file_path: Path) -> Track:
    title, artist, album, date = file_path.stem, "", "", ""
    try:
        audio = MutagenFile(file_path, easy=True)
        if audio:
            title = audio.get("title", [title])[0]
            artist = audio.get("artist", [""])[0]
            album = audio.get("album", [""])[0]
            date = str(audio.get("date", [""])[0])
    except Exception:
        pass

    if not date:
        m = DATE_PREFIX_RE.match(file_path.name)
        if m:
            date = m.group(1)

    return Track(path=file_path, title=title, artist=artist, album=album, date=date)


def load_library() -> list[Track]:
    tracks: list[Track] = []

    if PLAYLIST_FILE:
        m3u_path = Path(PLAYLIST_FILE)
        if not m3u_path.is_absolute():
            m3u_path = MUSIC_DIR / m3u_path

        if m3u_path.exists():
            with m3u_path.open("r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    clean_line = line.replace("\\", "/")
                    entry = Path(clean_line)
                    if not entry.is_absolute():
                        entry = (m3u_path.parent / entry).resolve()
                    if entry.is_file() and entry.suffix.lower() in AUDIO_EXTS:
                        tracks.append(read_metadata(entry))
            if tracks:
                print(f"Loaded {len(tracks)} tracks from playlist: {m3u_path}")
                return tracks

    for p in MUSIC_DIR.rglob("*"):
        if p.is_file() and p.suffix.lower() in AUDIO_EXTS:
            tracks.append(read_metadata(p))

    print(f"Indexed {len(tracks)} tracks from {MUSIC_DIR}")
    return tracks


class PlayerControls(discord.ui.View):
    def __init__(self, radio: "RadioBot"):
        super().__init__(timeout=None)
        self.radio = radio

    @discord.ui.button(label="⏯ Play / Pause", style=discord.ButtonStyle.primary, custom_id="radio_toggle")
    async def toggle_pause(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc = self.radio.vc
        if not vc:
            return await interaction.response.send_message("Not connected to voice.", ephemeral=True)
        if vc.is_playing():
            vc.pause()
            await interaction.response.send_message("⏸ Paused.", ephemeral=True)
        elif vc.is_paused():
            vc.resume()
            await interaction.response.send_message("▶️ Resumed.", ephemeral=True)
        else:
            await self.radio.play_next()
            await interaction.response.send_message("▶️ Started playback.", ephemeral=True)

    @discord.ui.button(label="⏭ Skip", style=discord.ButtonStyle.secondary, custom_id="radio_skip")
    async def skip_track(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.radio.vc and (self.radio.vc.is_playing() or self.radio.vc.is_paused()):
            self.radio.vc.stop()
            await interaction.response.send_message("⏭ Skipped.", ephemeral=True)
        else:
            await interaction.response.send_message("Nothing is playing.", ephemeral=True)

    @discord.ui.button(label="🔀 Shuffle Queue", style=discord.ButtonStyle.secondary, custom_id="radio_shuffle")
    async def shuffle_queue(self, interaction: discord.Interaction, button: discord.ui.Button):
        random.shuffle(self.radio.queue)
        await interaction.response.send_message("🔀 Shuffled remaining queue.", ephemeral=True)


class PlayNowButton(discord.ui.Button):
    def __init__(self, index: int, track: Track, radio: "RadioBot"):
        super().__init__(
            label=f"▶ {index}",
            style=discord.ButtonStyle.success,
            row=(index - 1) // 5
        )
        self.track = track
        self.radio = radio

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            f"▶️ Playing now: **{self.track.display_name}** ({self.track.date or 'No Date'})",
            ephemeral=True
        )
        await self.radio.play_immediately(self.track)


class SearchResultsView(discord.ui.View):
    def __init__(self, matches: list[Track], radio: "RadioBot"):
        super().__init__(timeout=300)
        for idx, track in enumerate(matches[:10], start=1):
            self.add_item(PlayNowButton(idx, track, radio))


class RadioBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.voice_states = True
        super().__init__(command_prefix="!", intents=intents)

        self.library: list[Track] = []
        self.queue: list[Track] = []
        self.priority_queue: list[Track] = []
        self.current_track: Track | None = None
        self.vc: discord.VoiceClient | None = None

    async def setup_hook(self):
        self.library = load_library()
        self.refill_queue()
        self.add_view(PlayerControls(self))

    def refill_queue(self):
        self.queue = list(self.library)
        if SHUFFLE_ON_START:
            random.shuffle(self.queue)

    def human_count(self) -> int:
        if not self.vc or not self.vc.channel:
            return 0
        return sum(1 for m in self.vc.channel.members if not m.bot)

    async def ensure_connected(self):
        channel = self.get_channel(VOICE_CHANNEL_ID)
        if not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
            print(f"ERROR: Voice channel {VOICE_CHANNEL_ID} not found.")
            return
        if self.vc is None or not self.vc.is_connected():
            self.vc = await channel.connect(self_deaf=False)
            print(f"Joined voice channel: {channel.name}")

    async def play_immediately(self, track: Track):
        """Inserts track at the front of the queue and starts playing it immediately."""
        await self.ensure_connected()
        self.priority_queue.insert(0, track)
        if self.vc and (self.vc.is_playing() or self.vc.is_paused()):
            self.vc.stop()
        else:
            await self.play_next()

    async def play_next(self):
        await self.ensure_connected()
        if not self.vc or self.human_count() == 0:
            return

        if self.priority_queue:
            self.current_track = self.priority_queue.pop(0)
        else:
            if not self.queue:
                self.refill_queue()
            if not self.queue:
                return
            self.current_track = self.queue.pop(0)

        source = discord.FFmpegPCMAudio(
            str(self.current_track.path),
            options="-vn -map 0:a:0"
        )
        self.vc.play(
            source,
            after=lambda err: asyncio.run_coroutine_threadsafe(self.on_track_end(err), self.loop)
        )
        print(f"Now playing: {self.current_track.display_name} [{self.current_track.date or 'No Date'}]")

        if CONTROL_CHANNEL_ID:
            ch = self.get_channel(CONTROL_CHANNEL_ID)
            if isinstance(ch, discord.abc.Messageable):
                embed = discord.Embed(
                    title="🎶 Now Playing",
                    description=(
                        f"**{self.current_track.display_name}**\n"
                        f"Album: `{self.current_track.album or 'Unknown'}` • "
                        f"Date: `{self.current_track.date or 'Unknown'}`"
                    ),
                    color=discord.Color.blurple()
                )
                await ch.send(embed=embed, view=PlayerControls(self))

    async def on_track_end(self, error):
        if error:
            print(f"Playback error: {error}")
        if self.human_count() > 0:
            await self.play_next()

    async def on_ready(self):
        print(f"Logged in as {self.user}")
        await self.ensure_connected()
        if self.human_count() > 0:
            await self.play_next()

    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if member.bot:
            return

        if not self.vc or not self.vc.is_connected():
            await self.ensure_connected()

        humans = self.human_count()
        if humans > 0:
            if self.vc.is_paused():
                self.vc.resume()
                print("Listener joined -> Resumed playback.")
            elif not self.vc.is_playing():
                print("Listener joined -> Starting playback.")
                await self.play_next()
        else:
            if self.vc.is_playing():
                self.vc.pause()
                print("Channel empty -> Paused playback.")


bot = RadioBot()


def find_tracks(query: str) -> list[Track]:
    q = query.lower()
    return [
        t for t in bot.library
        if q in t.title.lower()
        or q in t.artist.lower()
        or q in t.album.lower()
        or q in t.date.lower()
        or q in t.path.name.lower()
    ]


@bot.command()
async def search(ctx, *, query: str):
    """Search by ID3 title, artist, album, date, or filename with Play Now buttons."""
    matches = find_tracks(query)
    if not matches:
        return await ctx.send(f"No matches for `{query}`.")

    shown = matches[:10]
    lines = [
        f"`{i}.` **{t.display_name}** • `{t.date or 'No Date'}` *({t.album or 'No Album'})*"
        for i, t in enumerate(shown, start=1)
    ]
    if len(matches) > 10:
        lines.append(f"*...showing 10 of {len(matches)} matches. Refine your search to narrow results.*")

    await ctx.send("\n".join(lines), view=SearchResultsView(shown, bot))


@bot.command()
async def play(ctx, *, query: str):
    """Queues the first ID3/filename match to play next."""
    matches = find_tracks(query)
    if not matches:
        return await ctx.send(f"No matches for `{query}`.")
    track = matches[0]
    bot.priority_queue.append(track)
    await ctx.send(f"Queued next: **{track.display_name}** (`{track.date or 'No Date'}`)")
    if bot.vc and not bot.vc.is_playing() and not bot.vc.is_paused() and bot.human_count() > 0:
        await bot.play_next()


@bot.command()
async def queue(ctx):
    """Displays the currently playing track and the next 10 tracks in the queue."""
    lines: list[str] = []

    if bot.current_track:
        status = "⏸ Paused" if (bot.vc and bot.vc.is_paused()) else "🎶 Now Playing"
        lines.append(
            f"**{status}:** **{bot.current_track.display_name}** • `{bot.current_track.date or 'No Date'}`"
        )
    else:
        lines.append("**Now Playing:** *Nothing*")

    upcoming: list[tuple[Track, bool]] = [(t, True) for t in bot.priority_queue]
    remaining_slots = max(0, 10 - len(upcoming))
    upcoming.extend((t, False) for t in bot.queue[:remaining_slots])

    if not upcoming:
        lines.append("*The upcoming queue is empty.*")
    else:
        lines.append("**Up Next:**")
        for i, (t, is_requested) in enumerate(upcoming, start=1):
            badge = " *(Requested)*" if is_requested else ""
            lines.append(f"`{i}.` **{t.display_name}** • `{t.date or 'No Date'}`{badge}")

        total_remaining = len(bot.priority_queue) + len(bot.queue)
        if total_remaining > len(upcoming):
            lines.append(f"*...and {total_remaining - len(upcoming)} more tracks in rotation.*")

    embed = discord.Embed(
        title="📻 Radio Queue",
        description="".join(lines),
        color=discord.Color.blurple()
    )
    await ctx.send(embed=embed)


@bot.command()
async def reload(ctx):
    """Re-scans your music folder / .m3u playlist without restarting Docker."""
    bot.library = load_library()
    bot.refill_queue()
    await ctx.send(f"Reloaded **{len(bot.library)}** tracks.")

# import logging
# logging.basicConfig(level=logging.DEBUG)
# bot.run(TOKEN, log_level=logging.DEBUG)
bot.run(TOKEN)
