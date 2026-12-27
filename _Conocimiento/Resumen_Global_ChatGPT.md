# DJ IA — Resumen Global (Espejo para Proyecto de ChatGPT)

**Última actualización:** 2026-12-26  
**Versión publicada en GitHub:** `v1.4` (rama `main`, tag `b05-v1.4`)  
**Repositorio:** `https://github.com/JDXIX/DJ-IA`  
**Bloque recién cerrado:** `B05` — Inteligencia Musical, Fases y Narrativa (tag inmutable `b05-v1.4` en `main`)  
**Siguiente bloque:** `B06` — Experiencia Visual en Vivo (UI Pro — Cabina DJ Interactiva)

---

## 1. Los 5 archivos fijos de `_Conocimiento/` (sincronizados con ChatGPT)
1. `_Conocimiento/Resumen_Global_ChatGPT.md` *(este archivo — estado global único)*
2. `_Conocimiento/Indice_Bloques.md` *(tabla maestra de bloques `B01`–`B08`, estado y tags Git)*
3. `_Conocimiento/Historico_Bloques_Completo.md` *(fichas de cierre en orden cronológico inverso)*
4. `_Conocimiento/Registro_Decisiones.md` *(índice global `DEC-001`..`DEC-NNN` con trazabilidad al bloque)*
5. `_Conocimiento/Patrones_DJ_IA.md` *(patrones comprobados y antipatrones a no repetir)*

*(Opcional temporal durante un bloque activo: subir `Progreso/Estado_Desarrollo.md` y retirarlo al cerrar el bloque).*

---

## 2. Mapa de rutas relativas del proyecto
- `AGENTS.md`: reglas permanentes de gobernanza, SOLID, español latino y ciclo por bloques.
- `requisitos.md`: especificación viva de producto v2.3 (`RF-001`–`RF-063`, `RN-01`–`RN-16`, `RNF-01`–`RNF-10`, `HU-01`–`HU-10`, incluyendo situaciones personalizadas, mesa DJ colapsable, `Spotify Pedalboard`, FX/loops/stems, aprendizaje local y multi-fuente `yt-dlp`).
- `diseno.md`: arquitectura Monolito Modular (DDD + Clean Architecture en 4 capas), esquema SQLite y contratos REST/WS.
- `docs/diagramas/`: 5 diagramas UML 2.5 en SVG vectorial puro + PNG 4K auditados.
- `Progreso/Estado_Desarrollo.md`: foto viva del bloque actual.
- `Progreso/Bitacora/`: bitácoras por sesión (`BXX_Desarrollo_AAAA-MM-DD_NNN.md`, máx. 1 por chat).
- `backend/` (`domain/`, `application/`, `interfaces/`, `infrastructure/`, `main.py`) · `frontend/` (React + TS + Vite) · `tests/`.

---

## 3. Estado actual real (Hechos confirmados vs. Pendientes)
- **Implementado y verificado automáticamente (`B01`–`B05`):**
  - Backend DDD + Clean Architecture 4 capas en Python 3.11 + FastAPI + SQLite ACID + motor de audio doble deck (`sounddevice` + `FFmpeg 9.1` con `librubberband` + `Spotify Pedalboard 0.9.26` con bypass transparente y limitador limpio confirmado en parlantes por el usuario) + analizador (`librosa`, `scipy`, `pyloudnorm` a `-14 LUFS`, Rueda de Camelot, secciones/drop).
  - Mejoras de `B02`–`B04`: desacople de locks (`DEC-017`), código en español latino (`DEC-016`), `Pedalboard` + SoundCloud `scsearch:` (`DEC-018`), *loop-roll* automático/manual, pads sintetizados en CPU, cortes al *downbeat*, stems `HPSS` + `demucs` opcional (`DEC-019`) y recuperación segura en pausa tras reinicio del servidor.
  - Mejoras de `B05`: progresión automática de fases contextual, escalado natural de BPM por fase y familia de género, cambio gradual acotado, reacción gradual a omisiones y búsquedas automáticas contextualizadas + deduplicadas (`DEC-020`).
  - Frontend React + TypeScript + Vite (`frontend/dist/`, 0 errores, `Cache-Control: no-store` en `index.html`) y suite `pytest` (`27/27 PASSED`, incluyendo aislamiento AST de `backend/domain/`).
- **Pendiente de implementar (`B06`–`B07`) y validar en vivo (`B08`):**
  - `B06`: Cabina DJ interactiva estilo VirtualDJ (2 discos giratorios Deck A/B, formas de onda enfrentadas con `cueIn`/`cueOut`/`drop`, consola central con medidores VU y crossfader, loops rápidos y cuadrícula grande de pads de Audio FX: Bocina/Air Horn, Sirena, Impacto/Explosión, Subida, Freno Vinilo y Transición).
  - `B07`: planificador de eventos editable, modo asistido y aprendizaje local restablecible.
  - `B08`: validación audible integral en parlantes reales y revisión de licencia `GPL-3.0` de `Pedalboard` antes de distribuir.

---

## 4. Reglas esenciales vigentes
- **Idioma:** 100 % español latino en UI, mensajes y documentación.
- **Costo y portabilidad:** $0 en APIs/servicios obligatorios; 100 % CPU portable a cualquier PC Windows sin GPU.
- **Arquitectura y código:** principios **SOLID + DDD + Clean Architecture** (`domain/` con cero imports externos).
- **Git en `main`:** se trabaja directo en `main` y se crea un **tag inmutable** al cerrar cada bloque (`b01-v1.0`, `b02-v1.1`...) para poder volver a cualquier bloque anterior sin ramas.
- **Honestidad verificable:** diferenciar siempre *propuesto*, *implementado* y *validado*; nunca declarar validado sin prueba real del usuario.
- **Saneamiento (repo público):** cero credenciales, cero rutas con usuario de Windows y cero videos `.mp4` de terceros en Git.
