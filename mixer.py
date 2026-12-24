"""
mixer.py — Mezcla final de video + música de Miss Take.
Usa ffmpeg-python para combinar pistas de audio.
"""

import logging
from pathlib import Path

import ffmpeg

logger = logging.getLogger(__name__)

MAX_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB


def mix_video(
    video_path: str,
    music_path: str,
    vocals_path: str | None,
    mix_params: dict,
    output_path: str,
) -> str:
    """
    Mezcla el video con la canción seleccionada de Miss Take.

    mix_params keys:
        music_volume    (float, 0.0–1.0)
        voice_volume    (float, 0.0–1.0)
        music_start_sec (float)
        loop_music      (bool)
        audio_type      (str: "silent"|"voice_only"|"music_voice"|"music_only")

    Returns:
        Ruta al archivo de salida (output_path).
    """
    video_path = Path(video_path)
    music_path = Path(music_path)
    output_path = Path(output_path)

    music_volume = float(mix_params.get("music_volume", 1.0))
    voice_volume = float(mix_params.get("voice_volume", 1.0))
    music_start_sec = float(mix_params.get("music_start_sec", 0.0))
    loop_music = bool(mix_params.get("loop_music", True))
    audio_type = mix_params.get("audio_type", "silent")

    logger.info(
        f"Mezclando: audio_type={audio_type}, music_volume={music_volume}, "
        f"voice_volume={voice_volume}, music_start={music_start_sec}s, loop={loop_music}"
    )

    # Duración del video
    probe = ffmpeg.probe(str(video_path))
    video_duration = float(probe["format"]["duration"])
    logger.info(f"Duración del video: {video_duration:.1f}s")

    # Duración de la canción
    music_probe = ffmpeg.probe(str(music_path))
    music_duration = float(music_probe["format"]["duration"])
    music_available = music_duration - music_start_sec
    logger.info(f"Duración canción disponible: {music_available:.1f}s")

    # Stream de video (sin audio)
    video_input = ffmpeg.input(str(video_path))
    video_stream = video_input.video

    # Stream de música con offset de inicio
    if loop_music and music_available < video_duration:
        music_input = ffmpeg.input(str(music_path), stream_loop=-1, ss=music_start_sec)
        logger.info("Música en loop activado.")
    else:
        music_input = ffmpeg.input(str(music_path), ss=music_start_sec)

    music_audio = music_input.audio

    # Ajustar volumen de la música
    music_audio = music_audio.filter("volume", music_volume)

    # Recortar música si es más larga que el video y agregar fade-out
    if music_available >= video_duration:
        fade_start = max(0.0, video_duration - 2.0)
        music_audio = music_audio.filter("atrim", duration=video_duration)
        music_audio = music_audio.filter(
            "afade", type="out", start_time=fade_start, duration=2.0
        )
        logger.info(f"Música recortada a {video_duration:.1f}s con fade-out en {fade_start:.1f}s")

    # Construir mezcla de audio según el caso
    if audio_type in ("silent", "music_only"):
        # Caso A/D: reemplazar audio completamente con la canción
        logger.info("Caso A/D: reemplazando audio con Miss Take.")
        output_audio = music_audio

    elif audio_type == "voice_only":
        # Caso B: mezclar audio original del video + Miss Take de fondo
        logger.info("Caso B: voz original + Miss Take de fondo.")
        original_audio = video_input.audio.filter("volume", 1.0)
        output_audio = ffmpeg.filter([original_audio, music_audio], "amix", inputs=2, duration="first")

    elif audio_type == "music_voice" and vocals_path is not None:
        # Caso C: voz separada + Miss Take
        logger.info("Caso C: voz separada (demucs) + Miss Take.")
        vocals_input = ffmpeg.input(str(vocals_path)).audio.filter("volume", voice_volume)
        output_audio = ffmpeg.filter([vocals_input, music_audio], "amix", inputs=2, duration="first")

    else:
        # Fallback: mismo que voice_only
        logger.info("Fallback (music_voice sin vocals_path): voz original + Miss Take.")
        original_audio = video_input.audio.filter("volume", 1.0)
        output_audio = ffmpeg.filter([original_audio, music_audio], "amix", inputs=2, duration="first")

    # Render final
    output_path.parent.mkdir(parents=True, exist_ok=True)
    (
        ffmpeg
        .output(
            video_stream,
            output_audio,
            str(output_path),
            vcodec="libx264",
            acodec="aac",
            audio_bitrate="192k",
            preset="fast",
            crf=23,
            movflags="+faststart",
            t=video_duration,  # asegurar que la salida no sea más larga que el video
        )
        .overwrite_output()
        .run(capture_stdout=True, capture_stderr=True)
    )

    # Verificar tamaño de salida
    output_size = output_path.stat().st_size
    if output_size > MAX_SIZE_BYTES:
        logger.warning(
            f"Archivo de salida ({output_size / 1024 / 1024:.1f} MB) supera 50 MB. "
            "Telegram podría rechazarlo."
        )

    logger.info(f"Video mezclado guardado en: {output_path} ({output_size / 1024 / 1024:.1f} MB)")
    return str(output_path)
