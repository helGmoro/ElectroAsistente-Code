"""Módulo de funciones auxiliares del bot.

Incluye:
- Acceso a base de datos MongoDB (usuarios y mensajes)
- Integración con Google Gemini AI
- Constantes y utilidades (niveles, botones)
- Lógica de generación de respuestas adaptadas por nivel
"""

import os
import datetime
import asyncio
import logging
from typing import Optional, List, Dict, Any
from motor.motor_asyncio import AsyncIOMotorClient
import google.generativeai as genai
from google.api_core.exceptions import NotFound, GoogleAPIError
from dotenv import load_dotenv

load_dotenv()


# CONFIGURACIÓN Y VARIABLES GLOBALES

# MongoDB
MONGO_URI = os.getenv("MONGODB_URI")
DB_NAME = os.getenv("MONGODB_DB_NAME", "egi_bot")
client: Optional[AsyncIOMotorClient] = None
db = None

logger = logging.getLogger("bot.helpers")

# Gemini AI
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
# Modelo fijo: gemini-2.5-flash
# Puede sobrescribir con GEMINI_MODEL en .env si necesita
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


# CONSTANTES DE NIVELES Y UI

LEVEL_OPTIONS = [
    "Sin Experiencia",
    "Fundamentos",
    "Intermedio",
    "Avanzado",
]

INLINE_LEVEL_BUTTONS = [
    [{"text": "🟢 Sin Experiencia", "callback_data": "lvl_Sin Experiencia"}],
    [{"text": "🟡 Fundamentos", "callback_data": "lvl_Fundamentos"}],
    [{"text": "🟠 Intermedio", "callback_data": "lvl_Intermedio"}],
    [{"text": "🔴 Avanzado", "callback_data": "lvl_Avanzado"}],
]

# Estilos de respuesta según nivel
LEVEL_STYLE = {
    "Sin Experiencia": {
        "tone": "muy pedagógico, simple, sin asumir conocimiento previo",
        "detail": "explica conceptos básicos como voltaje, corriente, resistencia con analogías cotidianas",
    },
    "Fundamentos": {
        "tone": "claro y formativo, introduce definiciones técnicas suavemente",
        "detail": "puede usar unidades (V, A, Ω) y luego una breve aclaración",
    },
    "Intermedio": {
        "tone": "técnico moderado, asume familiaridad con términos básicos",
        "detail": "profundiza en relaciones (Ley de Ohm, potencia) sin analogías excesivas",
    },
    "Avanzado": {
        "tone": "profesional y conciso, puede usar lenguaje técnico y fórmulas",
        "detail": "optimiza explicaciones y puede citar normativa o buenas prácticas",
    },
}

# Términos eléctricos para glosario automático
ELECTRIC_TERMS = {
    "voltaje": "Diferencia de potencial eléctrico que impulsa la corriente (V).",
    "tensión": "Sinónimo de voltaje: diferencia de potencial eléctrico (V).",
    "corriente": "Flujo de carga eléctrica que pasa por un conductor (A).",
    "amperio": "Unidad de corriente eléctrica. 1 A = 1 coulomb/segundo.",
    "ampere": "Forma alternativa de 'amperio'.",
    "resistencia": "Oposición al paso de la corriente, se mide en ohmios (Ω).",
    "ohmios": "Unidad de resistencia eléctrica (Ω).",
    "potencia": "Tasa a la que se consume o transfiere energía (W). P=V*I.",
    "watt": "Unidad de potencia (W).",
    "watio": "Variante en español de 'watt'.",
}

LOW_LEVELS = {"Sin Experiencia", "Fundamentos"}


# FUNCIONES DE BASE DE DATOS

async def init_db():
    """Inicializa el cliente y la referencia a la base de datos si aún no existen."""
    global client, db
    if client is None:
        client = AsyncIOMotorClient(MONGO_URI)
        db = client[DB_NAME]

async def get_user(chat_id: int) -> Optional[Dict[str, Any]]:
    """Obtiene el documento del usuario por su chat_id."""
    await init_db()
    return await db.users.find_one({"chat_id": chat_id})

async def upsert_user(chat_id: int, level: str) -> Dict[str, Any]:
    """Inserta o actualiza el nivel del usuario."""
    await init_db()
    now = datetime.datetime.utcnow()
    await db.users.update_one(
        {"chat_id": chat_id},
        {"$set": {"level": level, "updated_at": now}, "$setOnInsert": {"created_at": now}},
        upsert=True,
    )
    return await get_user(chat_id)

async def save_message(chat_id: int, role: str, text: str):
    """Guarda un mensaje de usuario o asistente en la colección messages."""
    await init_db()
    doc = {
        "chat_id": chat_id,
        "role": role,
        "text": text,
        "ts": datetime.datetime.utcnow(),
    }
    await db.messages.insert_one(doc)

async def get_recent_messages(chat_id: int, limit: int = 15) -> List[Dict[str, Any]]:
    """Devuelve los últimos mensajes (ordenados cronológicamente) para dar contexto a la IA.
    
    Filtra solo mensajes del chat_id especificado para aislar conversaciones por usuario.
    """
    await init_db()
    cursor = db.messages.find({"chat_id": chat_id}).sort("ts", -1).limit(limit)
    items = await cursor.to_list(length=limit)
    return list(reversed(items))


# FUNCIONES DE INTELIGENCIA ARTIFICIAL

async def build_prompt(user_level: str, recent_messages: List[Dict]) -> str:
    """Construye el prompt para Gemini incluyendo estilo y contexto reciente."""
    style = LEVEL_STYLE.get(user_level, LEVEL_STYLE["Fundamentos"])
    intro = (
        f"Eres un asistente electricista experto. Ajusta tu respuesta al nivel '{user_level}'. "
        f"Estilo: {style['tone']}. Detalle: {style['detail']}. "
        "Responde en español RIoplatense neutral, formato de chat de Telegram (texto plano). No uses **negritas**, títulos Markdown, tablas ni bloques extensos; si necesitás resaltar algo podés usar MAYÚSCULAS suaves o comillas. "
        "Sé seguro: si algo implica riesgo eléctrico, advierte al usuario que consulte un profesional y evita instrucciones peligrosas sin contexto. "
        "\n\nComandos disponibles para el usuario:"
        "\n- /nivel: cambiar el nivel de experiencia (Sin Experiencia, Fundamentos, Intermedio, Avanzado)."
        "\n\nSi el usuario pregunta cómo cambiar su nivel, mencioná el comando /nivel."
        "\nContexto: las consultas provienen de un chat de Telegram individual; mantén respuestas concisas y estructuradas con viñetas simples (guiones) cuando ayuden."
    )
    history_parts = []
    for m in recent_messages[-8:]:
        role = m.get("role")
        text = m.get("text")
        if role == "user":
            history_parts.append(f"Usuario: {text}")
        else:
            history_parts.append(f"Asistente: {text}")
    history_block = "\n".join(history_parts)
    return intro + "\nContexto reciente:\n" + history_block + "\nRespuesta:"

def _try_model(model_name: str, prompt: str) -> str:
    """Intenta generar contenido con un nombre de modelo dado."""
    m = genai.GenerativeModel(model_name)
    resp = m.generate_content(prompt)
    return resp.text or ""


async def generate_ai_response(user_level: str, recent_messages: List[Dict], user_input: str) -> str:
    """Genera una respuesta de Gemini con modelo fijo gemini-1.5-flash (plan gratuito)."""
    prompt = await build_prompt(user_level, recent_messages + [{"role": "user", "text": user_input}])

    loop = asyncio.get_event_loop()
    texto_respuesta: Optional[str] = None
    
    try:
        logger.info(f"Usando modelo Gemini: {MODEL_NAME}")
        texto_respuesta = await loop.run_in_executor(None, _try_model, MODEL_NAME, prompt)
        if texto_respuesta:
            logger.info(f"Respuesta generada exitosamente con {MODEL_NAME}")
    except NotFound as nf:
        logger.error(f"Modelo no encontrado (404): {MODEL_NAME}")
        return f"(Error: el modelo {MODEL_NAME} no está disponible. Verifica tu GEMINI_API_KEY o región.)"
    except GoogleAPIError as ge:
        logger.error(f"Error de API con modelo {MODEL_NAME}: {ge}")
        return f"(Error de API: {ge})"
    except Exception as e:
        logger.error(f"Error inesperado con modelo {MODEL_NAME}: {e}")
        return f"(Error al consultar IA: {e})"

    if not texto_respuesta:
        return "(Error: no se pudo generar respuesta. Intenta de nuevo más tarde.)"

    # Agregar glosario para niveles bajos si hay términos presentes
    if user_level in LOW_LEVELS:
        extra_explanations = []
        lowered = texto_respuesta.lower()
        for term, explanation in ELECTRIC_TERMS.items():
            if term in lowered:
                extra_explanations.append(f"- {term}: {explanation}")
        if extra_explanations:
            texto_respuesta += "\n\nGlosario rápido:\n" + "\n".join(extra_explanations)
    # Normalizar formato Telegram: eliminar negritas dobles **texto** -> texto o *texto*
    import re
    def _strip_bold(s: str) -> str:
        # Reemplazar **texto** por texto (sin asteriscos). Si querés enfatizar: usar *texto*
        return re.sub(r"\*\*(.*?)\*\*", r"\1", s)
    texto_respuesta = _strip_bold(texto_respuesta)
    # Quitar triples saltos excesivos
    texto_respuesta = re.sub(r"\n{3,}", "\n\n", texto_respuesta).strip()
    return texto_respuesta
