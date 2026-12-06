import asyncio
import os
import re
import subprocess
import tempfile
from array import array

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]
CLIP_SECONDS = 45

CHANNEL_URL = os.environ.get("CHANNEL_LINK") or (
    "https://t.me/" + CHANNEL.lstrip("@") if CHANNEL.startswith("@") else ""
)
if CHANNEL_URL and not CHANNEL_URL.startswith("http"):
    CHANNEL_URL = "https://" + CHANNEL_URL
PERFORMER = CHANNEL_URL.replace("https://", "").replace("http://", "")

VOICE_TEXT = "👇To’liq mp3 pastda"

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


def best_start(path, dur=CLIP_SECONDS):
    """Eng baland (naqorot) qismning boshlanish soniyasi."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1",
         "-ar", "8000", "-f", "s16le", "-"],
        capture_output=True, check=True,
    ).stdout
    a = array("h")
    a.frombytes(raw[: len(raw) // 2 * 2])
    n = len(a) // 8000
    if n <= dur:
        return 0
    e = []
    for s in range(n):
        chunk = a[s * 8000:(s + 1) * 8000]
        e.append(sum(x * x for x in chunk) / 8000)
    w = sum(e[:dur])
    best, bi = w, 0
    for i in range(1, n - dur + 1):
        w += e[i + dur - 1] - e[i - 1]
        if w > best:
            best, bi = w, i
    return bi


def make_clip(src, out, start, dur=CLIP_SECONDS):
    subprocess.run(
        ["ffmpeg", "-y", "-ss", str(start), "-t", str(dur), "-i", src, "-vn",
         "-af", f"afade=t=in:d=0.5,afade=t=out:st={dur - 1}:d=1",
         "-c:a", "libopus", "-b:a", "48k", "-ar", "48000", "-ac", "1", out],
        check=True, capture_output=True,
    )


def post_link(message_id):
    if CHANNEL.startswith("@"):
        return f"https://t.me/{CHANNEL.lstrip('@')}/{message_id}"
    if CHANNEL.startswith("-100"):
        return f"https://t.me/c/{CHANNEL[4:]}/{message_id}"
    return None


def full_caption():
    sub = "👉Kanalga obuna bo’ling"
    if CHANNEL_URL:
        sub = f'<a href="{CHANNEL_URL}">{sub}</a>'
    blank = "\u2800"
    return "\n".join([
        "<blockquote>Kunila yaxshi o’tsin…❤️‍🔥</blockquote>",
        blank,
        "Reaksiya bosish esdan chiqmasin❤️",
        blank,
        blank,
        sub,
    ])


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

            start = await asyncio.to_thread(best_start, src)
            await asyncio.to_thread(make_clip, src, out, start)

            # 1) 45 soniyalik ovozli xabar
            with open(out, "rb") as fh:
                voice_msg = await context.bot.send_voice(
                    chat_id=CHANNEL, voice=fh, caption=VOICE_TEXT
                )
            await msg.reply_text("Voice yuborildi, to'liq qo'shiq yuklanmoqda...")

            # 2) to'liq qo'shiq
            with open(src, "rb") as full:
                full_msg = await context.bot.send_audio(
                    chat_id=CHANNEL,
                    audio=full,
                    title=title,
                    performer=PERFORMER or None,
                    caption=full_caption(),
                    parse_mode=ParseMode.HTML,
                    filename=title + (ext or ".mp3"),
                    read_timeout=120,
                    write_timeout=120,
                )

            # 3) voice tavsifidagi yozuvga to'liq qo'shiq havolasini biriktirish
            link = post_link(full_msg.message_id)
            if link:
                try:
                    await context.bot.edit_message_caption(
                        chat_id=CHANNEL,
                        message_id=voice_msg.message_id,
                        caption=f'<a href="{link}">{VOICE_TEXT}</a>',
                        parse_mode=ParseMode.HTML,
                    )
                except Exception as e:
                    await msg.reply_text(f"Havolani biriktirib bo'lmadi: {e}")
        await msg.reply_text("Hammasi kanalga yuborildi ✅")
    except Exception as e:
        await msg.reply_text(f"Xato: {e}")


app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(MessageHandler(filters.AUDIO | filters.Document.AUDIO, handle))
app.run_polling()
