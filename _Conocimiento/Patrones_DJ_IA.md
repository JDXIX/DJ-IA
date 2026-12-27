# DJ IA — Patrones Comprobados y Antipatrones

Memoria técnica de reutilización crítica para no repetir errores ya resueltos.

## 1. Jerarquía de Fuente de Verdad
1. Código y comportamiento real verificado en ejecución / escucha audible.
2. Pruebas automatizadas (`tests/test_dj_ia.py`) y mediciones reales.
3. Documentos maestros (`requisitos.md`, `diseno.md`, `_Conocimiento/`).
4. Documentación oficial de cada librería (`FastAPI`, `librosa`, `scipy`, `FFmpeg`, `yt-dlp`, `React`).

## 2. Patrones Recomendados (SÍ reutilizar)
- **SQLite en Windows (`repositorio_sqlite.py` / `adaptador_gestor_cache.py`):** envolver cada conexión en `@contextmanager` con `try: with conn: yield conn finally: conn.close()` para liberar el handle de archivo inmediatamente en Windows.
- **DSP en tiempo real (`adaptador_motor_audio.py`):** toda operación dentro de `renderizar_bloque()` debe ser vectorizada con `numpy` o `scipy.signal.sosfilt(..., zi=...)` con estado continuo entre bloques (cero bucles muestra a muestra en Python puro y cero clics entre bloques).
- **Control de volumen sin latencia (`casos_uso.py` + `App.tsx`):** aplicar el volumen al motor de audio inmediatamente fuera de bloqueos largos y usar debounce corto (`80 ms`) en el slider de React.
- **Scripts PowerShell portables (`.ps1`):** escribir en **ASCII puro** (sin tildes ni guiones largos `—`) para evitar errores de parseo en Windows PowerShell 5.1 sin BOM; usar `npm.cmd` en lugar de `npm`.
- **Resiliencia con YouTube (`adaptador_youtube.py`):** intentar formato estándar + reintento multi-cliente (`android/tv`, `ios/mweb`), detectar mensajes de DRM explícitamente y devolver error controlado (nunca `500`).
- **Aislamiento de dominio (`backend/domain/`):** mantener un test AST automático que garantice cero imports de frameworks o infraestructura dentro de `domain/`.

## 3. Antipatrones Comprobados (NO repetir)
- **NO relajar el límite máximo de duración en recomendaciones automáticas:** descargar un mix de 89 min en WAV PCM ocupa ~950 MB en RAM y traba el audio y la UI.
- **NO usar `with sqlite3.connect(...) as conn:` sin `conn.close()` en Windows:** `with conn` hace commit/rollback pero deja el archivo bloqueado (`WinError 32`).
- **NO usar bucles `for i in range(frames)` dentro del callback de `sounddevice`:** provoca *buffer underruns* y cortes audibles.
- **NO disparar peticiones HTTP en cada tecla o píxel de slider sin debounce:** satura el backend y los logs.
- **NO usar caracteres UTF-8 especiales (`—`, comillas tipográficas) en archivos `.ps1` sin BOM:** Windows PowerShell 5.1 interpreta `0x94` como comilla de cierre y rompe el script.
- **NO prometer que cualquier video de YouTube es mezclable:** existen videoclips con DRM que deben marcarse `UNAVAILABLE` con aviso claro.
