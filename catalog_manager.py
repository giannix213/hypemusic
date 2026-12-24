"""
catalog_manager.py — Gestión del catálogo de canciones de Miss Take.
Detecta BPM de cada MP3 y guarda catalog.json.
"""

import json
import logging
import shutil
import tempfile
from pathlib import Path

import librosa
import numpy as np

logger = logging.getLogger(__name__)


def _safe_load_mp3(mp3_path: Path, sr: int = 22050, duration: float = 60) -> tuple:
    """
    Carga un MP3 con librosa. Si la ruta contiene caracteres no-ASCII (problema
    de libsndfile en Windows), copia el archivo a un directorio temporal ASCII primero.
    Si soundfile falla, intenta con audioread.
    """
    path_str = str(mp3_path)
    # Detectar si la ruta tiene caracteres fuera del rango ASCII
    needs_copy = any(ord(c) > 127 for c in path_str)

    def _load_from(p: Path):
        try:
            return librosa.load(str(p), sr=sr, mono=True, duration=duration)
        except Exception:
            # Fallback: convertir a WAV con audioread manualmente
            import audioread
            import numpy as np
            with audioread.audio_open(str(p)) as f:
                n_channels = f.channels
                native_sr = f.samplerate
                raw = []
                for block in f:
                    raw.append(np.frombuffer(block, dtype=np.int16).astype(np.float32) / 32768.0)
            if not raw:
                raise ValueError(f"audioread: sin datos de audio en {p}")
            audio = np.concatenate(raw)
            if n_channels > 1:
                audio = audio.reshape(-1, n_channels).mean(axis=1)
            # Resample si necesario
            if native_sr != sr:
                audio = librosa.resample(audio, orig_sr=native_sr, target_sr=sr)
            # Recortar a duration
            max_samples = int(duration * sr)
            audio = audio[:max_samples]
            return audio, sr

    if needs_copy:
        with tempfile.TemporaryDirectory(prefix="librosa_") as tmp:
            safe_name = "audio_tmp.mp3"
            tmp_path = Path(tmp) / safe_name
            shutil.copy2(mp3_path, tmp_path)
            return _load_from(tmp_path)
    else:
        return _load_from(mp3_path)


def build_catalog(songs_dir: str, catalog_path: str) -> list:
    """
    Recorre todos los MP3 en songs_dir, detecta BPM con librosa,
    guarda catalog.json en catalog_path y devuelve la lista.
    """
    songs_dir = Path(songs_dir)
    catalog_path = Path(catalog_path)

    mp3_files = sorted(songs_dir.glob("*.mp3"))
    if not mp3_files:
        logger.warning(f"No se encontraron MP3 en: {songs_dir}")
        return []

    catalog = []
    for mp3 in mp3_files:
        logger.info(f"Analizando BPM de: {mp3.name}")
        try:
            y, sr = _safe_load_mp3(mp3, sr=22050, duration=60)
            tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
            bpm = float(tempo) if np.isscalar(tempo) else float(tempo[0])
            entry = {
                "name": mp3.stem,
                "file": mp3.name,
                "bpm": round(bpm, 1),
            }
            catalog.append(entry)
            logger.info(f"  {mp3.name}: {bpm:.1f} BPM")
        except Exception as e:
            logger.error(f"  Error procesando {mp3.name}: {e}")

    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    with open(catalog_path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    logger.info(f"Catálogo guardado en: {catalog_path} ({len(catalog)} canciones)")
    return catalog


def find_best_match(target_bpm: float, catalog_path: str) -> dict:
    """
    Devuelve la entrada del catálogo cuyo BPM está más cerca de target_bpm.
    Si target_bpm es 0 o inválido, devuelve la primera canción.
    """
    catalog_path = Path(catalog_path)

    if not catalog_path.exists():
        raise FileNotFoundError(
            f"catalog.json no encontrado en: {catalog_path}. "
            "Ejecuta setup_songs.py primero."
        )

    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    if not catalog:
        raise ValueError("El catálogo está vacío.")

    if not target_bpm or target_bpm <= 0:
        logger.warning("BPM inválido; devolviendo primera canción del catálogo.")
        return catalog[0]

    best = min(catalog, key=lambda entry: abs(entry["bpm"] - target_bpm))
    logger.info(
        f"Mejor match para {target_bpm:.1f} BPM → {best['name']} ({best['bpm']} BPM)"
    )
    return best
