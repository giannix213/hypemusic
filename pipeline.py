"""
pipeline.py — Orquestación del procesamiento completo de un video.
Llama a audio_analyzer, catalog_manager, stem_separator y mixer en orden.
"""

import logging
import shutil
from pathlib import Path

from audio_analyzer import analyze_video, detect_audio_type
from catalog_manager import find_best_match
from mixer import mix_video
from stem_separator import separate_vocals

logger = logging.getLogger(__name__)

# Ruta por defecto del catálogo (relativo al script)
_DEFAULT_CATALOG = Path(__file__).parent / "catalog.json"


def process_video(
    video_path: str,
    temp_dir: str,
    songs_dir: str,
    catalog_path: str = None,
) -> dict:
    """
    Procesa el video completo:
      1. Analiza audio y detecta tipo
      2. Encuentra la canción con BPM más cercano
      3. Decide parámetros de mezcla
      4. Separa voz si aplica (Caso C)
      5. Mezcla y devuelve resultado

    Returns:
        {
            output_path: str,
            song_name: str,
            song_bpm: float,
            video_bpm: float,
            mix_type: str,
        }
    """
    video_path = Path(video_path)
    temp_dir = Path(temp_dir)
    songs_dir = Path(songs_dir)
    catalog_path = Path(catalog_path) if catalog_path else _DEFAULT_CATALOG

    logger.info(f"=== Iniciando pipeline para: {video_path.name} ===")

    # 1. Análisis de audio
    analysis = analyze_video(str(video_path))
    video_bpm = analysis["bpm"]
    energy_onsets = analysis["energy_onsets"]
    first_voice_onset = analysis["first_voice_onset"]

    # Detectar tipo usando el audio extraído (reutilizamos has_voice/has_music del análisis)
    has_voice = analysis["has_voice"]
    has_music = analysis["has_music"]

    if not has_voice and not has_music:
        audio_type = "silent"
    elif has_voice and has_music:
        audio_type = "music_voice"
    elif has_voice:
        audio_type = "voice_only"
    else:
        audio_type = "music_only"

    logger.info(f"Tipo de audio detectado: {audio_type}, BPM: {video_bpm:.1f}")

    # 2. Mejor canción del catálogo
    best_song = find_best_match(video_bpm, str(catalog_path))
    song_name = best_song["name"]
    song_bpm = best_song["bpm"]
    music_path = songs_dir / best_song["file"]

    if not music_path.exists():
        raise FileNotFoundError(
            f"La canción '{best_song['file']}' no se encontró en {songs_dir}. "
            "Ejecuta setup_songs.py para copiar las canciones."
        )

    logger.info(f"Canción seleccionada: {song_name} ({song_bpm} BPM)")

    # 3. Decidir parámetros de mezcla
    # music_start_sec: usar primer onset entre 1–5 seg, si no, usar 0
    music_start_sec = 0.0
    for onset in energy_onsets:
        if 1.0 <= onset <= 5.0:
            music_start_sec = onset
            break

    vocals_path = None
    mix_type = audio_type

    if audio_type in ("silent", "music_only"):
        # Caso A/D: reemplazar todo
        mix_params = {
            "music_volume": 1.0,
            "voice_volume": 1.0,
            "music_start_sec": music_start_sec,
            "loop_music": True,
            "audio_type": audio_type,
        }

    elif audio_type == "voice_only":
        # Caso B: voz original + Miss Take de fondo
        # Si la voz empieza en segundo 0, bajar un poco más la música
        if first_voice_onset < 1.0:
            music_volume = 0.25
        else:
            music_volume = 0.35
        mix_params = {
            "music_volume": music_volume,
            "voice_volume": 1.0,
            "music_start_sec": music_start_sec,
            "loop_music": True,
            "audio_type": audio_type,
        }

    else:
        # Caso C: music_voice — separar voz con demucs
        logger.info("Caso C: separando voz con demucs...")
        demucs_output_dir = temp_dir / "demucs"
        # demucs necesita el audio en WAV; le pasamos el video directamente
        # (soporta MP4/MKV/MP3)
        vocals_path = separate_vocals(str(video_path), str(demucs_output_dir))

        if vocals_path is None:
            # Degradar a Caso B si demucs falló o está desactivado
            logger.warning("Demucs no disponible. Degradando a Caso B (voice_only).")
            audio_type = "voice_only"
            mix_type = "music_voice_fallback"
            mix_params = {
                "music_volume": 0.35,
                "voice_volume": 1.0,
                "music_start_sec": music_start_sec,
                "loop_music": True,
                "audio_type": "voice_only",
            }
        else:
            mix_params = {
                "music_volume": 0.40,
                "voice_volume": 0.90,
                "music_start_sec": music_start_sec,
                "loop_music": True,
                "audio_type": "music_voice",
            }

    # 4. Mezcla final
    output_path = temp_dir / f"output_{video_path.stem}_mixed.mp4"
    mix_video(
        video_path=str(video_path),
        music_path=str(music_path),
        vocals_path=vocals_path,
        mix_params=mix_params,
        output_path=str(output_path),
    )

    logger.info(f"=== Pipeline completado. Salida: {output_path} ===")

    return {
        "output_path": str(output_path),
        "song_name": song_name,
        "song_bpm": song_bpm,
        "video_bpm": round(video_bpm, 1),
        "mix_type": mix_type,
    }
