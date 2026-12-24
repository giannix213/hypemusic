"""
stem_separator.py — Separación de stems con demucs.
Extrae la voz del audio original para remezclarla con la canción de Miss Take.
"""

import logging
import os
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

_USE_DEMUCS = os.getenv("USE_DEMUCS", "true").lower() != "false"


def separate_vocals(audio_path: str, output_dir: str) -> str | None:
    """
    Ejecuta demucs para separar la voz del audio.

    Returns:
        Ruta al archivo vocals.wav, o None si demucs está desactivado o falla.
    """
    if not _USE_DEMUCS:
        logger.info("USE_DEMUCS=false — separación de voz desactivada.")
        return None

    audio_path = Path(audio_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Ejecutando demucs en: {audio_path.name}")
    try:
        result = subprocess.run(
            [
                "demucs",
                "--two-stems=vocals",
                "-o", str(output_dir),
                str(audio_path),
            ],
            capture_output=True,
            text=True,
            timeout=300,  # 5 minutos máximo
        )
        if result.returncode != 0:
            logger.warning(
                f"demucs terminó con error (código {result.returncode}):\n"
                f"{result.stderr}"
            )
            return None

        # demucs guarda en: output_dir/htdemucs/<stem>/<vocals.wav>
        # Buscar vocals.wav recursivamente
        vocals_candidates = list(output_dir.rglob("vocals.wav"))
        if not vocals_candidates:
            logger.warning("demucs terminó pero no se encontró vocals.wav.")
            return None

        vocals_path = vocals_candidates[0]
        logger.info(f"Voz separada en: {vocals_path}")
        return str(vocals_path)

    except subprocess.TimeoutExpired:
        logger.warning("demucs superó el tiempo límite (5 min). Continuando sin separación.")
        return None
    except FileNotFoundError:
        logger.warning(
            "demucs no está instalado o no se encuentra en PATH. "
            "Instala con: pip install demucs"
        )
        return None
    except Exception as e:
        logger.warning(f"Error inesperado en demucs: {e}")
        return None
