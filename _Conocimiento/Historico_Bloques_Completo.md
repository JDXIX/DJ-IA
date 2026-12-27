# DJ IA — Histórico Completo de Bloques (Orden Cronológico Inverso)

> Las fichas más recientes se colocan siempre en la parte superior. Nunca se sobrescribe la historia de un bloque cerrado.

---

## B05 — Inteligencia Musical, Fases y Narrativa
- **Estado:** CERRADO — publicado en `main` con tag inmutable `b05-v1.4` *(verificado automáticamente; calibración audible diferida a `B08` por decisión del usuario)*
- **Período:** 2026-12-26 a 2026-12-26
- **Tag Git:** `b05-v1.4`
- **Bitácora:** `Progreso/Bitacora/B05_Desarrollo_2026-12-26_007.md`
- **Qué se pidió:** afinar progresión de fases adaptable a cualquier situación, escalado natural de BPM por bloques de género, reacción a omisiones y mejora de búsqueda YouTube.
- **Qué se hizo:**
  - Tramos de fase automáticos adaptados a intensidad/evento/ambiente evitando `PEAK` en perfiles tranquilos (`backend/domain/entidades.py`).
  - Puntuación de BPM según fase y familia de género, cambio gradual acotado (`GRADUAL`) y penalización progresiva por omisiones recientes reiniciada al cambiar contexto (`backend/domain/servicios.py`).
  - Sugerencias personalizadas por situación/intensidad, consultas automáticas contextualizadas con fase/evento y deduplicación por fuente/ID (`backend/application/casos_uso.py`, `backend/infrastructure/adaptador_analizador_audio.py`).
  - Fixes previos integrados en `main` (`adaa9c5`): bypass transparente de EQ/FX + limitador limpio (validado audiblemente por el usuario), `Cache-Control: no-store` en `index.html` y recuperación de sesión en pausa con recarga automática al reanudar.
  - Suite `pytest` ampliada a `27/27 PASSED` y `npm.cmd run build` en `0` errores; auditoría AST limpia.
- **Decisiones clave:** `DEC-020` (ver `_Conocimiento/Registro_Decisiones.md`).
- **Advertencias / deuda conocida para `B06`–`B08`:**
  - Calibración audible de pesos/ritmos de fase y relevancia en red real de YouTube diferida a `B08`.
  - El feedback de omisiones es por sesión; el aprendizaje persistente restablecible corresponde a `B07`.

---

## B04 — Mezclas Creativas: FX, Loops, Sampler y Stems
- **Estado:** CERRADO — publicado en `main` con tag inmutable `b04-v1.3` *(verificado automáticamente; validación audible real diferida a `B08` por decisión del usuario)*
- **Período:** 2026-12-26 a 2026-12-26
- **Tag Git:** `b04-v1.3`
- **Bitácora:** `Progreso/Bitacora/B04_Desarrollo_2026-12-26_006.md`
- **Qué se pidió:** loops y *loop-roll* de *buildup* antes del drop, sampler/pads de efectos de sonido, cortes limpios al coro/hook y separación de stems escalable (`HPSS` mejorado + plug-in opcional de `demucs`) en CPU ($0).
- **Qué se hizo:**
  - Planificación de *loop-roll* automático en `BUILDUP` y cortes internos alineados a *downbeats* en `backend/domain/servicios.py`.
  - Motor DSP con `_leer_frames_con_loop` vectorizado y rampa anti-clic (`10 ms`), *loop-roll* manual (1/2/4/8 compases), pads sintetizados en CPU (`subida`, `impacto`, `transicion`) con `_lock_pads` independiente y fundido de potencia constante en cortes internos (`backend/infrastructure/adaptador_motor_audio.py`).
  - Separación local de stems en CPU (`HPSS` `margin=(2.0, 4.0)`) con retención acotada en caché (`DEC-019`) y ruta opcional `demucs` en `backend/infrastructure/adaptador_analizador_audio.py`.
  - Endpoints `POST /api/player/loop-roll`, `POST /api/player/pad`, `POST /api/player/stems` y controles en mesa DJ colapsable (`frontend/src/App.tsx`).
  - Suite `pytest` ampliada a `17/17 PASSED` y `npm.cmd run build` en `0` errores; auditoría AST limpia.
- **Decisiones clave:** `DEC-019` (ver `_Conocimiento/Registro_Decisiones.md`).
- **Advertencias / deuda conocida para `B05`–`B08`:**
  - Validación audible real en parlantes y prueba opcional con `demucs` instalado diferidas a `B08` por decisión del usuario.
  - La reproducción interactiva por capas de stems/mashup completo queda fuera de la ruta obligatoria en CPU; se mantiene `HPSS` en transiciones vocal-sobre-beat.

---

## B03 — Motor DJ Real: Mesa Colapsable, Pedalboard y Multi-Fuente
- **Estado:** CERRADO — publicado en `main` con tag inmutable `b03-v1.2` *(verificado automáticamente; validación audible real diferida a `B08` por decisión del usuario)*
- **Período:** 2026-12-26 a 2026-12-26
- **Tag Git:** `b03-v1.2`
- **Bitácora:** `Progreso/Bitacora/B03_Desarrollo_2026-12-26_005.md`
- **Qué se pidió:** evaluar e integrar `Spotify Pedalboard` (filtros resonantes HPF/LPF, delay al BPM y reverb), sincronización de fase al fotograma de salida, mesa DJ colapsable con *seek* (`RF-063`) y resolución automática multi-fuente ante DRM (`RF-019`: YouTube + SoundCloud `scsearch:`).
- **Qué se hizo:**
  - Integración de `pedalboard 0.9.26` en CPU (`_RackEfectos` con `LadderFilter`, `Delay` al BPM y `Reverb`), EQ maestra de 3 bandas, crossfader manual con preservación ante ajustes parciales, sincronización al fotograma de salida y *seek* con rampa anti-clic (`20 ms`) en `backend/infrastructure/adaptador_motor_audio.py`.
  - Nuevos endpoints `PATCH /api/player/mixer` y `PATCH /api/player/seek`, mesa DJ colapsable y slider de posición en `frontend/src/App.tsx`.
  - Multi-fuente `TipoFuentePista.SOUNDCLOUD`, `AdaptadorSoundCloud` (`scsearch:` vía `yt-dlp`) y respaldo automático con filtro de coincidencia musical en `backend/application/casos_uso.py`.
  - Suite `pytest` ampliada a `13/13 PASSED` y `npm.cmd run build` en `0` errores; auditoría AST limpia (0 imports externos en `backend/domain/`, 0 identificadores no-ASCII, 0 fugas de rutas locales).
- **Decisiones clave:** `DEC-018` (ver `_Conocimiento/Registro_Decisiones.md`).
- **Advertencias / deuda conocida para `B04`–`B08`:**
  - Validación audible real en parlantes y descargas reales en SoundCloud diferidas a `B08` por decisión del usuario.
  - Revisión de compatibilidad de licencia `GPL-3.0` de `Spotify Pedalboard` pendiente antes de distribuir una release pública.

---

## B02 — Fluidez, Rendimiento y Código 100 % Español Latino
- **Estado:** CERRADO — publicado en `main` con tag inmutable `b02-v1.1` *(verificado automáticamente; validación audible real diferida a `B08` por decisión del usuario)*
- **Período:** 2026-12-26 a 2026-12-26
- **Tag Git:** `b02-v1.1`
- **Bitácoras:** `Progreso/Bitacora/B02_Desarrollo_2026-12-26_003.md`, `Progreso/Bitacora/B02_Desarrollo_2026-12-26_004.md`
- **Qué se pidió:** mejorar extracción YouTube con `extractor_args`, eliminar bloqueos entre UI/volumen y operaciones de red/audio, reducir latencia de arranque JIT de `librosa`/`numba` y estandarizar el proyecto a código en español latino (`DEC-016`).
- **Qué se hizo:**
  - Soporte configurable de `extractor_args` (`['mweb', 'web_embedded']` por defecto) en `backend/infrastructure/adaptador_youtube.py` (`AdaptadorYouTube.construir_opciones_descarga`) con reintentos multi-cliente y manejo de DRM sin alterar `UNAVAILABLE` + `RuntimeError`.
  - Desacople de locks (`DEC-017`): descarga y análisis de la pista inicial movidos fuera del lock principal en `backend/application/casos_uso.py`; `_lock_volumen` independiente en `backend/infrastructure/adaptador_motor_audio.py`.
  - Precalentamiento JIT de `librosa`/`numba` en hilo secundario `daemon=True` al arrancar (`backend/infrastructure/adaptador_analizador_audio.py`, `backend/main.py`).
  - Refactor `DEC-016`: los 14 módulos de `backend/`, clases principales, tipos en `frontend/src/` y documentación (`README.md`, `diseno.md`, `_Conocimiento/Patrones_DJ_IA.md`) renombrados a español latino ASCII limpio sin alterar rutas ni claves JSON del contrato HTTP/WS.
  - Suite `pytest` ampliada a `10/10 PASSED` y `npm.cmd run build` en `0` errores; auditoría AST confirmando 0 imports externos en `backend/domain/`, 0 identificadores no-ASCII y 0 rutas locales de Windows.
- **Decisiones clave:** `DEC-016`, `DEC-017` (ver `_Conocimiento/Registro_Decisiones.md`).
- **Advertencias / deuda conocida para `B03`–`B08`:**
  - Validación audible real en parlantes (volumen, descarga real y sesión continua) diferida a `B08` por decisión del usuario.
  - Quedan algunos métodos/clases internas menores en inglés (`is_mixable`, `enqueue_track`, `score_candidates`, `plan_transition`, `search`, `create_app`, `_ThreeBandSplitter`, `_EchoBuffer`, `_DeckBuffer`), sin impacto funcional.

---

## B01 — Base Funcional v1.0 (Línea base)
- **Estado:** CERRADO — publicado en `main` con tag inmutable `b01-v1.0`
- **Período:** 2026-12-23 a 2026-12-26
- **Tag Git objetivo:** `b01-v1.0`
- **Bitácora consolidada:** `Progreso/Bitacora/B01_Desarrollo_2026-12-24_001.md`
- **Qué se pidió:** definir requisitos completos, diseñar arquitectura limpia con 5 diagramas UML 2.5 en 4K, validar factibilidad real en Windows ($0, sin GPU), implementar la primera versión funcional completa de DJ IA con YouTube + respaldo local, motor de audio doble deck, interfaz visual responsiva y publicarla en GitHub replicable en cualquier PC Windows.
- **Qué se hizo:**
  - Levantamiento y cierre de `requisitos.md` (`RF-001`–`RF-062`, `RN-01`–`RN-16`, `RNF-01`–`RNF-10`, `HU-01`–`HU-10`).
  - Diseño técnico (`diseno.md`) y 5 diagramas UML 2.5 en SVG puro + PNG 4K auditados en `docs/diagramas/`.
  - Prueba real de factibilidad técnica en Windows (`FFmpeg 9.1` con `librubberband`, `yt-dlp`, `librosa`, `pyloudnorm`, `sounddevice`).
  - Implementación Backend DDD + Clean Architecture 4 capas (`backend/domain/`, `application/`, `interfaces/`, `infrastructure/`, `main.py`) con SQLite ACID (9 tablas), caché temporal LRU (`1.5 GB`), Rueda de Camelot, secciones/drop, fases de reunión, EQ 3 bandas Bass-Swap, HPF/Echo-out, HPSS ligero, favoritos e historial.
  - Implementación Frontend React + TypeScript + Vite (`frontend/`) y lanzadores portables ASCII (`instalar_dj_ia.ps1`, `iniciar_dj_ia.ps1`).
  - Suite `pytest` (`7/7 PASSED`) y publicación inicial en GitHub (`https://github.com/JDXIX/DJ-IA`, commit `d2ab11f`) con `README.md`.
- **Decisiones clave:** `DEC-001` a `DEC-013` (ver `_Conocimiento/Registro_Decisiones.md`).
- **Aprendizajes reutilizables:** ver `_Conocimiento/Patrones_DJ_IA.md` (PowerShell 5.1 ASCII puro, cierre explícito de conexiones SQLite en Windows, vectorización de buffers DSP, filtro estricto anti-mixes largos en recomendaciones automáticas y manejo de DRM de YouTube).
- **Advertencias / deuda conocida para `B02`–`B04`:**
  - El usuario reportó en prueba en vivo delay al mover volumen/búsqueda y trabado cuando se coló un mix de 89 min (corregido en código antes de publicar `d2ab11f`, pendiente de revalidación audible en `B02`).
  - La 1.ª canción tarda ~15–20 s por compilación JIT inicial de `numba`/`librosa` (a optimizar en `B02`).
  - Las mezclas actuales aún se perciben como transiciones básicas frente al objetivo de mezclas creativas con drops, loops y vocal-sobre-beat (foco de `B03` y `B04`).
