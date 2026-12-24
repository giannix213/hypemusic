# 🎵 Bot Mezclador de Música — Miss Take

## ¿Qué hace?

Este bot de Telegram recibe cualquier video, analiza automáticamente su audio (detecta BPM, si tiene voz, música de fondo o silencio), elige la canción de Miss Take con el BPM más cercano al del video, y devuelve el video mezclado listo para publicar en Instagram o TikTok. Si el video ya tiene música de fondo, usa demucs para separar la voz y reemplazar la música; si solo tiene voz, agrega la canción como fondo; si no tiene audio, reemplaza todo con la canción.

---

## Requisitos previos

- **Python 3.11+**
- **ffmpeg** instalado y en el PATH del sistema (necesario para `setup_songs.py` y el bot)
  - Windows: descarga desde [ffmpeg.org](https://ffmpeg.org/download.html) y agrega la carpeta `bin/` al PATH
  - Mac: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`
- Conexión a internet para instalar dependencias

---

## Configuración inicial

### 1. Copiar el proyecto

Copia o clona esta carpeta en tu equipo. Todos los archivos deben quedar en la misma carpeta.

### 2. Crear el bot en Telegram

1. Abre Telegram y busca `@BotFather`
2. Escribe `/newbot` y sigue las instrucciones
3. Copia el token que te da (formato: `123456789:ABCdef...`)

### 3. Generar el catálogo de canciones

Ejecuta este script **una sola vez** para copiar las canciones y analizar sus BPM:

```bash
pip install -r requirements.txt
python setup_songs.py
```

Verás una tabla con el nombre de cada canción y su BPM detectado. Esto genera `catalog.json` y la carpeta `songs/`.

### 4. Crear el archivo .env

Copia `.env.example` a `.env` y llena el token:

```bash
cp .env.example .env
```

Edita `.env`:

```
TELEGRAM_TOKEN=123456789:ABCdef_tu_token_aqui
SONGS_DIR=songs
TEMP_DIR=temp
USE_DEMUCS=true
```

### 5. Probar localmente

```bash
python bot.py
```

Busca tu bot en Telegram, envíale un video y espera la respuesta.

---

## Despliegue en Railway

### Requisitos
- Cuenta en [railway.app](https://railway.app)
- Node.js instalado (para la CLI de Railway)

### Pasos

**a) Instalar Railway CLI:**
```bash
npm install -g @railway/cli
```

**b) Iniciar sesión y crear proyecto:**
```bash
railway login
railway init
```

**c) Subir el proyecto:**
```bash
railway up
```

**d) Configurar la variable de entorno en el dashboard:**
- Ve a tu proyecto en [railway.app](https://railway.app)
- Abre la pestaña **Variables**
- Agrega: `TELEGRAM_TOKEN` = tu token de BotFather

**e) Incluir canciones y catálogo:**
Las carpetas `songs/` y `catalog.json` se suben como parte del repositorio (son archivos pequeños). Asegúrate de **no** incluirlas en `.gitignore`.

---

## Memoria y recursos

> ⚠️ **Importante:** demucs (separación de voz) requiere aproximadamente **2 GB de RAM**.

| Plan | RAM | ¿Funciona con demucs? |
|------|-----|----------------------|
| Railway Free | 512 MB | ❌ Crashea |
| Render Free | 512 MB | ❌ Crashea |
| Railway Starter (~$5/mes) | 512 MB–1 GB | ⚠️ Borderline |
| **Railway Pro (~$20/mes)** | **8 GB** | ✅ Recomendado |
| **DigitalOcean Droplet ($6/mes)** | **1 GB** | ✅ OK para Casos A/B/D |

**Para pruebas en plan gratuito:** agrega `USE_DEMUCS=false` en las variables de entorno. El bot seguirá funcionando para todos los casos excepto la separación de voz (Caso C), que degradará a mezcla simple.

---

## Limitaciones

- **Tamaño máximo de video:** 50 MB (límite de la API de Telegram)
- **Tiempo de procesamiento:**
  - Casos A, B, D (sin separación de voz): 10–30 segundos
  - Caso C (con demucs): 30–90 segundos

---

## Cómo usar

1. Abre Telegram y busca tu bot
2. Escribe `/start` para ver el mensaje de bienvenida
3. Envía cualquier video (hasta 50 MB)
4. Espera 30–60 segundos
5. Recibe tu video mezclado listo para publicar 🎵

---

## Estructura del proyecto

```
BOT MEZCLADOR DE MÚSICA TELEGRAM/
├── bot.py              # Bot principal (Telegram)
├── pipeline.py         # Orquestación del procesamiento
├── audio_analyzer.py   # Análisis de BPM y tipo de audio
├── catalog_manager.py  # Gestión del catálogo de canciones
├── stem_separator.py   # Separación de voz con demucs
├── mixer.py            # Mezcla final con ffmpeg
├── setup_songs.py      # Script de configuración inicial
├── requirements.txt    # Dependencias Python
├── Dockerfile          # Para despliegue en Railway
├── railway.toml        # Configuración de Railway
├── .env.example        # Plantilla de variables de entorno
├── songs/              # Canciones de Miss Take (generado por setup_songs.py)
├── temp/               # Archivos temporales (se limpian automáticamente)
└── catalog.json        # Catálogo de BPMs (generado por setup_songs.py)
```
