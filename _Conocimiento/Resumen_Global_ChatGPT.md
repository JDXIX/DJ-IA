# DJ IA — Resumen Global (Espejo para Proyecto de ChatGPT)

**Última actualización:** 2026-12-26  
**Versión publicada en GitHub:** `v1.2` (rama `main`, tag `b03-v1.2`)  
**Repositorio:** `https://github.com/JDXIX/DJ-IA`  
**Bloque recién cerrado:** `B03` — Motor DJ Real: Mesa Colapsable, Pedalboard y Multi-Fuente (tag inmutable `b03-v1.2` en `main`)  
**Siguiente bloque:** `B04` — Mezclas Creativas: FX, Loops, Sampler y Stems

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
- **Implementado y verificado automáticamente (`B01`–`B03`):**
  - Backend DDD + Clean Architecture 4 capas en Python 3.11 + FastAPI + SQLite ACID + motor de audio doble deck (`sounddevice` + `FFmpeg 9.1` con `librubberband` + `Spotify Pedalboard 0.9.26`) + analizador (`librosa`, `scipy`, `pyloudnorm` a `-14 LUFS`, Rueda de Camelot, secciones/drop).
  - Mejoras de `B02`: `extractor_args` configurables (`['mweb', 'web_embedded']`), desacople de locks (`DEC-017`), precalentamiento JIT en hilo secundario y código/módulos en español latino ASCII limpio (`DEC-016`).
  - Mejoras de `B03`: filtros resonantes HPF/LPF, delay al BPM y reverb con `Pedalboard` (`DEC-018`), EQ maestra 3 bandas, crossfader manual, sincronización al fotograma de salida, *seek* con rampa anti-clic, mesa DJ virtual colapsable (`RF-063`) y respaldo multi-fuente con SoundCloud `scsearch:` (`RF-019`).
  - Frontend React + TypeScript + Vite (`frontend/dist/`, 0 errores) y suite `pytest` (`13/13 PASSED`, incluyendo aislamiento AST de `backend/domain/`).
- **Pendiente de implementar (`B04`–`B07`) y validar en vivo (`B08`):**
  - `B04`: loops/loop-roll de *buildup*, sampler/pads de efectos de sonido, cortes limpios al coro/hook y stems escalables (`HPSS` mejorado + plug-in opcional `demucs`).
  - `B05`–`B07`: inteligencia musical avanzada, UI Pro y planificador de eventos.
  - `B08`: validación audible integral en parlantes reales (diferida a `B08` por decisión del usuario) y revisión de licencia `GPL-3.0` de `Pedalboard` antes de distribuir.

---

## 4. Reglas esenciales vigentes
- **Idioma:** 100 % español latino en UI, mensajes y documentación.
- **Costo y portabilidad:** $0 en APIs/servicios obligatorios; 100 % CPU portable a cualquier PC Windows sin GPU.
- **Arquitectura y código:** principios **SOLID + DDD + Clean Architecture** (`domain/` con cero imports externos).
- **Git en `main`:** se trabaja directo en `main` y se crea un **tag inmutable** al cerrar cada bloque (`b01-v1.0`, `b02-v1.1`...) para poder volver a cualquier bloque anterior sin ramas.
- **Honestidad verificable:** diferenciar siempre *propuesto*, *implementado* y *validado*; nunca declarar validado sin prueba real del usuario.
- **Saneamiento (repo público):** cero credenciales, cero rutas con usuario de Windows y cero videos `.mp4` de terceros en Git.
