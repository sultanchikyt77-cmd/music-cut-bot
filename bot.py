import asyncio
import os
import re
import subprocess
import tempfile
from array import array

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes,
)

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]
LOGO_FILE_ID = os.environ.get("LOGO_FILE_ID")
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


def make_thumb(src, out):
    subprocess.run(
        ["ffmpeg", "-y", "-i", src, "-frames:v", "1",
         "-vf", "scale=320:320:force_original_aspect_ratio=decrease",
         "-q:v", "4", out],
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


async def logo_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if msg.photo:
        fid = msg.photo[-1].file_id
    elif msg.document:
        fid = msg.document.file_id
    else:
        return
    await msg.reply_text("LOGO_FILE_ID:\n" + fid)


async def logo_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    r = update.message.reply_to_message
    fid = None
    if r and r.photo:
        fid = r.photo[-1].file_id
    elif r and r.document:
        fid = r.document.file_id
    if fid:
        await update.message.reply_text("LOGO_FILE_ID:\n" + fid)
    else:
        await update.message.reply_text("Rasmga reply qilib /logo deb yozing.")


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

            thumb = None
            if LOGO_FILE_ID:
                try:
                    logo = os.path.join(d, "logo")
                    thumb_path = os.path.join(d, "thumb.jpg")
                    await (await context.bot.get_file(LOGO_FILE_ID)).download_to_drive(logo)
                    await asyncio.to_thread(make_thumb, logo, thumb_path)
                    with open(thumb_path, "rb") as tf:
                        thumb = tf.read()
                except Exception:
                    await msg.reply_text("Logoni tayyorlab bo'lmadi, logosiz yuboriladi.")

            start = await asyncio.to_thread(best_start, src)
            await asyncio.to_thread(make_clip, src, out, start)

            with open(out, "rb") as fh:
                voice_msg = await context.bot.send_voice(
                    chat_id=CHANNEL, voice=fh, caption=VOICE_TEXT
                )
            await msg.reply_text("Voice yuborildi, to'liq qo'shiq yuklanmoqda...")

            with open(src, "rb") as full:
                full_msg = await context.bot.send_audio(
                    chat_id=CHANNEL,
                    audio=full,
                    title=title,
                    performer=PERFORMER or None,
                    thumbnail=thumb,
                    caption=full_caption(),
                    parse_mode=ParseMode.HTML,
                    filename=title + (ext or ".mp3"),
                    read_timeout=120,
                    write_timeout=120,
                )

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
app.add_handler(CommandHandler("logo", logo_reply))
app.add_handler(
    MessageHandler(
        (filters.PHOTO | filters.Document.IMAGE) & filters.CaptionRegex(r"^/logo$"),
        logo_id,
    )
)
app.add_handler(MessageHandler(filters.AUDIO | filters.Document.AUDIO, handle))
app.run_polling()
