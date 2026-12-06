import os
import re
import subprocess
import tempfile
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes,
)

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]
TAG_FILE_ID = os.environ.get("TAG_FILE_ID")
TAG_AT_MS = int(float(os.environ.get("TAG_AT", "4")) * 1000)
CHANNEL_LINK = os.environ.get("CHANNEL_LINK") or (
    "t.me/" + CHANNEL.lstrip("@") if CHANNEL.startswith("@") else ""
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


async def tag_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    r = update.message.reply_to_message
    f = r and (r.voice or r.audio)
    if f:
        await update.message.reply_text("TAG_FILE_ID:\n" + f.file_id)
    else:
        await update.message.reply_text(
            "Ovozli xabarga reply qilib /tag deb yozing."
        )


async def get_tag_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    f = update.message.voice or update.message.audio
    await update.message.reply_text("TAG_FILE_ID:\n" + f.file_id)


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    f = msg.audio or msg.document
    if not f:
        return
    await msg.reply_text("Kesilmoqda...")
    try:
        file_name = getattr(f, "file_name", None) or ""
        stem, ext = os.path.splitext(file_name)
        title = clean(getattr(f, "title", None)) or clean(stem) or "Music"

        tg_file = await f.get_file()
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in")
            out = os.path.join(d, "cut.ogg")
            await tg_file.download_to_drive(src)

            base = src
            out_ext = ext or ".mp3"
            if TAG_FILE_ID:
                try:
                    tag = os.path.join(d, "tag")
                    mix = os.path.join(d, "mix.mp3")
                    await (await context.bot.get_file(TAG_FILE_ID)).download_to_drive(tag)
                    fc = (
                        "[0:a]aresample=44100,aformat=channel_layouts=stereo[m];"
                        "[1:a]aresample=44100,aformat=channel_layouts=stereo,"
                        f"adelay={TAG_AT_MS}:all=1,volume=1.8,asplit=2[t1][t2];"
                        "[m][t2]sidechaincompress=threshold=0.03:ratio=10:"
                        "attack=20:release=400[duck];"
                        "[duck][t1]amix=inputs=2:duration=first:normalize=0[mix]"
                    )
                    subprocess.run(
                        ["ffmpeg", "-y", "-i", src, "-i", tag,
                         "-filter_complex", fc, "-map", "[mix]", "-vn",
                         "-c:a", "libmp3lame", "-b:a", "192k", mix],
                        check=True, capture_output=True,
                    )
                    base = mix
                    out_ext = ".mp3"
                except Exception:
                    await msg.reply_text("Ovoz qo'shib bo'lmadi, oddiy variant yuboriladi.")

            subprocess.run(
                ["ffmpeg", "-y", "-i", base, "-t", "30", "-vn",
                 "-c:a", "libopus", "-b:a", "48k", "-ar", "48000", "-ac", "1", out],
                check=True, capture_output=True,
            )
            with open(out, "rb") as fh:
                await context.bot.send_voice(
                    chat_id=CHANNEL, voice=fh, caption=VOICE_CAPTION
                )
            await msg.reply_text("Voice yuborildi, to'liq qo'shiq yuklanmoqda...")

            with open(base, "rb") as full:
                await context.bot.send_audio(
                    chat_id=CHANNEL,
                    audio=full,
                    title=title,
                    performer=CHANNEL_LINK or None,
                    filename=title + out_ext,
                    read_timeout=120,
                    write_timeout=120,
                )
        await msg.reply_text("Hammasi kanalga yuborildi ✅")
    except Exception as e:
        await msg.reply_text(f"Xato: {e}")


app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("tag", tag_reply))
app.add_handler(
    MessageHandler((filters.VOICE | filters.AUDIO) & filters.CaptionRegex(r"^/tag$"), get_tag_id)
)
app.add_handler(MessageHandler(filters.AUDIO | filters.Document.AUDIO, handle))
app.run_polling()
