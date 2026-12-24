# DJ IA — Instrucciones permanentes para Antigravity

## Propósito
Construir **DJ IA**, un sistema local de gestión y mezcla musical autónoma. La experiencia principal es visual: elegir evento, ambiente, intensidad, géneros y artistas; iniciar con una canción elegida o recomendada; dejar que DJ IA seleccione, prepare y mezcle música; poder intervenir en cualquier momento.

## Fuente de verdad
1. `requisitos.md` contiene la definición del producto y los requisitos actuales.
2. `estado_actual.md` indica la etapa real de trabajo y los puntos pendientes.
3. Las decisiones explícitas nuevas del usuario prevalecen y deben reflejarse en los documentos.
4. No confundas objetivos, propuestas, implementaciones y resultados comprobados.

## Ciclo de vida acordado
1. **Requisitos (etapa actual).** Completar, revisar y validar el alcance, comportamientos, reglas y criterios de aceptación.
2. Análisis y diseño. Elegir arquitectura, herramientas, interfaces y flujos a partir de los requisitos validados.
3. Desarrollo. Implementar progresivamente.
4. Pruebas. Verificar funcionamiento, continuidad del audio y calidad audible de las mezclas.
5. Entrega y mejoras.

**No programes, instales dependencias ni definas un stack definitivo mientras estemos en Requisitos.**

## Forma de trabajo
- Al iniciar un chat, lee completos `AGENTS.md`, `requisitos.md` y `estado_actual.md` antes de responder.
- Continúa desde el estado documentado; no reinicies el análisis ni repitas decisiones ya tomadas.
- En etapa de requisitos, identifica ambigüedades relevantes, propón redacción verificable y consulta únicamente las decisiones realmente pendientes.
- Mantén clara la diferencia entre funcionalidad esencial, mejora posterior y visión futura.
- No reduzcas DJ IA a un reproductor con listas o crossfade fijo: la mezcla y la autonomía musical son el núcleo del proyecto.
- La interfaz visual es la interacción principal. Los comandos por texto o voz son secundarios, no requisitos para usar el sistema.
- No conviertas la gestión del proyecto en una estructura burocrática: **no crear `implementation_plan.md`, planificaciones obligatorias ni documentación extra sin solicitud**.
- Mantén los documentos actualizados cuando haya cambios aprobados, sin duplicar información.
- No hagas commits, push, descargas de contenido, despliegues ni operaciones destructivas sin autorización.
- Objetivo de costos: $0 en APIs, servicios y servidores obligatorios; priorizar procesamiento local.
- YouTube y contenidos poco convencionales (por ejemplo, cánticos de LDU Quito) son parte central de la amplitud de descubrimiento deseada. `yt-dlp` es candidato para integrar obtención técnica desde fuentes compatibles; **no prometas que cualquier video pueda descargarse o mezclarse** y comprueba la compatibilidad antes de implementarlo.
- Responde en español, directo, claro, sin sobreingeniería.

## Protocolo mínimo
- **INICIAR CHAT:** leer 3 archivos, resumir etapa, acuerdos y siguiente actividad.
- **CAMBIO DE REQUISITOS:** proponer corrección concreta, incorporarla cuando el usuario la confirme y actualizar `estado_actual.md`.
- **CERRAR CHAT / CERRAR DÍA:** registrar brevemente qué quedó definido, qué falta y cuál es el siguiente paso. No inventar avances.

## Inicio de esta entrega
El proyecto **no tiene código ni diseño técnico aprobado**. La siguiente acción es revisar y completar `requisitos.md`, no programar.
