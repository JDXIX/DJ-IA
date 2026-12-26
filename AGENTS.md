# DJ IA — Instrucciones Permanentes para Antigravity

## 1. Propósito del producto
Construir **DJ IA**, un sistema local, gratuito ($0) y portable de gestión y mezcla musical autónoma en **español latino**. La experiencia principal es visual: adaptarse a cualquier situación (fiestas, reuniones, celebraciones deportivas o momentos cotidianos), elegir ambiente emocional, intensidad, géneros y artistas, iniciar con una canción elegida o «Sorpréndeme», dejar que DJ IA seleccione, prepare y ejecute **mezclas creativas reales** (no solo crossfade plano), y poder intervenir en cualquier momento sin cortar la música.

## 2. Fuente de verdad y gobernanza
1. **Jerarquía de fuente de verdad:**
   - (1) Código y comportamiento real verificado en ejecución / escucha audible.
   - (2) Pruebas automatizadas (`tests/test_dj_ia.py`) y mediciones reales.
   - (3) Documentos maestros: `requisitos.md`, `diseno.md` y `_Conocimiento/`.
   - (4) Documentación oficial de cada librería o herramienta.
2. **Estructura de gobernanza (única, sin carpetas por bloque ni archivos sueltos):**
   - `_Conocimiento/`: 5 archivos maestros fijos (espejo del Proyecto de ChatGPT):
     - `Resumen_Global_ChatGPT.md` (estado global único)
     - `Indice_Bloques.md` (tabla maestra de bloques `B01`..`B08` y tags Git)
     - `Historico_Bloques_Completo.md` (fichas de cierre en orden cronológico inverso)
     - `Registro_Decisiones.md` (índice global `DEC-001`..`DEC-NNN` con bloque origen)
     - `Patrones_DJ_IA.md` (patrones comprobados y antipatrones a no repetir)
   - `_Plantillas/`: 4 plantillas operativas (`Inicio_de_chat.md`, `Cierre_de_chat.md`, `Cierre_del_dia.md`, `Cierre_de_bloque.md`).
   - `Progreso/`: `Estado_Desarrollo.md` (foto viva del bloque activo), `BXX_Notas_Release.txt` (texto plano limpio al cerrar bloque) y `Bitacora/BXX_Desarrollo_AAAA-MM-DD_NNN.md` (máx. 1 bitácora por chat; consecutivo `_NNN` global que nunca se reinicia).

## 3. Reglas permanentes de ingeniería y calidad
- **Idioma y comentarios de código:** 100 % **español latino** en interfaz, mensajes de error, documentación, respuestas, **comentarios, docstrings e identificadores de código** (nombres de módulos, clases, funciones y variables en español latino ASCII limpio sin tildes/`ñ` en identificadores a partir de `B02`, para evitar errores de codificación en Windows).
- **Arquitectura y principios:** **SOLID + DDD + Clean Architecture** en 4 capas (`backend/domain/`, `application/`, `interfaces/`, `infrastructure/` + `main.py`). Regla inviolable: `domain/` tiene **cero imports** de frameworks, SQLite, Pydantic, `yt-dlp`, `librosa`, `scipy`, `numpy` ni `sounddevice`.
- **Prioridad de diseño:** `SIMPLE, FUNCIONAL, SEGURO, RÁPIDO y mantenible` bajo **REUTILIZAR > AJUSTAR > CREAR** con reutilización crítica.
- **Costo y portabilidad:** $0 en APIs/servicios obligatorios; 100 % CPU portable a cualquier PC Windows sin exigir GPU (separación neuronal pesada solo como plug-in opcional futuro).
- **YouTube y DRM:** `yt-dlp` es fuente principal técnica; nunca prometer que cualquier video pueda descargarse o mezclarse (manejar DRM y bloqueos con aviso claro y alternativas automáticas).
- **Honestidad verificable:** prohibido inventar resultados o asumir validaciones. Diferenciar explícitamente siempre entre **hechos confirmados**, **hipótesis**, **propuesto**, **implementado** y **validado**. Las mezclas solo se consideran validadas cuando el usuario confirma el resultado audible real.
- **Privacidad y saneamiento (repositorio público en GitHub):** usar siempre **rutas relativas**; nunca subir credenciales, tokens, rutas locales con nombre de usuario de Windows, `data/`, `.venv/`, `node_modules/` ni videos `.mp4` de terceros.
- **Control humano obligatorio:** pedir confirmación antes de crear/editar bloques grandes o ejecutar `git commit`, `git push`, `git tag`, despliegues u operaciones destructivas. Trabajar directo en `main` usando **tags inmutables al cerrar cada bloque** (`b01-v1.0`, `b02-v1.1`...) para poder regresar a cualquier bloque anterior sin ramas.
- **Sin burocracia extra:** no crear `implementation_plan.md` ni documentos fuera de la estructura acordada.

## 4. Protocolo operativo (usar las plantillas en `_Plantillas/`)
- **Inicio de chat (`Inicio_de_chat.md`):** leer `AGENTS.md`, `_Conocimiento/`, `Progreso/Estado_Desarrollo.md` y la última bitácora; contrastar contra archivos reales en disco; resumir bloque activo, hechos/pendientes y esperar confirmación antes de editar.
- **Desarrollo:** trabajar dentro del bloque activo; registrar solo decisiones técnicas relevantes en `_Conocimiento/Registro_Decisiones.md` (`DEC-NNN`); correr `pytest` y `npm.cmd run build` tras cambios de código.
- **Cierre de chat (`Cierre_de_chat.md` — solo a pedido del usuario):** generar 1 bitácora `_NNN` en `Progreso/Bitacora/` (referenciando previas sin copiarlas) y actualizar `Progreso/Estado_Desarrollo.md`.
- **Cierre del día (`Cierre_del_dia.md`):** consolidar `Progreso/Estado_Desarrollo.md` sin duplicar bitácoras y evaluar si corresponde actualizar `_Conocimiento/Resumen_Global_ChatGPT.md`.
- **Cierre de bloque (`Cierre_de_bloque.md`):** bitácora final si falta, `BXX_Notas_Release.txt` en texto plano limpio, actualizar `_Conocimiento/`, crear commit + tag `bXX-vX.Y` en `main` (con autorización) e indicar exactamente qué archivos de `_Conocimiento/` reemplazar en el Proyecto de ChatGPT.
