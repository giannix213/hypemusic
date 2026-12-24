"""
audio_analyzer.py — Análisis de audio del video entrante.
Detecta BPM, tipo de audio (voz/música/silencio) y onsets.
"""

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np


def _safe_load(audio_path: Path, sr: int = 22050, mono: bool = True, duration: float = None) -> tuple:
    """
    Carga audio con librosa. Copia a ruta ASCII temporal si la ruta
    contiene caracteres no-ASCII (problema de libsndfile en Windows).
    """
    path_str = str(audio_path)
    needs_copy = any(ord(c) > 127 for c in path_str)
    if needs_copy:
        with tempfile.NamedTemporaryFile(suffix=audio_path.suffix, delete=False, prefix="lrosa_") as f:
            tmp_path = Path(f.name)
        shutil.copy2(audio_path, tmp_path)
        try:
            if duration:
                return librosa.load(str(tmp_path), sr=sr, mono=mono, duration=duration)
            return librosa.load(str(tmp_path), sr=sr, mono=mono)
        finally:
            tmp_path.unlink(missing_ok=True)
    if duration:
        return librosa.load(path_str, sr=sr, mono=mono, duration=duration)
    return librosa.load(path_str, sr=sr, mono=mono)

logger = logging.getLogger(__name__)

def analyze_video(video_path: str) -> dict:
    """
    Extrae el audio del video y analiza sus características.

    Returns:
        {
            has_voice: bool,
            has_music: bool,
            bpm: float,
            first_voice_onset: float,
            energy_onsets: list[float]
        }
    """
    video_path = Path(video_path)
    logger.info(f"Analizando video: {video_path.name}")

    # Extraer audio a WAV temporal
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        audio_tmp = Path(tmp.name)

    try:
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(video_path),
                "-vn",
                "-acodec", "pcm_s16le",
                "-ar", "22050",
                "-ac", "1",
                str(audio_tmp),
            ],
            check=True,
            capture_output=True,
        )
        logger.info("Audio extraído correctamente del video.")
    except subprocess.CalledProcessError as e:
        logger.warning(f"ffmpeg no pudo extraer audio: {e.stderr.decode()}")
        # Devolver valores por defecto si no hay audio
        return {
            "has_voice": False,
            "has_music": False,
            "bpm": 90.0,
            "first_voice_onset": 0.0,
            "energy_onsets": [],
        }

    try:
        y, sr = librosa.load(str(audio_tmp), sr=22050, mono=True)

        # --- BPM ---
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        bpm = float(tempo) if np.isscalar(tempo) else float(tempo[0])
        logger.info(f"BPM detectado: {bpm:.1f}")

        # --- Detectar voz (300 Hz – 3000 Hz) ---
        S = np.abs(librosa.stft(y))
        freqs = librosa.fft_frequencies(sr=sr)
        voice_mask = (freqs >= 300) & (freqs <= 3000)
        voice_energy = float(np.mean(S[voice_mask, :]))
        total_energy = float(np.mean(S)) if np.mean(S) > 0 else 1e-9
        voice_ratio = voice_energy / total_energy
        has_voice = voice_ratio > 0.25
        logger.info(f"Energía de voz (ratio): {voice_ratio:.3f} → has_voice={has_voice}")

        # --- Detectar música (complejidad espectral / armónicos por encima de voz) ---
        high_mask = freqs > 3000
        harmonic, _ = librosa.effects.hpss(y)
        harmonic_energy = float(np.mean(np.abs(librosa.stft(harmonic)[high_mask, :])))
        harmonic_ratio = harmonic_energy / (total_energy + 1e-9)
        has_music = harmonic_ratio > 0.05
        logger.info(f"Contenido armónico (ratio): {harmonic_ratio:.3f} → has_music={has_music}")

        # --- Primer onset de voz ---
        y_voice = librosa.effects.harmonic(y)  # reduce percusión para aislar voz
        voice_band = librosa.stft(y_voice)
        voice_band[~voice_mask, :] = 0
        y_voice_filtered = librosa.istft(voice_band)
        voice_onsets = librosa.onset.onset_detect(
            y=y_voice_filtered, sr=sr, units="time"
        )
        first_voice_onset = float(voice_onsets[0]) if len(voice_onsets) > 0 else 0.0

        # --- Energy onsets generales ---
        energy_onsets_raw = librosa.onset.onset_detect(y=y, sr=sr, units="time")
        energy_onsets = [float(o) for o in energy_onsets_raw]

        return {
            "has_voice": has_voice,
            "has_music": has_music,
            "bpm": bpm,
            "first_voice_onset": first_voice_onset,
            "energy_onsets": energy_onsets,
        }

    finally:
        audio_tmp.unlink(missing_ok=True)


def detect_audio_type(audio_path: str) -> str:
    """
    Detecta el tipo de audio de un archivo.

    Returns uno de: "silent", "voice_only", "music_voice", "music_only"
    """
    audio_path = Path(audio_path)
    logger.info(f"Detectando tipo de audio: {audio_path.name}")

    try:
        y, sr = _safe_load(audio_path, sr=22050, mono=True, duration=30)
    except Exception as e:
        logger.warning(f"No se pudo cargar el audio para detectar tipo: {e}")
        return "silent"

    rms = float(np.sqrt(np.mean(y ** 2)))
    if rms < 0.001:
        logger.info("Audio casi silencioso → silent")
        return "silent"

    S = np.abs(librosa.stft(y))
    freqs = librosa.fft_frequencies(sr=sr)
    total_energy = float(np.mean(S)) + 1e-9

    voice_mask = (freqs >= 300) & (freqs <= 3000)
    voice_ratio = float(np.mean(S[voice_mask, :])) / total_energy

    high_mask = freqs > 3000
    harmonic, _ = librosa.effects.hpss(y)
    harmonic_ratio = float(np.mean(np.abs(librosa.stft(harmonic)[high_mask, :]))) / total_energy

    has_voice = voice_ratio > 0.25
    has_music = harmonic_ratio > 0.05

    if has_voice and has_music:
        result = "music_voice"
    elif has_voice:
        result = "voice_only"
    elif has_music:
        result = "music_only"
    else:
        result = "silent"

    logger.info(
        f"voice_ratio={voice_ratio:.3f}, harmonic_ratio={harmonic_ratio:.3f} → {result}"
    )
    return result
