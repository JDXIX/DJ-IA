# DJ IA — Sistema Local de Mezcla Musical Autónoma ($0)

**DJ IA** es una aplicación local de gestión y mezcla musical autónoma pensada inicialmente para fiestas y reuniones sociales. La experiencia es **principalmente visual** (sin cuentas obligatorias, sin APIs de pago y sin depender de GPU): configuras el evento, el ambiente emocional, la intensidad y tus géneros/artistas; inicias con una canción elegida o con **«Sorpréndeme, DJ IA»**; y el sistema busca en YouTube (con respaldo local), analiza el audio, escala la energía por fases y ejecuta mezclas en vivo mientras puedes intervenir en cualquier momento sin cortar la música.

> **Versión actual:** `v1.0` (Primera versión funcional publicada — motor DSP DJ 100 % CPU, portable a cualquier PC Windows).

---

## Características principales

### 1. Experiencia visual y control en vivo
- **Sin cuentas ni registro obligatorio** (`RF-001`).
- **Contexto multidimensional independiente** (`RN-01`, `RN-02`): *Tipo de evento* (Fiesta, Cumpleaños, Celebración deportiva, personalizado...) + *Ambiente emocional* (Alegre, Despecho, Nostálgico, Energético, Romántico, Tranquilo, personalizado) + *Intensidad* (Tranquila, Moderada, Alta, Automática).
- **Sugerencias editables con foco inicial latino/ecuatoriano** y apertura total a cualquier género o idioma internacional (`RF-005`, `RF-006`).
- **Sets consecutivos o completos del mismo artista permitidos** (`RN-16`, p. ej. un set nostálgico de Marqués o un set de perreo de Jombriel), evitando únicamente repetir la misma canción (`RF-030`).
- **Intervención en vivo sin cortar la música:** búsqueda en tiempo real, cola editable (reordenar, eliminar en 1 clic), acciones manuales **«Siguiente»**, **«Agregar a cola»** y **«Mezclar ahora»** protegidas con **alertas explícitas de confirmación** (`RN-05`), y **«Siguiente ⏭»** en 1 clic en los controles en vivo (`RF-023`).
- **Cambio de ambiente en vivo** con selector explícito **«Cambio gradual»** vs. **«Lo antes posible»** (`RF-010`, `RF-050`).
- **Configuraciones favoritas** (`RF-011`) e **Historial automático de sesiones** (`RF-056`).

### 2. Cerebro musical y Motor DSP DJ (100 % CPU, $0)
- **Fases de la reunión (`PartyPhase`):** progresión automática `Calentamiento → Subida → Pico / Clímax → Respiro → Pico` con escalado progresivo de energía y BPM, más barra interactiva en vivo para sostener o saltar de fase.
- **Análisis acústico y armónico local (`librosa` + `scipy` + `pyloudnorm`):**
  - Tempo (BPM), rejilla de beats, *downbeats* y estabilidad rítmica.
  - **Tonalidad y Rueda de Camelot (`1A`–`12B`, `RF-027`)** para priorizar mezclas armónicamente compatibles.
  - **Detección de secciones estructurales (`RF-040`)** (`intro`, `verse`, `chorus_drop`, `breakdown`, `outro`) y primer `drop/coro`.
  - **Normalización automática de loudness EBU R128 (`-14 LUFS`, `RF-060`)** + soft-limiter `tanh` para evitar saltos de volumen entre videos de YouTube y grabaciones en vivo.
- **Motor Doble Deck (`Deck A` + `Deck B`) en Backend Python (`sounddevice` + `FFmpeg`):**
  - **`BEATMATCH_EQ_SWAP`:** alineación al downbeat + time-stretch sin alterar el tono (`FFmpeg librubberband` / `atempo`) + **EQ Butterworth de 3 bandas (`<250 Hz`, `250–3500 Hz`, `>3500 Hz`) con Bass-Swap** en el golpe 1 para que nunca choquen dos bombos.
  - **`VOCAL_BEAT_BLEND`:** cuando BPM y Camelot son altamente compatibles en `Subida`/`Pico`, separación armónico-percusiva ligera en CPU (`HPSS`) sobre la ventana de mezcla para cruzar percusión y voz antes del Bass-Swap.
  - **`FILTER_ECHO_DROP`:** barrido paso-altos (**HPF Sweep**) + retardo vectorizado **Echo-Out** para cambios de género/ritmo o entradas al coro/drop.
  - **`SAFE_FALLBACK`:** alternativa conservadora para cánticos deportivos y grabaciones con ritmo irregular (p. ej. barras de LDU Quito).
  - **Edición interna temporal no destructiva (`RF-041`, `RN-11`):** enlace `intro → coro` en memoria en fase `Pico` sin modificar archivos originales.

### 3. Resiliencia y continuidad de producción
- **Sobrevive a recargas del navegador (`RF-062`):** el motor de audio corre en el backend local Python, fuera de la pestaña web. Si recargas con `F5`, la música **no se corta** y la UI se reconecta por WebSocket (`10 Hz`) recuperando contexto, cola y progreso desde SQLite.
- **YouTube como fuente principal + respaldo local (`RF-015`, `RF-016`):** descarga anticipada en 2.º plano hacia caché temporal local (`data/cache/`) con límite LRU (`1.5 GB`), *pinning* de pista activa/siguiente y limpieza automática al finalizar (`RF-058`, `RF-061`).
- **Filtro estricto en recomendaciones automáticas (`RN-15`):** excluye videos `< 45 s`, mixes largos `> 10 min` y recopilaciones de 1 hora en búsquedas automáticas; en búsqueda manual puedes elegir cualquier duración.
- **Manejo de DRM / bloqueos de YouTube (`RF-017`, `RF-019`):** detecta videos protegidos con DRM sin romper el servidor y busca alternativas automáticamente.
- **Modo sin internet (`RF-059`):** ante pérdida temporal de red, continúa reproduciendo desde caché o biblioteca local (`data/local_music/`) con aviso no bloqueante y retoma YouTube al volver la conexión.

---

## Arquitectura y documentación técnica

DJ IA sigue un enfoque de **Monolito Modular Local** con **DDD + Clean Architecture en 4 carpetas** (`domain/`, `application/`, `interfaces/`, `infrastructure/` + `main.py` como *Composition Root*) y base de datos embebida **SQLite ACID** (`data/dj_ia.db`).

```text
DJ-IA/
├── backend/
│   ├── domain/            # Núcleo puro (CERO imports externos: entities, value_objects, services)
│   ├── application/       # Puertos ABC (IInputPort / IOutputPort) y casos de uso (casos_uso.py)
│   ├── interfaces/        # FastAPI REST (controlador_rest.py), WebSocket (controlador_ws.py) y DTOs Pydantic
│   ├── infrastructure/    # SQLite, YouTube (yt-dlp), Local, Analyzer, Motor DSP Doble Deck, Caché LRU
│   └── main.py            # Composition Root (sirve API, WebSocket y frontend/dist en 127.0.0.1:8000)
├── frontend/              # Interfaz web responsiva (React + TypeScript + Vite)
├── tests/                 # Suite pytest (pureza de dominio, reglas RN, DSP, SQLite, REST/WS)
├── docs/diagramas/        # 5 diagramas UML 2.5 en SVG vectorial puro + PNG 4K auditados
├── instalar_dj_ia.ps1     # Instalador portable de 1 clic para Windows ($0)
├── iniciar_dj_ia.ps1      # Lanzador inteligente (evita conflictos de puerto Errno 10048)
├── _Conocimiento/         # 5 archivos maestros fijos (espejo de ChatGPT: estado, bloques, decisiones, patrones)
├── _Plantillas/           # 4 plantillas operativas (inicio, cierre de chat, cierre del día, cierre de bloque)
├── Progreso/              # Foto viva (Estado_Desarrollo.md), notas de release y Bitacora/
├── requisitos.md          # Especificación de requisitos (v2.3)
└── diseno.md              # Documento de análisis, diseño, esquema SQLite y umbrales medidos
```

### Diagramas UML 2.5 (4K)
- **Componentes:** [`docs/diagramas/01_arquitectura_componentes.png`](docs/diagramas/01_arquitectura_componentes.png) ([SVG](docs/diagramas/01_arquitectura_componentes.svg))
- **Capas Clean Architecture + DIP:** [`docs/diagramas/02_arquitectura_capas_clean_dip.png`](docs/diagramas/02_arquitectura_capas_clean_dip.png) ([SVG](docs/diagramas/02_arquitectura_capas_clean_dip.svg))
- **Clases de Dominio (DDD):** [`docs/diagramas/03_diagrama_clases_ddd.png`](docs/diagramas/03_diagrama_clases_ddd.png) ([SVG](docs/diagramas/03_diagrama_clases_ddd.svg))
- **Secuencia (Mezcla e Intervención):** [`docs/diagramas/04_secuencia_mezcla_y_intervencion.png`](docs/diagramas/04_secuencia_mezcla_y_intervencion.png) ([SVG](docs/diagramas/04_secuencia_mezcla_y_intervencion.svg))
- **Estados (Sesión y Resiliencia):** [`docs/diagramas/05_estados_motor_y_sesion.png`](docs/diagramas/05_estados_motor_y_sesion.png) ([SVG](docs/diagramas/05_estados_motor_y_sesion.svg))

---

## Requisitos para replicar en cualquier PC Windows

- **Sistema Operativo:** Windows 10 / 11 (64-bit).
- **Python:** 3.11 o 3.12 (recomendado 3.11 por madurez de paquetes científicos/audio).
- **Node.js:** v18+ (para compilar `frontend/dist` la primera vez).
- **FFmpeg:** se instala automáticamente vía `winget` (`Gyan.FFmpeg`) con `instalar_dj_ia.ps1`.
- **Hardware:** cualquier CPU moderna + salida de audio estándar (no requiere GPU ni APIs de pago).

---

## Instalación y ejecución en 3 pasos (Windows)

### 1. Clonar el repositorio
```powershell
git clone https://github.com/JDXIX/DJ-IA.git
cd DJ-IA
```

### 2. Instalar dependencias (1 sola vez)
```powershell
powershell -ExecutionPolicy Bypass -File .\instalar_dj_ia.ps1
```
Esto instala `FFmpeg` (si falta), crea el entorno virtual `.venv`, instala `requirements.txt` y compila la interfaz web en `frontend/dist/`.

### 3. Iniciar DJ IA
```powershell
powershell -ExecutionPolicy Bypass -File .\iniciar_dj_ia.ps1
```
- Abre automáticamente **http://127.0.0.1:8000** en tu navegador.
- Si DJ IA ya estaba corriendo, solo abre la pestaña sin error `Errno 10048`; si otro programa ocupa el puerto `8000`, elige automáticamente el primer puerto libre en `8000..8010`.
- *(Opcional)* Puedes colocar archivos `MP3 / WAV / FLAC / M4A` en `data/local_music/` para usarlos como biblioteca de respaldo sin internet.

---

## Pruebas automatizadas

```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/test_dj_ia.py
```

Valida:
1. Pureza absoluta de `backend/domain/` (cero imports de frameworks ni infraestructura).
2. Rueda de Camelot y progresión de fases de la reunión (`WARMUP → BUILDUP → PEAK → COOLDOWN`).
3. Reglas de dominio (`RN-01`–`RN-16`, sets consecutivos del mismo artista, filtros `< 45 s / > 10 min`).
4. Estrategias DJ (`VOCAL_BEAT_BLEND`, `BEATMATCH_EQ_SWAP`, `FILTER_ECHO_DROP`, `SAFE_FALLBACK`).
5. Motor DSP real (`EQ Bass-Swap`, `HPF Sweep`, `Echo-Out` vectorizado, `Vocal Blend`, `-14 LUFS`) sin NaN, clipping ni silencios.
6. Persistencia SQLite ACID, favoritos, historial y política LRU de caché temporal.
7. Endpoints REST y WebSocket `/ws/session`.

---

## Notas conocidas y próximas mejoras (v2)

- **Videos con DRM en YouTube:** algunos videoclips oficiales tienen protección DRM impuesta por YouTube; DJ IA los detecta, los marca no mezclables y te sugiere elegir otra versión o usar «Sorpréndeme».
- **Primera canción de la sesión:** la primera ejecución de análisis con `librosa` puede tardar ~15–20 s por compilación JIT inicial de `numba`; a partir de la segunda pista baja a ~1–2 s.
- **Evolución v2 (mezclas creativas avanzadas):** separación neuronal de stems completa (`vocals` / `drums` / `bass` / `other` con `demucs` opcional) para mashups vocal-sobre-beat más prolongados, loops de buildup con redoble antes del drop y modo de solicitudes de invitados desde otros dispositivos.
