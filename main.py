"""Punto de entrada del bot de Telegram.

Características principales:
- Selección y cambio de nivel de experiencia eléctrica del usuario.
- Integración con servicio de IA (Gemini) para respuestas adaptadas al nivel.
- Memoria de conversación en MongoDB (aislada por usuario).

Variables de entorno:
TELEGRAM_BOT_TOKEN  -> Token del bot (obtenido de BotFather)
GEMINI_API_KEY      -> Clave de API de Google Gemini
MONGODB_URI         -> Cadena de conexión a MongoDB Atlas
"""
import os
import asyncio
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (ApplicationBuilder, ContextTypes, CommandHandler,
                          CallbackQueryHandler, MessageHandler, filters)

# Importar todas las funciones auxiliares desde helpers.py
from helpers import (
    generate_ai_response,
    upsert_user,
    get_user,
    save_message,
    get_recent_messages,
    INLINE_LEVEL_BUTTONS,
    LEVEL_OPTIONS
)

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")  # Token del bot

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /start: muestra teclado inline para seleccionar nivel inicial."""
    chat_id = update.effective_chat.id
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton(btn[0]['text'], callback_data=btn[0]['callback_data'])] for btn in INLINE_LEVEL_BUTTONS])
    await context.bot.send_message(chat_id=chat_id, text=(
        f" Hola {update.effective_user.first_name}, soy tu asistente electricista.\n"
        "Seleccioná tu nivel de familiaridad con conceptos eléctricos:"), reply_markup=keyboard)

async def nivel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /nivel: reutiliza la lógica de /start para permitir cambio de nivel."""
    await start_command(update, context)

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Procesa los callback_data de los botones inline (selección de nivel)."""
    query = update.callback_query
    if not query:
        return
    data = query.data
    chat_id = query.message.chat.id
    if data.startswith("lvl_"):
        level = data.replace("lvl_", "")
        if level not in LEVEL_OPTIONS:
            await query.answer("Nivel desconocido")
            return
        await upsert_user(chat_id, level)
        await query.answer("Nivel actualizado")
        await context.bot.send_message(chat_id=chat_id, text=f"✅ Nivel configurado: {level}")
        await context.bot.send_message(chat_id=chat_id, text="Escribime tu consulta eléctrica o problemática.")

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Maneja mensajes de texto normales (no comandos) y obtiene respuesta de IA."""
    if update.message is None or update.message.text is None:
        return
    text = update.message.text
    if text.startswith('/'):
        return
    chat_id = update.effective_chat.id
    user_doc = await get_user(chat_id)
    level = user_doc.get("level") if user_doc else "Fundamentos"  # Fallback de nivel
    await save_message(chat_id, "user", text)  # Guardamos mensaje del usuario
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")  # Acción visual "escribiendo"
    recent = await get_recent_messages(chat_id)  # Historial reciente para contexto
    ai_text = await generate_ai_response(level, recent, text)  # Respuesta adaptada
    await save_message(chat_id, "assistant", ai_text)  # Guardamos respuesta IA
    await context.bot.send_message(chat_id=chat_id, text=ai_text)

def main():
    """Inicializa la aplicación del bot y registra handlers."""
    if not TELEGRAM_TOKEN:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN en .env")
    application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    # Registro de comandos y handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("nivel", nivel_command))
    application.add_handler(CallbackQueryHandler(callback_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))

    # run_polling() maneja el loop asyncio internamente
    application.run_polling()

if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, SystemExit):
        pass