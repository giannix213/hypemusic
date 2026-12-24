"""
bot.py — Bot principal de Telegram para mezcla de música.
Recibe videos, los procesa con la pipeline y devuelve el resultado mezclado.
"""

import asyncio
import logging
import os
import shutil
import uuid
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

import catalog_manager
import pipeline

# --- Configuración ---
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
SONGS_DIR = Path(os.getenv("SONGS_DIR", Path(__file__).parent / "songs"))
TEMP_DIR = Path(os.getenv("TEMP_DIR", Path(__file__).parent / "temp"))
CATALOG_PATH = SONGS_DIR.parent / "catalog.json"


# --- Handlers ---

async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mensaje de bienvenida."""
    await update.message.reply_text(
        "🎵 *Bot Mezclador de Música — Miss Take*\n\n"
        "Envíame cualquier video y lo mezclaré automáticamente con una canción "
        "de Miss Take que tenga el BPM más cercano al tuyo.\n\n"
        "Solo manda el video y yo me encargo del resto. ¡Listo para publicar!",
        parse_mode="Markdown",
    )


async def video_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Procesa un video recibido por Telegram."""
    message = update.message

    # Detectar si es video o documento de video
    video_file = None
    if message.video:
        video_file = message.video
        logger.info(f"Video recibido: {video_file.file_id} ({video_file.file_size} bytes)")
    elif message.document and message.document.mime_type and message.document.mime_type.startswith("video"):
        video_file = message.document
        logger.info(f"Documento de video recibido: {video_file.file_id}")
    else:
        await message.reply_text("❌ Por favor envía un archivo de video.")
        return

    # Límite de Telegram: 50 MB
    if video_file.file_size and video_file.file_size > 50 * 1024 * 1024:
        await message.reply_text(
            "❌ El video es demasiado grande. Telegram solo permite archivos de hasta 50 MB."
        )
        return

    # Respuesta inmediata
    await message.reply_text(
        "⏳ Procesando tu video... esto puede tardar 30-60 segundos.\n"
        "_(Estoy analizando el audio y eligiendo la canción perfecta)_",
        parse_mode="Markdown",
    )

    # Job único para archivos temp
    job_id = str(uuid.uuid4())[:8]
    job_dir = TEMP_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Descargar video
        tg_file = await context.bot.get_file(video_file.file_id)
        video_ext = ".mp4"
        if hasattr(video_file, "file_name") and video_file.file_name:
            video_ext = Path(video_file.file_name).suffix or ".mp4"
        video_path = job_dir / f"input{video_ext}"
        await tg_file.download_to_drive(str(video_path))
        logger.info(f"[{job_id}] Video descargado en: {video_path}")

        # Ejecutar pipeline en hilo para no bloquear el event loop
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            pipeline.process_video,
            str(video_path),
            str(job_dir),
            str(SONGS_DIR),
            str(CATALOG_PATH),
        )

        output_path = Path(result["output_path"])
        song_name = result["song_name"]
        song_bpm = result["song_bpm"]
        video_bpm = result["video_bpm"]
        mix_type = result["mix_type"]

        # Preparar descripción del tipo de mezcla
        mix_descriptions = {
            "silent": "Reemplacé el audio con la canción.",
            "music_only": "Reemplacé la música de fondo con Miss Take.",
            "voice_only": "Agregué la canción como fondo musical.",
            "music_voice": "Apliqué mezcla de fondo con separación de voz.",
            "music_voice_fallback": "Agregué la canción como fondo (mezcla sin separación de voz).",
        }
        mix_desc = mix_descriptions.get(mix_type, "Mezcla aplicada.")

        caption = (
            f"🎵 Elegí *{song_name}* ({song_bpm} BPM) para tu video "
            f"({video_bpm} BPM detectados). {mix_desc} ¡Listo para publicar!"
        )

        # Enviar video procesado
        with open(output_path, "rb") as f:
            await message.reply_video(
                video=f,
                caption=caption,
                parse_mode="Markdown",
                supports_streaming=True,
            )
        logger.info(f"[{job_id}] Video enviado correctamente.")

    except FileNotFoundError as e:
        logger.error(f"[{job_id}] Archivo no encontrado: {e}")
        await message.reply_text(
            f"❌ Error: no se encontró un archivo necesario.\n"
            f"Detalle: {e}\n\n"
            "Asegúrate de que el catálogo esté generado (ejecuta setup_songs.py)."
        )
    except Exception as e:
        logger.exception(f"[{job_id}] Error en el procesamiento: {e}")
        await message.reply_text(
            f"❌ Ocurrió un error al procesar tu video:\n`{type(e).__name__}: {e}`\n\n"
            "Intenta con otro video o contacta a la administradora.",
            parse_mode="Markdown",
        )
    finally:
        # Limpiar todos los archivos temporales del job
        if job_dir.exists():
            shutil.rmtree(job_dir, ignore_errors=True)
            logger.info(f"[{job_id}] Archivos temporales eliminados.")


async def post_init(application: Application) -> None:
    """Construir el catálogo al arrancar si no existe."""
    if not CATALOG_PATH.exists():
        logger.info("catalog.json no encontrado. Construyendo catálogo...")
        SONGS_DIR.mkdir(parents=True, exist_ok=True)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            catalog_manager.build_catalog,
            str(SONGS_DIR),
            str(CATALOG_PATH),
        )
        logger.info("Catálogo construido.")
    else:
        logger.info(f"Catálogo encontrado: {CATALOG_PATH}")


def main() -> None:
    if not TELEGRAM_TOKEN:
        raise ValueError(
            "No se encontró TELEGRAM_TOKEN. "
            "Crea un archivo .env con TELEGRAM_TOKEN=tu_token_aqui"
        )

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    SONGS_DIR.mkdir(parents=True, exist_ok=True)

    logger.info("Iniciando Bot Mezclador de Música — Miss Take")
    logger.info(f"SONGS_DIR: {SONGS_DIR}")
    logger.info(f"TEMP_DIR:  {TEMP_DIR}")

    app = (
        Application.builder()
        .token(TELEGRAM_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(
        MessageHandler(
            filters.VIDEO | (filters.Document.ALL & filters.Document.MimeType("video/*")),
            video_handler,
        )
    )

    logger.info("Bot listo. Esperando mensajes...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
