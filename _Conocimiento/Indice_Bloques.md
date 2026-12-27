# DJ IA — Índice Maestro de Bloques

Registro central de todos los bloques de desarrollo, su estado real y el tag Git inmutable que permite regresar exactamente a cualquier bloque desde `main`.

| Bloque | Nombre | Objetivo principal | Inicio | Cierre | Tag Git | Estado |
|---|---|---|---|---|---|---|
| `B01` | Base Funcional v1.0 | Requisitos, diseño + 5 diagramas 4K, backend DDD 4 capas, motor DSP v1, frontend React, SQLite, YouTube + respaldo local, lanzadores portables y publicación inicial en GitHub (`d2ab11f`). | 2026-12-23 | 2026-12-26 | `b01-v1.0` | **CERRADO** |
| `B02` | Fluidez, Rendimiento y Código 100 % Español Latino | Eliminar todo delay en volumen, búsqueda y UI; desacoplar locks del hilo de audio; acelerar arranque en frío (`librosa`/`numba`); refactorizar identificadores, comentarios y UI a **100 % español latino** (`DEC-016`); blindar filtros YouTube y sesiones continuas. | 2026-12-26 | 2026-12-26 | `b02-v1.1` | **CERRADO** |
| `B03` | Motor DJ Real — Mesa Colapsable, Pedalboard y Multi-Fuente | Evaluar e integrar `Spotify Pedalboard` ($0, C++) para EQ 3 bandas, filtros HPF/LPF resonantes y Echo-Out/Reverb al BPM; sincronización de fase al sample; mesa DJ colapsable con *seek* (`RF-063`) y resolución automática multi-fuente (YouTube Audio/Letra + SoundCloud `scsearch:`) ante DRM (`RF-019`). | 2026-12-26 | 2026-12-26 | `b03-v1.2` | **CERRADO** |
| `B04` | Mezclas Creativas — FX, Loops, Sampler y Stems | Loops/loop-roll de *buildup* antes del drop, sampler/pads de efectos de sonido (*risers*, impactos, transiciones), cortes limpios al coro/hook y separación de stems escalable (`HPSS` mejorado + plug-in opcional de `demucs`) para mashups vocal-sobre-beat (`RF-042`, `RF-063`). | 2026-12-26 | 2026-12-26 | `b04-v1.3` | **CERRADO** |
| `B05` | Inteligencia Musical, Fases y Narrativa | Afinar progresión de fases (`Calentamiento → Subida → Pico → Respiro`) adaptable a cualquier situación, escalado natural de BPM por bloques de género, reacción a omisiones y mejora de búsqueda YouTube. | 2026-12-26 | 2026-12-26 | `b05-v1.4` | **CERRADO** |
| `B06` | Experiencia Visual en Vivo (UI Pro — Cabina DJ Interactiva) | Cabina DJ colapsable estilo VirtualDJ (2 discos giratorios Deck A/B, formas de onda enfrentadas con `cueIn`/`cueOut`/`drop`, consola central con medidores VU y crossfader, loops rápidos y cuadrícula de pads de Audio FX: Bocina/Air Horn, Sirena, Impacto/Explosión, Subida, Freno Vinilo y Transición), indicadores claros de descarga/mezcla y pulido responsivo. | — | — | `b06-v1.5` | Pendiente (siguiente) |
| `B07` | Planificador de Eventos y Memoria Avanzada | Planificador editable por etapas y duración (`RF-053`–`RF-055`), modo asistido opcional (`RF-051`) y aprendizaje local restablecible (`RF-033`). | — | — | `b07-v1.6` | Pendiente |
| `B08` | Pruebas Integrales, Calibración Audible y v2.0 | Batería completa de pruebas audibles (fiesta, despecho, sets de 1 artista, cánticos, uso cotidiano, offline, recarga), replicación limpia en otra PC Windows y Release v2.0. | — | — | `b08-v2.0` | Pendiente |

## Cómo regresar a un bloque anterior desde `main`
- Ver un archivo de un bloque previo: `git show <tag>:<ruta-relativa>` (ej. `git show b01-v1.0:backend/domain/services.py`).
- Comparar diferencias entre dos bloques: `git diff b01-v1.0..HEAD`.
- Restaurar un archivo específico sin alterar el resto: `git checkout b01-v1.0 -- <ruta-relativa>`.
