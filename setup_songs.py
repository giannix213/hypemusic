"""
setup_songs.py — Script de configuración inicial (ejecutar una sola vez).
Copia las canciones de Miss Take al directorio songs/ y genera catalog.json.
"""

import shutil
import sys
from pathlib import Path

# Rutas
SCRIPT_DIR = Path(__file__).parent
SONGS_SOURCE = Path(
    r"d:\HYPE Music & Artists\PRODUCCIÓN MUSICAL\MISS TAKE\CANCIONES\Canciones"
)
SONGS_DEST = SCRIPT_DIR / "songs"
CATALOG_PATH = SCRIPT_DIR / "catalog.json"

EXPECTED_SONGS = [
    "Al fin.mp3",
    "Amor de mis amores.mp3",
    "Another place.mp3",
    "Chocolate.mp3",
    "Hace tiempo.mp3",
    "I wonder.mp3",
    "Let it happen.mp3",
    "Lost.mp3",
]


def main():
    print("=" * 60)
    print("  Setup — Bot Mezclador de Música Miss Take")
    print("=" * 60)

    # Verificar fuente
    if not SONGS_SOURCE.exists():
        print(f"\n❌ No se encontró el directorio de canciones:")
        print(f"   {SONGS_SOURCE}")
        print("\nVerifica que la ruta sea correcta y vuelve a intentarlo.")
        sys.exit(1)

    SONGS_DEST.mkdir(parents=True, exist_ok=True)

    # Copiar canciones
    print(f"\n📁 Copiando canciones desde:")
    print(f"   {SONGS_SOURCE}")
    print(f"   → {SONGS_DEST}\n")

    missing = []
    copied = []
    for song_name in EXPECTED_SONGS:
        src = SONGS_SOURCE / song_name
        dst = SONGS_DEST / song_name
        if src.exists():
            shutil.copy2(src, dst)
            size_kb = src.stat().st_size // 1024
            print(f"  ✅ {song_name} ({size_kb} KB)")
            copied.append(song_name)
        else:
            print(f"  ❌ FALTANTE: {song_name}")
            missing.append(song_name)

    if missing:
        print(f"\n⚠️  Faltan {len(missing)} canción(es). El catálogo se generará con las disponibles.")
    else:
        print(f"\n✅ Todas las canciones copiadas correctamente.")

    if not copied:
        print("\n❌ No hay canciones para analizar. Abortando.")
        sys.exit(1)

    # Generar catálogo
    print("\n🎵 Analizando BPM de cada canción (puede tardar 1-2 minutos)...\n")

    # Importar aquí para que los errores de dependencias sean claros
    try:
        import catalog_manager
    except ImportError as e:
        print(f"❌ Error importando catalog_manager: {e}")
        print("   Asegúrate de haber instalado: pip install -r requirements.txt")
        sys.exit(1)

    catalog = catalog_manager.build_catalog(str(SONGS_DEST), str(CATALOG_PATH))

    if not catalog:
        print("❌ No se pudo generar el catálogo.")
        sys.exit(1)

    # Tabla de resultados
    print("\n" + "=" * 50)
    print(f"  {'Canción':<35} {'BPM':>8}")
    print("=" * 50)
    for entry in catalog:
        print(f"  {entry['name']:<35} {entry['bpm']:>8.1f}")
    print("=" * 50)
    print(f"\n✅ catalog.json guardado en: {CATALOG_PATH}")
    print(f"   {len(catalog)} canciones indexadas.\n")

    if missing:
        print(f"⚠️  Canciones faltantes que no se indexaron:")
        for m in missing:
            print(f"   - {m}")
        print()

    print("🚀 Listo para usar. Ahora ejecuta: python bot.py\n")


if __name__ == "__main__":
    main()
