import os
import re
import subprocess
import tempfile
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]
CHANNEL_LINK = os.environ.get("CHANNEL_LINK") or (
    "https://t.me/" + CHANNEL.lstrip("@") if CHANNEL.startswith("@") else ""
)
VOICE_CAPTION = "#Прослушка❤️‍🔥"

JUNK_WORDS = (
    r"official|video|audio|lyrics?|clip|mp3|download|music|"
    r"скачать|музыка|клип|канал|telegram|tg|kanal"
)


def clean(text):
    if not text:
        return None
    t = re.sub(r"https?://\S+|t\.me/\S+|www\.\S+", " ", text)
    t = re.sub(r"@\w+", " ", t)
    t = re.sub(
        r"[\(\[\{][^\)\]\}]*\b(" + JUNK_WORDS + r")\b[^\)\]\}]*[\)\]\}]",
        " ", t, flags=re.I,
    )
    t = re.sub(r"\b(" + JUNK_WORDS + r")\b", " ", t, flags=re.I)
    t = t.replace("_", " ")
    t = re.sub(r"\s{2,}", " ", t).strip(" -–—|•·,.:;")
    return t or None


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    f = msg.audio or msg.voice or msg.document
    if not f:
        return
    await msg.reply_text("Kesilmoqda...")
    try:
        file_name = getattr(f, "file_name", None) or ""
        stem, ext = os.path.splitext(file_name)
        title = clean(getattr(f, "title", None)) or clean(stem) or "Music"
        performer = clean(getattr(f, "performer", None))

        tg_file = await f.get_file()
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in")
            out = os.path.join(d, "cut.ogg")
            await tg_file.download_to_drive(src)
            subprocess.run(
                ["ffmpeg", "-y", "-i", src, "-t", "30", "-vn",
                 "-c:a", "libopus", "-b:a", "48k", "-ar", "48000", "-ac", "1", out],
                check=True, capture_output=True,
            )
            # 1) 30 soniyalik voice
            with open(out, "rb") as fh:
                await context.bot.send_voice(
                    chat_id=CHANNEL, voice=fh, caption=VOICE_CAPTION
                )
            await msg.reply_text("Voice yuborildi, to'liq qo'shiq yuklanmoqda...")

            # 2) to'liq qo'shiq
            with open(src, "rb") as full:
                await context.bot.send_audio(
                    chat_id=CHANNEL,
                    audio=full,
                    title=title,
                    performer=performer,
                    caption=CHANNEL_LINK or None,
                    filename=title + (ext or ".mp3"),
                    read_timeout=120,
                    write_timeout=120,
                )
        await msg.reply_text("Hammasi kanalga yuborildi ✅")
    except Exception as e:
        await msg.reply_text(f"Xato: {e}")


app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(MessageHandler(filters.AUDIO | filters.VOICE | filters.Document.AUDIO, handle))
app.run_polling()
