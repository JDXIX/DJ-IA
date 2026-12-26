# Plantilla — Cierre de Bloque y Tag en `main`

Ejecutar cuando un bloque (`B01`, `B02`, ...) cumple sus criterios de aceptación (incluyendo validación audible del usuario cuando aplica).

## Pasos obligatorios
1. Si la sesión actual no tiene bitácora aún, generar la bitácora final `_NNN` en `Progreso/Bitacora/`.
2. Actualizar `Progreso/Estado_Desarrollo.md` marcando el bloque como **CERRADO** y dejando el punto de arranque del siguiente bloque.
3. Crear `Progreso/<BXX>_Notas_Release.txt` en **texto plano limpio** (solo viñetas `-`, letras, tildes, `ñ`, números, espacios, saltos de línea y puntuación normal `. , : ( )`; sin `#`, `*`, `|`, `` ` ``, `—`, `→`, `===` ni emojis).
4. Actualizar los archivos aplicables de `_Conocimiento/`:
   - `_Conocimiento/Indice_Bloques.md` (fecha de cierre, tag Git y estado **CERRADO**).
   - `_Conocimiento/Historico_Bloques_Completo.md` (agregar ficha completa del bloque en la **parte superior**).
   - `_Conocimiento/Resumen_Global_ChatGPT.md` (estado global y siguiente bloque).
   - `_Conocimiento/Registro_Decisiones.md` y `_Conocimiento/Patrones_DJ_IA.md` (solo si hubo novedades).
5. Si el bloque cambió arquitectura, requisitos o instalación, sincronizar `requisitos.md`, `diseno.md` y/o `README.md`.
6. Con autorización explícita del usuario: `git commit`, `git tag <bXX-vX.Y>` y `git push origin main --tags`.
7. Informar al usuario **exactamente qué archivos de `_Conocimiento/` debe reemplazar** en su Proyecto de ChatGPT (y recordar retirar `Estado_Desarrollo.md` si lo subió temporalmente).
