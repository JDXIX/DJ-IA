# DJ IA — Histórico Completo de Bloques (Orden Cronológico Inverso)

> Las fichas más recientes se colocan siempre en la parte superior. Nunca se sobrescribe la historia de un bloque cerrado.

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
