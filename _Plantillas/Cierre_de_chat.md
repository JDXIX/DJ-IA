# Plantilla — Cierre de Chat

Ejecutar **solo cuando el usuario solicite cerrar el chat**. Genera **exactamente 1 bitácora por chat** (nunca por micro-cambio).

## Pasos obligatorios
1. Crear `Progreso/Bitacora/<BXX>_Desarrollo_AAAA-MM-DD_NNN.md` usando el próximo consecutivo global `_NNN` (nunca se reinicia por fecha) y **referenciando** las bitácoras previas sin copiar su historial.
2. Incluir las secciones obligatorias en la bitácora:
   - Encabezado (Bloque, Archivo, Fecha local, Consecutivo global, Fase, Bitácoras previas).
   - Objetivo de la sesión.
   - Trabajo realizado y archivos analizados/creados/modificados (rutas relativas).
   - Hallazgos confirmados (hechos vs. hipótesis).
   - Problemas detectados y soluciones.
   - Decisiones técnicas registradas (`DEC-NNN`).
   - Pruebas ejecutadas y resultados reales.
   - **Propuesto vs. Implementado vs. Validado** (nunca declarar validado sin prueba real confirmada).
   - Pendientes y punto exacto de continuación.
3. Actualizar `Progreso/Estado_Desarrollo.md`.
4. Si hubo decisiones técnicas relevantes nuevas, agregarlas en `_Conocimiento/Registro_Decisiones.md` (con su `DEC-NNN`).
5. Si apareció un patrón probado o antipatrón real nuevo, agregarlo en `_Conocimiento/Patrones_DJ_IA.md`.
