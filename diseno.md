# DJ IA — Documento de Análisis y Diseño Técnico

**Versión:** 1.0  
**Etapa del ciclo de vida:** 2. Análisis y Diseño  
**Estado:** Implementado y verificado (Etapa 3 y pruebas automatizadas cerradas con motor DSP DJ real)  
**Fuente de requisitos:** [requisitos.md](requisitos.md) v1.2 (`RF-001`–`RF-062`, `RN-01`–`RN-16`, `RNF-01`–`RNF-10`, `HU-01`–`HU-10`)  
**Objetivo de costo:** $0 en APIs, licencias, servicios y servidores obligatorios

---

## 1. Inspección del entorno Windows (verificado)

| Recurso | Estado actual | Observación técnica |
|---|---|---|
| CPU / RAM / Disco | Intel Core i7-14650HX (16C / 24T), 15.71 GB RAM, 240.63 GB libres en `C:` | Sobra capacidad para análisis acústico + mezcla doble deck local en tiempo real. |
| Python | **3.11** (`AppData\Local\Python\pythoncore-3.11-64\python.exe`) y **3.14** (`C:\Python314\python.exe`) | Se selecciona **Python 3.11** por compatibilidad madura de librerías científicas y de audio en Windows. |
| Node.js / npm | `v24.16.0` / `npm.cmd 11.13.0` | PowerShell bloquea `npm.ps1`; usar `npm.cmd` para el frontend. |
| Git / Winget | Instalados (`git`, `winget v1.30.320`) | Listos para control de versiones e instalación controlada cuando se autorice. |
| Navegador | Google Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`) | Usado en el pipeline de diagramas 4K y pruebas UI de escritorio. |
| `ffmpeg` / `ffprobe` | **Instalado (`FFmpeg 9.1 full_build`)** | Compilado con `librubberband`, `atempo` y `loudnorm`. |
| `yt-dlp` y libs audio | **Instalado en `.venv` (Python 3.11.9)** | `fastapi`, `uvicorn`, `pydantic`, `yt-dlp`, `numpy`, `scipy`, `librosa`, `pyloudnorm`, `soundfile`, `sounddevice`, `pytest`, `httpx`. |

---

## 2. Decisiones de arquitectura y stack técnico ($0)

### 2.1. Estilo arquitectónico
- **Monolito Modular Local** aplicando **DDD + Clean Architecture en 4 capas exactas** (`domain/`, `application/`, `interfaces/`, `infrastructure/`) + `main.py` como *Composition Root*.
- **Por qué NO microservicios ni Camunda/Zeebe:** DJ IA corre en **una sola PC Windows** con costo $0 y requiere audio continuo de baja latencia entre módulos. Distribuir procesos o agregar un orquestador BPMN externo añadiría latencia, consumo de memoria y complejidad operativa sin beneficio real para P0.

### 2.2. Stack tecnológico definitivo (propuesto, costo $0)

| Capa | Tecnología | Justificación |
|---|---|---|
| Backend / API local | **Python 3.11 + FastAPI + Uvicorn + Pydantic v2** | Asíncrono, liviano, ideal para exponer REST + WebSocket (`10–15 Hz`) y convivir con DSP/audio en Python. |
| Motor de audio (backend nativo) | **`sounddevice` (PortAudio/WASAPI) + `ffmpeg` + `numpy`** | Doble deck (`Deck A` + `Deck B`) en PCM float32 44.1 kHz hacia **una sola salida principal de Windows** (`RF-034`). **Ventaja clave (`RF-062`):** si la pestaña del navegador se recarga por error, la música **NO se corta**. |
| Time-stretch / Beatmatch | **`ffmpeg` (`rubberband` / `atempo`)** | Ajuste de tempo **sin deformar el tono** (`RF-036`) con fallback seguro (`RF-038`) cuando el ritmo sea irregular. |
| Análisis acústico + Loudness | **`librosa` + `scipy` + `pyloudnorm` + `soundfile`** | BPM, estabilidad rítmica, beats, energía, puntos candidatos de mezcla y normalización EBU R128 (`-14 LUFS`, `RF-060`). Todo local, $0. |
| Fuente principal (YouTube) | **`yt-dlp` + `ffmpeg`** | Búsqueda y descarga temporal hacia caché local de sesión sin API oficial de pago (`RF-016`), sujeto a verificación temprana de factibilidad. |
| Persistencia local | **SQLite (`data/dj_ia.db`)** | Cero servidor, transacciones ACID, portátil y suficiente para 1 sesión activa y trazabilidad (`RNF-09`). |
| Frontend web responsivo | **React + TypeScript + Vite** | Interfaz visual fluida sin salir de la sesión (`RF-024`), servida por FastAPI en producción local (`127.0.0.1:8000`). |

---

## 3. Estructura de carpetas y módulos (DDD + Clean Architecture)

```text
DJ-IA/
├── AGENTS.md
├── requisitos.md
├── diseno.md
├── estado_actual.md
├── docs/
│   └── diagramas/                         # 5 diagramas UML 2.5 (.svg puro + .png 4K)
├── data/                                  # Creado en ejecución (no versionar en git)
│   ├── dj_ia.db                           # Base de datos SQLite local (ACID)
│   └── cache/                             # Caché temporal LRU de audio (auto-limpieza)
├── backend/
│   ├── domain/                            # Núcleo puro: CERO imports externos
│   │   ├── entidades.py                   # Sesion, Pista, ElementoCola, PlanTransicion, EventoSesion, EntradaCacheAudio
│   │   ├── objetos_valor.py               # @dataclass(frozen=True) + Enums (ContextoMusical, PerfilAcustico, etc.)
│   │   └── servicios.py                   # ServicioPuntuacionPistas, ServicioPlanificadorTransiciones
│   ├── application/
│   │   ├── puertos.py                     # Interfaces ABC IInputPort / IOutputPort + Commands/Queries
│   │   └── casos_uso.py                   # Orquestación P0, cancelación limpia Deck B, logging de decisiones
│   ├── interfaces/
│   │   ├── controlador_rest.py            # Endpoints FastAPI (solo traduce JSON <-> Commands/Queries)
│   │   ├── controlador_ws.py              # WebSocket /ws/session (telemetría 10-15 Hz)
│   │   └── dto.py                         # Esquemas Pydantic v2
│   ├── infrastructure/
│   │   ├── repositorio_sqlite.py          # Repositorio SQLite ACID
│   │   ├── adaptador_youtube.py           # yt-dlp + ffmpeg (búsqueda y descarga temporal)
│   │   ├── adaptador_biblioteca_local.py  # Respaldo MP3 / WAV / FLAC / M4A
│   │   ├── adaptador_analizador_audio.py  # librosa, scipy, pyloudnorm
│   │   ├── adaptador_motor_audio.py       # Doble deck PCM float32, time-stretch, sounddevice
│   │   └── adaptador_gestor_cache.py      # Control de espacio LRU + pinning + limpieza al cerrar
│   └── main.py                            # Composition Root (inyección de dependencias + arranque)
└── frontend/                              # React + TypeScript + Vite (UI visual responsiva)
```

---

## 4. Modelo de datos — SQLite local (`data/dj_ia.db`)

| Tabla | Propósito | Columnas principales (PK/FK) |
|---|---|---|
| `sessions` | Estado vivo y recuperable de la sesión (`RF-062`). | `session_id` (PK, TEXT UUID), `status`, `event_type`, `mood`, `intensity`, `genres_json`, `artists_json`, `allow_artist_set`, `active_deck`, `master_volume`, `muted`, `offline_mode`, `started_at`, `updated_at` |
| `tracks` | Catálogo descubierto (YouTube y respaldo local). | `track_id` (PK), `source_type`, `external_id` (UNIQUE con `source_type`), `title`, `artist`, `duration_seconds`, `thumbnail_url`, `availability` |
| `musical_profiles` | Caché del análisis híbrido de cada pista (`RF-026`). | `track_id` (PK/FK → `tracks`), `bpm`, `rhythm_stability`, `energy_score`, `beat_timestamps_json`, `cue_in_seconds`, `cue_out_seconds`, `integrated_lufs`, `true_peak_db`, `gain_adjustment_db`, `detected_genres_json`, `detected_moods_json`, `region_tag`, `source_keywords_json` |
| `queue_items` | Cola combinada de pedidos fijos y sugerencias IA (`RN-08`). | `item_id` (PK), `session_id` (FK → `sessions`), `track_id` (FK → `tracks`), `position`, `origin`, `confirmed_by_user`, `added_at` |
| `session_events` | Memoria cronológica de la sesión (`RF-028`). | `event_id` (PK), `session_id` (FK → `sessions`), `track_id` (FK → `tracks`, nullable), `action_type`, `details`, `occurred_at` |
| `cache_entries` | Control LRU del caché temporal en disco (`RF-058`). | `cache_id` (PK), `track_id` (FK → `tracks`, UNIQUE), `local_file_path`, `size_bytes`, `last_accessed_at`, `pinned_for_playback` |
| `decision_logs` | Trazabilidad explicable de selección y transiciones (`RNF-09`). | `log_id` (PK), `session_id` (FK → `sessions`), `from_track_id`, `to_track_id`, `strategy`, `score_breakdown_json`, `reason`, `created_at` |

**Política de caché temporal (`RF-058`):** límite configurable (valor inicial propuesto a validar en prueba de factibilidad: `1.5 GB`). Las pistas con `pinned_for_playback = 1` (activa y siguiente preparada) **nunca** se eliminan. Al superar el límite se borran las pistas menos usadas recientemente (`LRU`). Al confirmar **Finalizar / Nueva sesión** se elimina el contenido de `data/cache/`.

---

## 5. Contratos de comunicación (REST + WebSocket)

| Método / Canal | Ruta | Propósito |
|---|---|---|
| `GET` | `/api/config/suggestions` | Sugiere géneros y artistas según evento, emoción e intensidad (priorizando repertorio latino/ecuatoriano + apertura global, `RF-005`/`RF-006`). |
| `POST` | `/api/session/start` | Crea o inicia sesión con contexto elegido y pista inicial confirmada o modo «Sorpréndeme» (`HU-01`, `HU-02`). |
| `GET` | `/api/session/current` | Recupera estado completo de sesión, pista activa, siguiente y cola (recuperación tras recarga, `RF-062`). |
| `PATCH` | `/api/session/context` | Actualiza evento, ambiente, intensidad o preferencias indicando `pace: GRADUAL | AS_SOON_AS_POSSIBLE` (`RF-010`, `RF-050`). |
| `GET` | `/api/search?q=...&source=all` | Busca en YouTube y biblioteca local devolviendo `availability` clara (`RF-012`, `RF-013`, `RF-017`). Sin filtro de duración en búsqueda manual (`RN-15`). |
| `POST` | `/api/session/queue` | Incorpora pista confirmada como `USER_NEXT`, `USER_QUEUE` o `USER_MIX_NOW` (cancela limpiamente precarga previa si aplica). |
| `DELETE` | `/api/session/queue/{item_id}` | Elimina elemento de cola en 1 clic (`RF-049`). |
| `PUT` | `/api/session/queue/reorder` | Reordena cola preservando continuidad del deck activo (`RF-049`). |
| `POST` | `/api/player/skip` | Salta la pista actual en 1 clic con transición rápida y limpia (`RF-023`). |
| `POST` | `/api/player/pause` · `/resume` | Pausa o reanuda manteniendo posición, cola y caché. |
| `PATCH` | `/api/player/volume` | Ajusta `masterVolume` (`0.0–1.0`) o `muted` (`RF-060`). |
| `POST` | `/api/session/finalize` | Ejecuta `fade-out` corto, limpia `data/cache/` y cierra sesión (`RF-061`). |
| `WS` | `/ws/session` | Envía estado en vivo (`10–15 Hz`): `activeDeck`, posición, duración, progreso, pista siguiente en preparación, estado de transición, `offlineMode`, alertas no bloqueantes y cola actualizada. |

---

## 6. Motor de mezcla y clasificación híbrida (3 capas, sin entrenar modelo propio)

### 6.1. Clasificación híbrida (`RF-026`, `RF-029`)
1. **Capa 1 — Acústica local (`librosa`, `scipy`, `pyloudnorm`):** estima BPM, estabilidad rítmica (`rhythmStability`), energía (`energyScore`), marcas de beat, puntos candidatos de entrada/salida y loudness integrado (`integratedLufs` / `gainAdjustmentDb` hacia `-14 LUFS`).
2. **Capa 2 — Semántica y metadatos:** diccionario/taxonomía inicial de géneros, regiones y emociones (prioridad inicial latino/ecuatoriana + internacional) cruzado con título, canal, artista y términos de búsqueda de YouTube. Resuelve emoción incluso cuando la energía acústica es alta (p. ej., despecho con ritmo bailable).
3. **Capa 3 — Memoria de sesión (`TrackScoringService`):** pondera afinidad contextual, evolución de intensidad (`RF-031`), compatibilidad de transición y variedad. **Evita repetir la misma canción (`RF-030`), pero permite encadenar canciones o sets completos del mismo artista (`RN-16`)** (p. ej., set nostálgico de Marqués o perreo de Jombriel). En búsquedas automáticas aplica `45 s ≤ duration ≤ 600 s` (`RN-15`).

### 6.2. Estrategias de transición (`TransitionPlannerService`) y Motor DSP Real (100 % CPU, portable)
- **Fases de la reunión (`PartyPhase`):** progresión automática `WARMUP → BUILDUP → PEAK → COOLDOWN → PEAK` (escalando energía y BPM de +0 a +6 BPM en `BUILDUP`/`PEAK`), con opción en pantalla de sostener/saltar de fase o volver a **Auto**.
- **Rueda de Camelot (`1A`–`12B`, `RF-027`):** estimada vía cromagrama (`librosa.feature.chroma_stft` + perfiles Krumhansl-Schmuckler) para elegir mezclas armónicas compatibles.
- **Secciones estructurales (`RF-040`):** detección por energía en bloques de 8 s (`intro`, `verse`, `chorus_drop`, `breakdown`, `outro`) y primer `drop_seconds` para entrar directo al pre-coro/drop en `PEAK`.
- **`VOCAL_BEAT_BLEND`:** cuando BPM y Camelot son altamente compatibles en `BUILDUP`/`PEAK`; separa capa percusiva en CPU con `librosa.effects.hpss` solo sobre la ventana de mezcla para cruzar beat/percusión debajo de la voz antes del Bass-Swap.
- **`BEATMATCH_EQ_SWAP` (`RF-036`):** alineación al *downbeat*, time-stretch pitch-preserving (`rubberband`/`atempo`), **EQ Butterworth de 3 bandas (`<250 Hz`, `250–3500 Hz`, `>3500 Hz`)** con **Bass-Swap en el golpe 1** para que nunca choquen dos bombos.
- **`FILTER_ECHO_DROP` (`RF-038`):** para cambios de ritmo/género; barrido paso-altos progresivo (**HPF Sweep**) + retardo **Echo-Out** (0.35 s) hacia el drop/coro entrante.
- **Edición interna temporal (`RF-041`, `RN-11`):** enlace no destructivo `intro → coro/drop` con micro-crossfade de 60 ms en memoria cuando aplica en `PEAK`.
- **`SAFE_FALLBACK` (`RF-044`, `RN-10`):** para cánticos deportivos/grabaciones irregulares o fallo de análisis; fade suave conservador con echo ligero.
- **Portabilidad Windows (`$0`, sin GPU):** `instalar_dj_ia.ps1` prepara `FFmpeg`, `.venv` Python 3.11 y `frontend/dist` en cualquier PC; `iniciar_dj_ia.ps1` detecta si DJ IA ya está activo (evitando `Errno 10048`) o elige automáticamente el primer puerto libre en `8000..8010`.

---

## 7. Flujo visual de pantallas y matriz de confirmaciones (`RN-05`)

Flujo de pantallas (navegación sin cortar el audio en reproducción, `RF-024`):
1. **Inicio:** botón principal **«Iniciar sesión musical»**.
2. **Configuración rápida (sin cuenta):** selección independiente de *Evento*, *Ambiente emocional*, *Intensidad* y *Géneros/Artistas* sugeridos (editables).
3. **Primera pista:** buscador manual con alerta de confirmación **o** botón directo **«Sorpréndeme, DJ IA»**.
4. **Sesión en vivo:** pista actual + progreso + contexto visible + estado de preparación de la siguiente pista + cola editable + controles mínimos (`Pausar/Reanudar`, `Siguiente`, `Volumen/Mute`) + botón de búsqueda y editor de ambiente (`Cambio gradual` / `Lo antes posible`) + `Finalizar / Nueva sesión`.

| Acción del usuario | ¿Lleva alerta explícita de confirmación? | Justificación |
|---|---|---|
| Iniciar con canción buscada manualmente | **Sí** | Evita arrancar la pista equivocada (`RF-014`, `RN-05`). |
| «Sorpréndeme, DJ IA» | No | Acción explícita para delegar al sistema (`RF-021`). |
| «Siguiente» / «Agregar a cola» / «Mezclar ahora» desde búsqueda | **Sí** | Evita toques accidentales durante la fiesta (`RF-046`, `RN-05`). |
| Saltar pista actual («Siguiente» en controles en vivo) | **No (1 clic)** | Agilidad en vivo con transición rápida limpia (`RF-023`). |
| Eliminar pista de la cola | **No (1 clic)** | Agilidad en vivo; cancela precarga si era la siguiente (`RF-049`). |
| Cambiar ambiente / intensidad en vivo | **Selector obligatorio** («Cambio gradual» vs. «Lo antes posible») | Garantiza intención explícita del organizador (`RF-010`, `RF-050`). |
| «Finalizar sesión» / «Nueva sesión» | **Sí** + aviso `beforeunload` al cerrar pestaña | Evita cortar la música por error (`RF-061`, `RF-062`). |

---

## 8. Catálogo de diagramas UML 2.5 (SVG vectorial + PNG 4K auditados)

Todos los diagramas se escribieron en SVG vectorial puro a mano, se renderizaron a PNG 4K vía Chrome headless (`scale=2`) y pasaron auditoría visual píxel a píxel:

| # | Diagrama | SVG (fuente) | PNG 4K | Contenido |
|---|---|---|---|---|
| 01 | Componentes (UML 2.5) | [01_arquitectura_componentes.svg](docs/diagramas/01_arquitectura_componentes.svg) | [01_arquitectura_componentes.png](docs/diagramas/01_arquitectura_componentes.png) | UI Web, conectores ball-and-socket (`REST/JSON`, `WebSocket`), 5 módulos internos, SQLite, caché LRU, YouTube, respaldo local y salida principal Windows (`3840×2160`). |
| 02 | Capas Clean Architecture + DIP | [02_arquitectura_capas_clean_dip.svg](docs/diagramas/02_arquitectura_capas_clean_dip.svg) | [02_arquitectura_capas_clean_dip.png](docs/diagramas/02_arquitectura_capas_clean_dip.png) | 4 carpetas (`interfaces/`, `application/`, `domain/`, `infrastructure/`) + `main.py` Composition Root y regla de dependencia hacia `domain/` (`3840×2160`). |
| 03 | Clases de Dominio (UML 2.5 + DDD) | [03_diagrama_clases_ddd.svg](docs/diagramas/03_diagrama_clases_ddd.svg) | [03_diagrama_clases_ddd.png](docs/diagramas/03_diagrama_clases_ddd.png) | 100 % blanco/negro/gris: `Session`, `Track`, entidades, Value Objects, 7 enumeraciones sin `-` ni métodos, multiplicidades en ambos extremos (`4200×2160`). |
| 04 | Secuencia: Mezcla e Intervención | [04_secuencia_mezcla_y_intervencion.svg](docs/diagramas/04_secuencia_mezcla_y_intervencion.svg) | [04_secuencia_mezcla_y_intervencion.png](docs/diagramas/04_secuencia_mezcla_y_intervencion.png) | Fragmentos `par`, `alt` y `opt`, preparación anticipada de `Deck B`, beatmatch vs. fallback, alerta `RN-05` y cancelación limpia (`4200×2160`). |
| 05 | Estados: Sesión y Resiliencia | [05_estados_motor_y_sesion.svg](docs/diagramas/05_estados_motor_y_sesion.svg) | [05_estados_motor_y_sesion.png](docs/diagramas/05_estados_motor_y_sesion.png) | Ciclo completo `SessionStatus`, doble deck, fallo de pista, modo sin internet, recarga del navegador y cierre/reinicio seguro (`3840×2160`). |

---

## 9. Resultados de la prueba de factibilidad técnica y umbrales fijados

Prueba real ejecutada en esta PC Windows (Intel Core i7-14650HX, 16 GB RAM, `Altavoces (Realtek(R) Audio)` 44.1 kHz estéreo, `FFmpeg 9.1` con `librubberband`):

- **Búsqueda real en YouTube (`yt-dlp`):**
  - `Jombriel Vitamina`: 3 resultados en **1.49 s**.
  - `Marques despecho vallenato`: 3 resultados en **1.24 s**.
  - `LDU Quito Muerte Blanca barra cantico`: 3 resultados en **1.42 s** (cánticos reales encontrados, 51 s y 227 s).
- **Descarga + análisis acústico + `rubberband`:**
  - Descarga y decodificación PCM 44.1 kHz: **2.98–3.87 s** (~36–40 MB por pista de ~3.5 min).
  - Análisis acústico (`librosa` + `pyloudnorm`): **1.20 s** en régimen estable (la 1.ª ejecución tarda ~20 s por compilación JIT inicial de `numba`).
  - Time-stretch `rubberband` (1.04x, 10 s): **0.26–0.27 s** sin deformar tono.
  - Detección real comprobada: `Jombriel Vitamina` (`92.3 BPM`, estabilidad `0.97`, `-8.7 LUFS` → ajuste `-5.3 dB`); `Marqués - Lo que no hice yo` (`103.4 BPM`, estabilidad `0.94`, `-10.3 LUFS` → ajuste `-3.7 dB`).

### Umbrales numéricos fijados para P0
- **Preparación anticipada en 2.º plano:** objetivo `< 15 s` (medido ~5–6 s en régimen estable).
- **Tolerancia BPM para `BEATMATCH_TIMESTRETCH`:** `±8 %` con estabilidad rítmica `≥ 0.62` (salto `8–16 %` usa `PHRASE_CROSSFADE`; irregular o `> 16 %` usa `SAFE_FALLBACK`).
- **Normalización de volumen:** objetivo `-14.0 LUFS` (acotado entre `-12 dB` y `+10 dB` con soft-limiter `tanh`).
- **Límite de caché temporal (`data/cache/`):** `1.5 GB` (~35–40 pistas WAV simultáneas en LRU con pinning de activa y siguiente; limpieza automática al cerrar).
