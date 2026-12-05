import os
import subprocess
import tempfile
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    f = msg.audio or msg.voice or msg.document
    if not f:
        return
    await msg.reply_text("Kesilmoqda...")
    tg_file = await f.get_file()
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "in")
        out = os.path.join(d, "cut.mp3")
        await tg_file.download_to_drive(src)
        subprocess.run(
            ["ffmpeg", "-y", "-i", src, "-t", "30", "-acodec", "libmp3lame", out],
            check=True,
        )
        with open(out, "rb") as fh:
            await context.bot.send_audio(
                chat_id=CHANNEL,
                audio=fh,
                title=getattr(f, "title", None),
                performer=getattr(f, "performer", None),
            )
    await msg.reply_text("Kanalga yuborildi ✅")


app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(MessageHandler(filters.AUDIO | filters.VOICE | filters.Document.AUDIO, handle))
app.run_polling()
