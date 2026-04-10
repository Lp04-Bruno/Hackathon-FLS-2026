import os
import sys
import aiohttp
from dotenv import load_dotenv

load_dotenv()

if sys.version_info < (3, 10):
    raise SystemExit("Discord bot requires Python 3.10 or newer.")

if sys.version_info >= (3, 14):
    raise SystemExit(
        "py-cord currently supports Python >=3.10 and <3.14. "
        "Please run the Discord bot with Python 3.12 or 3.13."
    )

if sys.version_info >= (3, 13):
    try:
        import audioop  # type: ignore # pragma: no cover
    except ModuleNotFoundError:
        try:
            import audioop_lts as _audioop_lts  # type: ignore
        except ModuleNotFoundError as exc:
            raise SystemExit(
                "Python 3.13 requires the 'audioop-lts' package for py-cord. "
                "Run: pip install -r requirements.txt"
            ) from exc
        sys.modules["audioop"] = _audioop_lts

import discord


def _env_int(name: str) -> int | None:
    raw_value = (os.getenv(name) or "").strip()
    if not raw_value:
        return None
    try:
        return int(raw_value)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a valid integer.") from exc


# --- Configuration ---
TOKEN = (os.getenv("DISCORD_BOT_TOKEN") or "").strip()
BACKEND_URL = (os.getenv("BACKEND_URL") or "http://localhost:8000/api/chat").strip()
DEFAULT_REPO = (os.getenv("DEFAULT_REPO") or "").strip() or None
TARGET_GUILD_ID = _env_int("DISCORD_GUILD_ID")
TARGET_CHANNEL_ID = _env_int("DISCORD_CHANNEL_ID")

# --- Bot Setup ---
intents = discord.Intents.default()
intents.message_content = True  # Required to read messages
bot = discord.Bot(intents=intents)


def _is_allowed_context(guild_id: int | None, channel_id: int | None) -> bool:
    if TARGET_GUILD_ID is not None and guild_id != TARGET_GUILD_ID:
        return False
    if TARGET_CHANNEL_ID is not None and channel_id != TARGET_CHANNEL_ID:
        return False
    return True


async def _send_to_backend(user_input: str) -> str:
    async with aiohttp.ClientSession() as session:
        payload = {"message": user_input}
        if DEFAULT_REPO:
            payload["repo_url"] = DEFAULT_REPO

        async with session.post(BACKEND_URL, json=payload, timeout=120) as response:
            if response.status != 200:
                raise RuntimeError(f"Backend error ({response.status})")
            data = await response.json()
            return data.get("reply", "No reply received from backend.")


async def _send_long_message(target, content: str) -> None:
    if len(content) <= 2000:
        await target.send(content)
        return
    for start in range(0, len(content), 2000):
        await target.send(content[start:start + 2000])

@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}!")
    print(f"🌐 Backend: {BACKEND_URL}")
    if TARGET_GUILD_ID or TARGET_CHANNEL_ID:
        print(f"📍 Monitoring Channel: {TARGET_CHANNEL_ID} in Server: {TARGET_GUILD_ID}")
    else:
        print("📍 No guild/channel restriction configured. Bot will answer where it is used.")

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    if not _is_allowed_context(
        message.guild.id if message.guild else None,
        message.channel.id,
    ):
        return

    user_input = message.content.strip()
    if not user_input:
        return

    async with message.channel.typing():
        try:
            reply = await _send_to_backend(user_input)
            await _send_long_message(message.channel, reply)
        except Exception as exc:
            await message.channel.send(f"❌ Connection Error: {str(exc)}")


@bot.slash_command(name="ask", description="Ask Aline AI Core a question")
async def ask(
    ctx: discord.ApplicationContext, 
    question: discord.Option(str, "Your question", required=True)
):
    if not _is_allowed_context(
        ctx.guild.id if ctx.guild else None,
        ctx.channel.id if ctx.channel else None,
    ):
        await ctx.respond("This command is not enabled in this server or channel.", ephemeral=True)
        return

    await ctx.defer()
    try:
        reply = await _send_to_backend(question)
        await _send_long_message(ctx.followup, reply)
    except Exception as exc:
        await ctx.followup.send(f"❌ Error: {str(exc)}")

if __name__ == "__main__":
    if not TOKEN:
        print("❌ ERROR: DISCORD_BOT_TOKEN not set.")
        exit(1)
    bot.run(TOKEN)
