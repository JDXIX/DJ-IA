# DJ IA — Estado actual

**Fecha de referencia:** 24/12/2026  
**Etapa del ciclo de vida:** 4. PRUEBAS Y VALIDACIÓN AUDIBLE (Motor DSP DJ real completado)  
**Estado:** Sistema completo implementado y verificado (`pytest` 7/7 PASSED, build React 444 ms, lanzador sin `Errno 10048` y portable a cualquier PC Windows sin GPU).

## Lo que está acordado
- Sistema DJ autónomo con estándar de producción desde la primera versión funcional (P0), centrado inicialmente en fiestas y reuniones.
- Interfaz principalmente visual, no conversacional obligatoria.
- Evento, ambiente emocional, intensidad, gustos y cronología de sesión como contexto.
- Primera pista manual o recomendada; selección y mezcla autónomas posteriores.
- Intervención en vivo con **alertas/diálogos explícitos de validación** antes de acciones manuales («Iniciar», «Siguiente» desde búsqueda, «Agregar a cola», «Mezclar ahora») y cierre/reinicio de sesión; **1 clic directo** para saltar la pista actual y eliminar elementos de la cola.
- Cambio de ambiente o intensidad en vivo con selector **«Cambio gradual»** vs. **«Lo antes posible»**.
- Mezcla musical real desde P0: **beatmatching con ajuste de tempo (sin deformar el tono)**, **duración dinámica** de pistas, **ajuste gradual de intensidad** (`RF-031` en P0) y alternativa segura para ritmos irregulares; **una sola salida de audio principal** (parlantes de la fiesta, sin pre-escucha por audífonos en P0); edición interna (`intro → coro`) en P1.
- **Normalización automática de volumen (loudness)** y control de volumen maestro / silencio (mute) en la pantalla en vivo (`RF-060`).
- **YouTube como fuente principal desde P0** mediante caché temporal local de sesión con **límite de espacio y limpieza automática** (`RF-058`), desacoplado del motor de mezcla; filtros `< 45 s` / `> 10 min` solo en recomendaciones automáticas (`RN-15`); archivos locales como respaldo. `yt-dlp` como alternativa técnica a verificar en Diseño.
- **Repertorio y sets por artista:** sugerencias iniciales priorizando repertorio latino/ecuatoriano (abierto a cualquier género o idioma); **se permite encadenar canciones o sets completos del mismo artista** (la no repetición aplica a la misma canción, no al artista; `RF-030`, `RN-16`).
- **Continuidad ante caída temporal de internet:** reproducción desde caché/biblioteca local con aviso no bloqueante y reconexión automática a YouTube (`RF-059`).
- **Cierre o reinicio seguro de sesión** con alerta explícita de confirmación, fade-out corto y limpieza de temporales (`RF-061`).
- **Protección ante recarga accidental:** aviso nativo del navegador antes de cerrar/recargar y recuperación automática del estado de sesión (`RF-062`).
- **Clasificación híbrida sin entrenar modelo propio:** análisis acústico local + metadatos/texto de la fuente + memoria local (costo $0).
- Validación en **computadora** (interfaz web responsiva; móvil completo después) con pruebas audibles usando pistas de YouTube (fiesta, despecho y cánticos/ritmos irregulares).
- P1 y P2 confirmados fuera de P0 (P1: edición interna, análisis armónico avanzado, planificador por etapas, historial, modo asistido; P2: stems/mashups, aprendizaje desde sets, voz/chat, invitados desde otros dispositivos, otros contextos).
- Objetivo de costo $0; procesamiento local.
- Desarrollo con Antigravity siguiendo el ciclo de vida: requisitos → análisis/diseño → desarrollo → pruebas → entrega/mejoras.
- Documentación mínima: tres archivos (`AGENTS.md`, `requisitos.md`, `estado_actual.md`). Sin `implementation_plan.md` ni documento independiente de fuentes/licencias.

## Lo que existe realmente
- Este paquete contiene **solo documentación**.
- No se ha creado, ejecutado ni probado el software.
- No hay arquitectura, librerías ni componentes técnicos definitivos aprobados.
- `requisitos.md` v2.0 (con `RF-011`, `RF-027`, `RF-040`, `RF-041` y `RF-056` promovidos y cubiertos), `diseno.md` v1.0 y 5 diagramas UML 2.5 4K auditados en `docs/diagramas/`.
- **Motor DSP DJ real 100 % CPU portable (`backend/`):** fases de la reunión (`WARMUP → BUILDUP → PEAK → COOLDOWN`) con escalado de BPM y control manual/Auto, Rueda de Camelot (`1A`–`12B`), detección de secciones y drop/coro, **EQ de 3 bandas con Bass-Swap**, **HPF Sweep + Echo-Out**, **Vocal/Beat Blend (`HPSS` ligero en CPU)**, salto interno no destructivo `intro → coro`, normalización `-14 LUFS`, `rubberband` pitch-preserving, favoritos e historial de sesiones en SQLite con migración automática segura.
- **Frontend React + TypeScript (`frontend/`):** compilado en `frontend/dist/` (`444 ms`, 0 errores) con barra de fases de la reunión, etiquetas de técnica DJ y clave Camelot en vivo, favoritas e historial en Inicio.
- **Lanzadores portables sin `Errno 10048`:** `instalar_dj_ia.ps1` (1 clic en cualquier PC Windows) e `iniciar_dj_ia.ps1` (detecta instancia activa y abre navegador, o busca puerto libre `8000..8010`).
- **Pruebas automatizadas (`tests/test_dj_ia.py`):** 7/7 PASSED (`10.64 s`).

## Pendiente de pruebas y entrega
1. Prueba auditiva real del usuario en sus parlantes (verificar EQ Bass-Swap, HPF/Echo-out, Vocal/Beat Blend, fases de la reunión, sets de un mismo artista, favoritas/historial y recarga del navegador).
2. Ajustes finos de ecualización/tiempos según la percepción auditiva del usuario.

## Siguiente acción exacta
**Abrir `http://127.0.0.1:8000` (el servidor ya está activo) o ejecutar `.\iniciar_dj_ia.ps1` para comprobar el nuevo motor DJ en vivo.**
