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
    try:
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
            # 1) 30 soniyalik ovozli xabar
            with open(out, "rb") as fh:
                await context.bot.send_voice(chat_id=CHANNEL, voice=fh)

        # 2) musiqaning to'liq varianti
        if msg.audio:
            await context.bot.send_audio(chat_id=CHANNEL, audio=f.file_id)
        elif msg.voice:
            await context.bot.send_voice(chat_id=CHANNEL, voice=f.file_id)
        else:
            await context.bot.send_document(chat_id=CHANNEL, document=f.file_id)

        await msg.reply_text("Kanalga yuborildi ✅")
    except Exception as e:
        await msg.reply_text(f"Xato: {e}")


app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(MessageHandler(filters.AUDIO | filters.VOICE | filters.Document.AUDIO, handle))
app.run_polling()
