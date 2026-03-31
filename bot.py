import os
import io
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, filters, ContextTypes
)
from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ELEVEN_API_KEY = os.getenv("ELEVEN_API_KEY")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))

eleven = ElevenLabs(api_key=ELEVEN_API_KEY)

CHARACTERS = {
    "huggy":     {"name": "Хагги Вагги",  "emoji": "🔵", "voice_id": os.getenv("HUGGY_VOICE_ID", "")},
    "kissy":     {"name": "Кисси Мисси", "emoji": "🩷", "voice_id": os.getenv("KISSY_VOICE_ID", "")},
    "catnap":    {"name": "Кэт Нап",      "emoji": "🐱", "voice_id": os.getenv("CATNAP_VOICE_ID", "")},
    "poppy":     {"name": "Поппи",         "emoji": "🪆", "voice_id": os.getenv("POPPY_VOICE_ID", "")},
    "dogday":    {"name": "Догдэй",        "emoji": "🐶", "voice_id": os.getenv("DOGDAY_VOICE_ID", "")},
    "prototype": {"name": "Прототип",      "emoji": "🤖", "voice_id": os.getenv("PROTOTYPE_VOICE_ID", "")},
}

user_state: dict[int, dict] = {}


def get_state(user_id: int) -> dict:
    if user_id not in user_state:
        user_state[user_id] = {"character": "huggy"}
    return user_state[user_id]


def is_owner(update: Update) -> bool:
    return update.effective_user.id == OWNER_ID


def character_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    items = list(CHARACTERS.items())
    for i in range(0, len(items), 2):
        row = []
        for key, ch in items[i:i+2]:
            has = "✅" if ch["voice_id"] else "❌"
            row.append(InlineKeyboardButton(f"{ch['emoji']} {ch['name']} {has}", callback_data=f"char:{key}"))
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)


def status_text(state: dict) -> str:
    ch = CHARACTERS[state["character"]]
    status = "✅ голос есть" if ch["voice_id"] else "❌ голос не задан"
    return f"🎙 Персонаж: {ch['emoji']} {ch['name']} — {status}"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    state = get_state(update.effective_user.id)
    await update.message.reply_text(
        "👋 Привет! Озвучу текст голосами персонажей Poppy Playtime.\n\n"
        + status_text(state) + "\n\n"
        "Команды:\n"
        "/character — выбрать персонажа\n\n"
        "Просто напиши текст и получишь голосовое! 🎵"
    )


async def character_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await update.message.reply_text(
        "Выбери персонажа:\n✅ = голос есть  ❌ = голос не добавлен",
        reply_markup=character_keyboard()
    )


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.from_user.id != OWNER_ID:
        await query.answer("Нет доступа.")
        return
    await query.answer()

    state = get_state(query.from_user.id)
    data = query.data

    if data.startswith("char:"):
        key = data.split(":")[1]
        if key in CHARACTERS:
            state["character"] = key
            ch = CHARACTERS[key]
            hint = "" if ch["voice_id"] else "\n\n⚠️ Голос не задан — добавь Voice ID в .env"
            await query.edit_message_text(
                f"✅ Выбран: {ch['emoji']} {ch['name']}\n\n" + status_text(state) + hint
            )


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return

    text = update.message.text.strip()
    if not text:
        return

    state = get_state(update.effective_user.id)
    char_key = state["character"]
    ch = CHARACTERS[char_key]
    voice_id = ch["voice_id"]

    if not voice_id:
        await update.message.reply_text(
            f"❌ Для {ch['emoji']} {ch['name']} голос не задан.\n"
            "Добавь Voice ID в файл .env"
        )
        return

    if len(text) > 500:
        await update.message.reply_text("❌ Максимум 500 символов")
        return

    msg = await update.message.reply_text(f"🎙 Генерирую голос {ch['emoji']} {ch['name']}...")

    try:
        voice_settings = VoiceSettings(
            stability=0.35,
            similarity_boost=0.80,
            style=0.70,
            use_speaker_boost=True
        )

        audio_stream = eleven.text_to_speech.convert(
            voice_id=voice_id,
            text=text,
            model_id="eleven_multilingual_v2",
            voice_settings=voice_settings,
            output_format="mp3_44100_128",
        )

        audio_bytes = b"".join(audio_stream)
        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = "voice.mp3"

        await msg.delete()
        await update.message.reply_voice(
            voice=audio_file,
            caption=f"{ch['emoji']} {ch['name']}"
        )

    except Exception as e:
        await msg.edit_text(f"❌ Ошибка: {e}")


def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("character", character_cmd))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    print("Бот запущен!")
    app.run_polling()


if __name__ == "__main__":
    main()
