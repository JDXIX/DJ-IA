# DJ IA — Resumen Global (Espejo para Proyecto de ChatGPT)

**Última actualización:** 2026-12-26  
**Versión publicada en GitHub:** `v1.0` (commit `d2ab11f`, rama `main`)  
**Repositorio:** `https://github.com/JDXIX/DJ-IA`  
**Bloque recién cerrado:** `B01` — Base Funcional v1.0 (tag inmutable `b01-v1.0` en `main`)  
**Siguiente bloque:** `B02` — Fluidez, Rendimiento y Código 100 % Español Latino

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
- **Implementado y verificado automáticamente (`B01`):**
  - Backend DDD + Clean Architecture 4 capas en Python 3.11 + FastAPI + SQLite ACID + motor de audio doble deck (`sounddevice` + `FFmpeg 9.1` con `librubberband`) + analizador (`librosa`, `scipy`, `pyloudnorm` a `-14 LUFS`, Rueda de Camelot, secciones/drop).
  - Frontend React + TypeScript + Vite (`frontend/dist/`, 0 errores) con alertas de confirmación (`RN-05`), fases de reunión, favoritos (`RF-011`), historial (`RF-056`) y recuperación tras recarga (`RF-062`).
  - Lanzadores portables ASCII (`instalar_dj_ia.ps1`, `iniciar_dj_ia.ps1`) y suite `pytest` (`7/7 PASSED`).
  - Correcciones de rendimiento aplicadas tras la primera prueba real del usuario: filtro estricto `< 45 s / > 10 min` en recomendaciones automáticas, `_EchoBuffer` vectorizado, volumen inmediato y debounce de `80 ms`.
- **Pendiente de validar en vivo por el usuario y mejorar en `B02`–`B04`:**
  - Confirmar en parlantes reales que el delay de volumen y trabado desaparecieron tras el último build (`B02`).
  - Elevar las transiciones a mezclas DJ creativas reales (fraseo exacto al downbeat, EQ/filtros resonantes, loops de buildup, cortes al coro/drop y stems vocal-sobre-beat, `B03`–`B04`).

---

## 4. Reglas esenciales vigentes
- **Idioma:** 100 % español latino en UI, mensajes y documentación.
- **Costo y portabilidad:** $0 en APIs/servicios obligatorios; 100 % CPU portable a cualquier PC Windows sin GPU.
- **Arquitectura y código:** principios **SOLID + DDD + Clean Architecture** (`domain/` con cero imports externos).
- **Git en `main`:** se trabaja directo en `main` y se crea un **tag inmutable** al cerrar cada bloque (`b01-v1.0`, `b02-v1.1`...) para poder volver a cualquier bloque anterior sin ramas.
- **Honestidad verificable:** diferenciar siempre *propuesto*, *implementado* y *validado*; nunca declarar validado sin prueba real del usuario.
- **Saneamiento (repo público):** cero credenciales, cero rutas con usuario de Windows y cero videos `.mp4` de terceros en Git.
