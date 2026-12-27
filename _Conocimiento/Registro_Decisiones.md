# DJ IA — Registro Global de Decisiones Técnicas (`DEC-NNN`)

> Numeración única y correlativa para todo el proyecto (nunca se reinicia). Permite rastrear desde cualquier bloque futuro por qué se tomó una decisión en bloques anteriores.
> **Próximo consecutivo:** `DEC-021`

---

### [DEC-001] Monolito Modular Local con DDD + Clean Architecture (4 capas)
- **Bloque:** `B01` | **Fecha:** 2026-12-23 | **Estado:** Aprobada
- **Contexto:** DJ IA corre localmente en una sola PC Windows con costo $0 y requiere audio continuo en tiempo real.
- **Decisión:** Organizar `backend/` en 4 capas estrictas (`domain/`, `application/`, `interfaces/`, `infrastructure/`) + `main.py` como Composition Root, descartando microservicios distribuidos y orquestadores externos (Camunda/Zeebe).
- **Justificación:** Cero latencia de red entre planificación y audio, fácil de replicar en cualquier PC y cumplimiento estricto de SOLID/DIP (`domain/` con cero imports externos).

### [DEC-002] Motor de Audio Nativo en Backend Python 3.11 (`sounddevice` + `FFmpeg`)
- **Bloque:** `B01` | **Fecha:** 2026-12-23 | **Estado:** Aprobada
- **Contexto:** Reproducir desde el navegador (Web Audio API) corta el audio al recargar la pestaña y complica time-stretching sin deformar tono.
- **Decisión:** Ejecutar el mezclador doble deck (PCM float32 44.1 kHz) en el backend Python hacia la salida principal única de Windows (`RF-034`), enviando telemetría por WebSocket (`10 Hz`).
- **Justificación:** Garantiza continuidad total ante recargas accidentales del navegador (`RF-062`), acceso directo a `FFmpeg librubberband` y procesamiento DSP real.

### [DEC-003] Base de Datos Embebida SQLite Local (`data/dj_ia.db`)
- **Bloque:** `B01` | **Fecha:** 2026-12-23 | **Estado:** Aprobada
- **Contexto:** Se requiere persistir sesión activa, perfiles musicales, cola, caché LRU, logs explicables (`RNF-09`), favoritos (`RF-011`) e historial (`RF-056`) con costo $0.
- **Decisión:** Usar SQLite embebida con `PRAGMA journal_mode=WAL`, transacciones ACID y migraciones aditivas automáticas (`_ensure_column`).
- **Justificación:** Cero servidores externos, archivo único portable y recuperación inmediata de estado.

### [DEC-004] YouTube como Fuente Principal P0 + Caché Temporal LRU + Respaldo Local
- **Bloque:** `B01` | **Fecha:** 2026-12-23 | **Estado:** Aprobada
- **Contexto:** El usuario no parte de una biblioteca local armada y requiere amplitud (remixes, música regional, cánticos).
- **Decisión:** Integrar YouTube vía `yt-dlp` + `FFmpeg` hacia caché temporal local (`data/cache/`, tope `1.5 GB`, política LRU con pinning de activa/siguiente y limpieza al finalizar), manteniendo `data/local_music/` como respaldo offline (`RF-059`).
- **Justificación:** Desacopla el motor de mezcla de la red en vivo y evita llenar el disco.

### [DEC-005] Clasificación Híbrida en 3 Capas sin Entrenar Modelo Propio ($0)
- **Bloque:** `B01` | **Fecha:** 2026-12-23 | **Estado:** Aprobada
- **Contexto:** Entrenar una red neuronal propia desde cero exige miles de canciones etiquetadas y alto costo.
- **Decisión:** Combinar (1) análisis acústico local (`librosa`, `scipy`, `pyloudnorm`), (2) capa semántica por metadatos/taxonomía inicial latino-ecuatoriana + internacional, y (3) memoria cronológica de sesión explicable en `decision_logs`.
- **Justificación:** Costo $0, auditable y eficaz incluso cuando la energía acústica contradice la emoción (ej. despecho bailable).

### [DEC-006] Permitir Sets Consecutivos o Completos del Mismo Artista (`RN-16`)
- **Bloque:** `B01` | **Fecha:** 2026-12-23 | **Estado:** Aprobada
- **Contexto:** El usuario puede querer un set completo de un solo artista (p. ej. Marqués en nostálgico o Jombriel en perreo).
- **Decisión:** Bloquear únicamente la repetición de la **misma canción** (`RF-030`); permitir y favorecer tandas del mismo artista cuando encaje con el contexto.
- **Justificación:** Refleja el uso real en reuniones y sets temáticos.

### [DEC-007] Matriz de Confirmaciones Explícitas (`RN-05`) vs. Agilidad 1 Clic
- **Bloque:** `B01` | **Fecha:** 2026-12-23 | **Estado:** Aprobada
- **Contexto:** Evitar cortes o cambios accidentales sin entorpecer acciones urgentes en vivo.
- **Decisión:** Alerta de confirmación obligatoria en «Iniciar con esta canción», «Siguiente»/«Agregar a cola»/«Mezclar ahora» desde búsqueda y «Finalizar/Nueva sesión»; 1 clic directo para saltar pista actual (`Siguiente ⏭`) y eliminar elementos de la cola.
- **Justificación:** Equilibra seguridad y rapidez durante una sesión en vivo.

### [DEC-008] Filtro Estricto de Duración Solo en Recomendaciones Automáticas (`RN-15`)
- **Bloque:** `B01` | **Fecha:** 2026-12-24 | **Estado:** Ajustada (endurecida tras prueba real)
- **Contexto:** Un fallback relajado permitió descargar un mix de 89 min (~950 MB WAV) trabando la app.
- **Decisión:** Excluir estrictamente `< 45 s`, `> 600 s` (10 min) y títulos de recopilaciones largas en búsquedas automáticas; mantener libertad total en búsquedas manuales del usuario.
- **Justificación:** Protege RAM, tiempo de preparación y calidad de mezcla automática.

### [DEC-009] Motor DSP 100 % CPU Portable (Sin GPU Obligatoria)
- **Bloque:** `B01` | **Fecha:** 2026-12-24 | **Estado:** Aprobada
- **Contexto:** El proyecto debe poder clonarse y ejecutarse en cualquier PC Windows sin exigir GPU NVIDIA.
- **Decisión:** Construir el núcleo de mezcla en CPU (`scipy.signal` EQ 3 bandas Bass-Swap, HPF Sweep, Echo-Out vectorizado, `librosa.effects.hpss` sobre ventana corta de mezcla, `FFmpeg librubberband`) dejando separación neuronal pesada (`demucs`) como plug-in opcional futuro (`B04`).
- **Justificación:** Máxima portabilidad y costo $0.

### [DEC-010] Python 3.11 sobre Python 3.14 para el Entorno Virtual
- **Bloque:** `B01` | **Fecha:** 2026-12-23 | **Estado:** Aprobada
- **Contexto:** En la PC existen Python 3.11 y 3.14.
- **Decisión:** Usar Python 3.11 para `.venv`.
- **Justificación:** Wheels precompilados maduros en Windows para `librosa`, `numba`, `scipy`, `soundfile` y `sounddevice`.

### [DEC-011] Manejo Resiliente de DRM y HTTP 403 en YouTube
- **Bloque:** `B01` | **Fecha:** 2026-12-24 | **Estado:** Aprobada
- **Contexto:** Ciertos videoclips oficiales (ej. `KiZVmXpj8F0`) están protegidos con DRM en YouTube y antes devolvían `500 Internal Server Error`.
- **Decisión:** Reintento multi-cliente (`yt-dlp` estándar → `android/tv` → `ios/mweb`), detección explícita de DRM, marcado como `UNAVAILABLE`, aviso claro en UI y búsqueda automática de hasta 5 alternativas en modo autónomo.
- **Justificación:** Cumple `RF-017`, `RF-019` y `RNF-04` sin romper la sesión.

### [DEC-012] Scripts PowerShell en ASCII Puro y Lanzador Anti-Colisión de Puerto
- **Bloque:** `B01` | **Fecha:** 2026-12-24 | **Estado:** Aprobada
- **Contexto:** PowerShell 5.1 falló al parsear un guión largo UTF-8 (`—`) sin BOM y uvicorn fallaba con `Errno 10048` al relanzar sobre el puerto 8000 ocupado.
- **Decisión:** Escribir `.ps1` en ASCII puro; `iniciar_dj_ia.ps1` verifica `/api/health` en `8000..8010` antes de levantar proceso nuevo o elige el primer puerto libre.
- **Justificación:** Replicación confiable en cualquier Windows 10/11.

### [DEC-013] Metodología por Bloques en `main` + Tags Inmutables + `Progreso/` Único
- **Bloque:** `B01` | **Fecha:** 2026-12-26 | **Estado:** Aprobada
- **Contexto:** El usuario necesita avanzar por bloques medianos sin perder historial ni decisiones y poder regresar al Bloque 1 desde el Bloque 9, manteniendo sincronizado su Proyecto de ChatGPT.
- **Decisión:** Trabajar directo en `main` con tags inmutables por bloque (`b01-v1.0`, `b02-v1.1`...), una sola carpeta `Progreso/` (sin subcarpetas por bloque), 5 archivos fijos en `_Conocimiento/` y 4 plantillas en `_Plantillas/`.
- **Justificación:** Trazabilidad total sin burocracia ni duplicación de archivos.

### [DEC-014] Mesa de Mezcla DJ Virtual Autónoma, Efectos de Sonido y Resolución Automática Anti-DRM
- **Bloque:** `B01` (alcance `B03`–`B04`) | **Fecha:** 2026-12-26 | **Estado:** Aprobada
- **Contexto:** El usuario requiere un DJ completo con su propia mesa de instrumentos/mezcla, efectos de sonido, loops y capacidad real de mezclar cualquier canción de YouTube de forma creativa.
- **Decisión:** Promover `RF-042` y agregar `RF-063` (mesa DJ virtual opcional/colapsable con EQ 3 bandas, filtros resonantes, rack FX al BPM, loops/buildups, sampler/pads y stems) y reforzar `RF-019` para buscar automáticamente la mejor versión sin DRM (YouTube Audio/Letra o SoundCloud vía `yt-dlp`) con aviso discreto.
- **Justificación:** Alinea el SRS al 100 % con el objetivo creativo del producto aplicando `REUTILIZAR > AJUSTAR > CREAR` y portabilidad CPU ($0).

### [DEC-015] Reutilización de Librerías Open-Source para FX (`Spotify Pedalboard`) y Multi-Fuente `yt-dlp`
- **Bloque:** `B01` (aplicación en `B03`) | **Fecha:** 2026-12-26 | **Estado:** Aprobada (sujeta a verificación de instalación en Windows Python 3.11)
- **Contexto:** Se busca evitar programar filtros, reverbs, delays y limitadores desde cero.
- **Decisión:** Evaluar e integrar `Spotify Pedalboard` (C++, open-source, $0) junto a `FFmpeg (librubberband)` y ampliar `yt-dlp` con respaldo `scsearch:` (SoundCloud) ante videos YouTube con DRM.
- **Justificación:** Calidad de estudio en CPU y menor mantenimiento bajo `REUTILIZAR > AJUSTAR > CREAR`.

### [DEC-016] Código 100 % en Español Latino (Identificadores, Comentarios y UI)
- **Bloque:** `B01` (refactor en `B02`) | **Fecha:** 2026-12-26 | **Estado:** Aprobada
- **Contexto:** El usuario requiere que todo el proyecto —incluido código y comentarios— esté en español latino.
- **Decisión:** Traducir UI, comentarios, docstrings e identificadores internos (módulos, clases, funciones y variables en español latino ASCII limpio) durante `B02`, preservando `B01` como línea base en el tag `b01-v1.0`.
- **Justificación:** Mantiene coherencia idiomática total sin alterar la foto histórica de `B01`.

### [DEC-017] Separar Locks de UI/Audio y Precalentar el Análisis Acústico
- **Bloque:** `B02` | **Fecha:** 2026-12-26 | **Estado:** Aprobada
- **Contexto:** La primera reproducción podía esperar la compilación JIT de `librosa`/`numba`, y controles rápidos como volumen podían quedar detrás de locks usados por descarga, preparación o render DSP.
- **Decisión:** Ejecutar el calentamiento acústico JIT en un hilo secundario al crear la aplicación y separar el estado de volumen de los locks principales del motor y del orquestador. Mantener descarga/análisis inicial fuera del lock de sesión.
- **Justificación:** Preserva CPU única y continuidad de audio, reduce el delay percibido en volumen/UI y evita que operaciones de red o análisis congelen controles rápidos sin introducir servicios ni dependencias externas.

### [DEC-018] Pedalboard GPL-3.0 y Fuente SoundCloud mediante yt-dlp
- **Bloque:** `B03` | **Fecha:** 2026-12-26 | **Estado:** Aprobada por el usuario; auditoría de licencia pendiente
- **Contexto:** B03 requiere filtros y efectos de audio maduros y un respaldo multi-fuente cuando YouTube no permita procesar una pista.
- **Decisión:** Integrar `Spotify Pedalboard` en CPU para filtros resonantes y efectos de retardo/reverberación, y reutilizar `yt-dlp` para buscar y obtener audio de SoundCloud como alternativa. Mantener el dominio sin dependencias externas.
- **Justificación:** Reutiliza herramientas existentes y una librería open-source con soporte Windows, manteniendo el camino de audio local. Pedalboard declara licencia GPL-3.0; la compatibilidad con la licencia y distribución de DJ IA queda pendiente de auditoría antes de publicar una release.

### [DEC-019] Separación de stems local y retención acotada
- **Bloque:** `B04` | **Fecha:** 2026-12-26 | **Estado:** Aplicada en desarrollo
- **Contexto:** La separación de audio debe funcionar en CPU sin imponer dependencias neuronales ni acumular directorios de resultados en la caché.
- **Decisión:** Mantener HPSS como método local predeterminado; ofrecer Demucs solo por solicitud explícita y sin convertirlo en dependencia obligatoria. Guardar resultados bajo la caché, conservar el último resultado correcto, eliminarlo al generar uno nuevo correctamente o al cerrar el proceso, y preservar el resultado previo si una separación nueva falla.
- **Justificación:** Reutiliza las herramientas ya instaladas, mantiene los costes obligatorios en cero y limita residuos sin bloquear los locks de sesión, volumen ni audio durante el procesamiento.

### [DEC-020] Progresión musical contextual y respuesta gradual a omisiones
- **Bloque:** `B05` | **Fecha:** 2026-12-26 | **Estado:** Aprobada por el usuario y aplicada en desarrollo
- **Contexto:** La evolución fija por cantidad de pistas y el incentivo genérico de BPM no representaban contextos tranquilos, narrativas de energía ni el feedback de omisiones.
- **Decisión:** Adaptar las fases automáticas a intensidad, evento y ambiente; mantener el Pico fuera de perfiles automáticos tranquilos. Puntuar BPM según fase y familia de género, suavizar el cambio gradual de energía en pasos acotados, y aplicar penalizaciones ligeras que aumentan con omisiones recientes de artistas/géneros, reiniciadas al cambiar contexto. Afinar las búsquedas automáticas con contexto/fase y deduplicar resultados por fuente e identificador.
- **Justificación:** Reutiliza perfiles acústicos, contexto y eventos existentes, no agrega dependencias ni migraciones, y deja intactas las búsquedas manuales y las decisiones explícitas del usuario.
