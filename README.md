# Bot Asistente Electricista (Telegram + Gemini)

## Descripción del Proyecto
Bot conversacional en Telegram que actúa como asistente electricista, adaptando sus respuestas al nivel de conocimiento técnico del usuario. Utiliza Google Gemini para generar respuestas inteligentes y MongoDB para almacenar el historial de conversación.

## Funcionalidades Principales

### 1. Selección de Nivel de Conocimiento
Al iniciar el chat con `/start`, el usuario selecciona su nivel de experiencia:
- **Sin Experiencia**: Explicaciones muy básicas con analogías cotidianas
- **Fundamentos**: Definiciones técnicas introducidas gradualmente
- **Intermedio**: Enfoque técnico moderado
- **Avanzado**: Lenguaje profesional y conciso

### 2. Respuestas Adaptadas por IA
- La IA (Google Gemini) ajusta el tono y profundidad según el nivel seleccionado
- Memoria de conversación: cada usuario tiene su historial aislado
- Glosario automático: para niveles básicos, detecta términos técnicos y agrega definiciones

### 3. Gestión de Nivel
- Comando `/nivel`: permite cambiar el nivel de experiencia en cualquier momento
- La IA conoce este comando y puede mencionarlo si el usuario pregunta cómo cambiar su nivel

## Tecnologías Utilizadas

| Tecnología | Propósito |
|------------|-----------|
| **Python 3.11+** | Lenguaje de programación |
| **python-telegram-bot** | Librería para interactuar con la API de Telegram |
| **Google Gemini API** | Modelo de IA generativa para respuestas |
| **MongoDB Atlas** | Base de datos NoSQL para usuarios y mensajes |
| **motor** | Driver asíncrono de MongoDB para Python |
| **python-dotenv** | Gestión de variables de entorno |

## Estructura del Proyecto

```
ElectroAsistente-Code/
├── main.py              # Punto de entrada del bot, handlers de Telegram
├── helpers.py           # Funciones de DB, IA y constantes
├── requirements.txt     # Dependencias del proyecto
└── .env                 # Variables de entorno 
 
```

## Instalación y Configuración

### 1. Clonar o descargar el proyecto
```powershell
cd C:\Users\...\ElectroAsistente-Code
```

### 2. Crear entorno virtual
```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

### 3. Instalar dependencias
```powershell
pip install -r requirements.txt
```

### 4. Configurar variables de entorno
Renombra `.env.example` a `.env` y completa:

```env
TELEGRAM_BOT_TOKEN=tu_token_de_botfather
GEMINI_API_KEY=tu_clave_api_gemini
MONGODB_URI=mongodb+srv://user:pass@cluster.mongodb.net/...
MONGODB_DB_NAME=ElectroAsistente-db
```

**Cómo obtener las credenciales:**
- **Telegram Bot Token**: Habla con [@BotFather](https://t.me/botfather) en Telegram
- **Gemini API Key**: [Google AI Studio](https://ai.google.dev/)
- **MongoDB URI**: Crea un clúster gratuito en [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)

### 5. Ejecutar el bot
```powershell
python main.py
```

## Uso del Bot

1. Inicia una conversación con el bot en Telegram
2. Envía `/start` y selecciona tu nivel de conocimiento
3. Realiza consultas eléctricas y recibe respuestas adaptadas
4. Usa `/nivel` si deseas cambiar tu nivel de experiencia

## Lógica de Funcionamiento

### Flujo de Conversación
```
Usuario → /start
    ↓
Bot → Muestra botones de nivel (Sin Experiencia | Fundamentos | Intermedio | Avanzado)
    ↓
Usuario → Selecciona nivel
    ↓
Bot → Guarda nivel en MongoDB
    ↓
Bot → Confirma: "✅ Nivel configurado"
    ↓
Usuario → Escribe consulta eléctrica
    ↓
Bot → Recupera historial de ese usuario
    ↓
Bot → Construye prompt con nivel + historial + consulta
    ↓
Bot → Llama a Gemini API
    ↓
Bot → (Si nivel bajo) Detecta términos y agrega glosario
    ↓
Bot → Guarda mensaje en MongoDB
    ↓
Bot → Envía respuesta al usuario
```

### Aislamiento de Conversaciones
Cada usuario (`chat_id`) tiene su propio:
- Registro de nivel en colección `users`
- Historial de mensajes en colección `messages` (filtrado por `chat_id`)

**No hay cruce de información entre usuarios.**

## Estructura de Datos (MongoDB)

### Colección `users`
```json
{
  "chat_id": 123456789,
  "level": "Fundamentos",
  "created_at": "2025-11-20T10:00:00Z",
  "updated_at": "2025-11-20T10:05:00Z"
}
```

### Colección `messages`
```json
{
  "chat_id": 123456789,
  "role": "user",
  "text": "¿Qué es el voltaje?",
  "ts": "2025-11-20T10:01:00Z"
}
```

## Advertencias de Seguridad

El bot está configurado para:
- Advertir sobre riesgos eléctricos
- Sugerir consultar profesionales matriculados
- Evitar instrucciones peligrosas sin contexto adecuado

**No reemplaza a un electricista profesional. Verificá siempre normativas locales.**

## Licencia
Proyecto de uso académico para la materia de Sistemas Inteligentes Aplicados.

## Autor
Proyecto desarrollado por Giuliano Moro.
