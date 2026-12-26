# DJ IA — Especificación inicial de requisitos

**Versión:** 2.3 (especificación integral validada de todos los módulos A–G — lista para `B02`–`B08`)  
**Etapa:** En evolución por bloques (`B01` cerrado con tag `b01-v1.0`; siguiente: `B02`)  
**Estado:** Aprobado por el usuario — adaptable a cualquier situación, 100 % español latino (UI, comentarios e identificadores de código) y mezclas creativas reales  
**Enfoque:** Adaptable a cualquier situación o momento (fiestas, reuniones, celebraciones deportivas y uso cotidiano)  
**Idioma:** Español latino (interfaz, mensajes y documentación)  
**Objetivo de costo:** $0 en APIs, servicios y servidores obligatorios

> Este documento traslada a requisitos la visión conversada. Describe **lo que queremos construir**, no afirma que ya esté desarrollado ni selecciona un stack definitivo.

## 1. Idea del producto

**DJ IA** es una aplicación musical autónoma que permite al usuario configurar el tipo de evento y el ambiente deseado, personalizar géneros y artistas, seleccionar una canción o delegar la selección al sistema y disfrutar una sesión musical continua. Su principal diferencia con una playlist convencional es que identifica **qué canción conviene después, cuándo debe entrar y cómo mezclarla**; no tiene que esperar a que termine la pista actual. El usuario puede pedir nuevas canciones o cambiar el ambiente en cualquier momento sin convertirse en DJ.

La aplicación pretende comprender tanto las características de cada canción como **la cronología de la sesión**: qué sonó, qué se omitió, qué pidió el usuario y hacia dónde debe evolucionar musicalmente la experiencia.

Los contextos de estudio, relajación, entrenamiento y otros forman parte de la visión futura; **la primera experiencia es fiesta/reunión**.

## 2. Principios confirmados

- **Principalmente visual:** selección por pantallas, tarjetas, botones, búsqueda y controles. Chat/voz opcionales más adelante.
- **Autónomo sin ser arbitrario:** el sistema decide dentro del contexto configurado; el usuario tiene la última palabra.
- **Contexto multidimensional:** *tipo de evento + ambiente emocional deseado + intensidad + gustos + evolución temporal*.
- **Selección inteligente:** no siempre elegir la canción con BPM más parecido; equilibrar transición, intención y variedad.
- **Mezcla real y mesa de DJ propia:** analizar ritmos, secciones, tonalidad y puntos musicales; operar autónomamente una **mesa de mezcla virtual completa** (EQ 3 bandas, filtros resonantes, efectos de sonido sincronizados al BPM, loops/buildups, sampler/pads y capas/stems) en lugar de un crossfade plano.
- **Edición musical interna:** capacidad futura de saltar o enlazar partes de una misma canción sin alterar el archivo original.
- **Amplitud de contenido:** no limitarse a catálogos comerciales; interés especial en remixes, versiones en vivo, música regional, cánticos de hinchadas y otras grabaciones difíciles de encontrar.
- **Fuentes desacopladas:** el motor de mezcla debe poder trabajar con audio procesable sin depender de un solo proveedor.
- **Bajo costo:** evitar infraestructura, modelos y APIs de pago como dependencia obligatoria.

## 3. Perfiles y actores

- **Organizador / usuario principal:** configura y controla la sesión; puede intervenir en cualquier momento.
- **Invitados:** disfrutan de la sesión. Las solicitudes desde otros dispositivos son una posibilidad futura, no el flujo inicial.
- **DJ IA:** responsable lógico de recomendación, evolución de ambiente y planificación de transiciones.
- **Motor de audio:** ejecuta físicamente reproducción, sincronización y mezclas.

No se necesita registro obligatorio para iniciar la primera sesión. La personalización histórica, cuando exista, deberá estar bajo control del usuario.

## 4. Flujo principal del usuario

### 4.1. Entrada
La pantalla de inicio ofrecerá como acción principal **Iniciar sesión musical**. Más adelante habrá **Planificar evento** y **Mis sesiones / preferencias**.

### 4.2. Selección de evento
El usuario elige un tipo de evento (por ejemplo: fiesta, reunión de amigos, cumpleaños, celebración, encuentro deportivo, personalizado). **El tipo de evento no determina por sí solo la emoción.**

### 4.3. Ambiente e intensidad
El usuario elige una intención emocional: alegre, despecho/desamor, nostálgico, romántico, energético, tranquilo o personalizado. La intensidad puede ser tranquila, moderada, alta o automática. Son dimensiones distintas: «fiesta + despecho + alta intensidad» es válido.

### 4.4. Preferencias
DJ IA propone géneros y artistas, basándose en el contexto y, si existen, preferencias previas. El usuario puede aceptar, añadir, quitar o modificar cada sugerencia. También puede dejar la selección completamente al sistema.

### 4.5. Primera canción
Opción 1: buscar una canción y **confirmar** que se desea iniciar con ella. Opción 2: **«Sorpréndeme, DJ IA»**, para que el sistema elija sin exigir una confirmación adicional.

### 4.6. Sesión en vivo
Mostrar canción actual, tiempo, contexto, posible siguiente canción, estado de la transición, cola y controles mínimos. La música continúa mientras se navega por el buscador o las preferencias.

### 4.7. Intervención
El usuario puede buscar una canción, confirmar su selección mediante alerta explícita de validación y elegir **«Siguiente»** (reproducir a continuación), **«Agregar a cola»** o **«Mezclar ahora»**; también puede cambiar ambiente, intensidad, artistas o géneros. DJ IA reajusta la estrategia sin detener de forma innecesaria la reproducción.

### 4.8. Cierre
El usuario puede finalizar la sesión. Si hay un plan con duración, el cierre puede prepararse musicalmente y extenderse si el usuario lo solicita. Se podrá guardar un resumen cuando se implemente el historial.

## 5. Requisitos funcionales

Prioridades: **P0 = primera versión funcional (estándar producción)**, **P1 = mejora posterior**, **P2 = visión futura**.

### A. Configuración y experiencia

| ID | Requisito | Prioridad |
|---|---|---|
| RF-001 | Permitir iniciar una sesión sin crear una cuenta obligatoria. | P0 |
| RF-002 | Presentar tipos de evento predefinidos y opción personalizada. | P0 |
| RF-003 | Permitir elegir un ambiente emocional separado del tipo de evento. | P0 |
| RF-004 | Permitir elegir intensidad tranquila, moderada, alta o automática. | P0 |
| RF-005 | Recomendar géneros según evento, ambiente e intensidad, interpretando también palabras clave de situaciones personalizadas (mañana/desayuno, entrenar, manejar, asado, trabajo) y priorizando por defecto repertorio latino/ecuatoriano con apertura global. | P0 |
| RF-006 | Recomendar artistas asociados al contexto y géneros, priorizando por defecto repertorio latino/ecuatoriano y manteniendo apertura total a cualquier artista o idioma internacional. | P0 |
| RF-007 | Permitir añadir, quitar y ajustar géneros y artistas antes de iniciar. | P0 |
| RF-008 | Permitir usar las recomendaciones sin realizar configuraciones extensas. | P0 |
| RF-009 | Mostrar en pantalla el contexto actual de la sesión. | P0 |
| RF-010 | Permitir modificar evento, ambiente, intensidad y preferencias durante la sesión; al cambiar ambiente o intensidad en vivo, ofrecer elegir explícitamente **«Cambio gradual»** o **«Lo antes posible»**. | P0 |
| RF-011 | Permitir guardar y reutilizar configuraciones favoritas. | P0 |

### B. Descubrimiento y disponibilidad musical

| ID | Requisito | Prioridad |
|---|---|---|
| RF-012 | Ofrecer búsqueda musical por nombre, artista o texto libre, incluso para grabaciones no comerciales. | P0 |
| RF-013 | Presentar resultados identificables con título, autor/canal, duración, origen, carátula y etiqueta de versión (Oficial / En vivo / Remix / Letra) cuando existan, sin pre-escucha de audio que interrumpa los parlantes. | P0 |
| RF-014 | Permitir seleccionar un resultado y confirmar su incorporación mediante **alerta/diálogo explícito de validación** antes de iniciar o encolar («Iniciar con esta canción», «Siguiente», «Agregar a cola», «Mezclar ahora»). | P0 |
| RF-015 | Soportar biblioteca local de audio procesable como respaldo y para pruebas controladas, sin ser requisito previo para usar el sistema. | P0 |
| RF-016 | Integrar búsqueda y obtención compatible con YouTube como **fuente principal** mediante caché temporal local de sesión, sin exigir API oficial de pago (sujeto a verificación de factibilidad técnica en Diseño, evaluando `yt-dlp`). En recomendaciones automáticas excluir videos < 45 s y > 10 min; en búsqueda manual no aplicar límite de duración. | P0 |
| RF-017 | Distinguir claramente si un resultado puede descubrirse, reproducirse o procesarse para mezcla; no prometer mezclas con audio inaccesible. | P0 |
| RF-018 | Permitir cambiar o incorporar proveedores sin rediseñar el motor musical. | P1 |
| RF-019 | Mantener alternativas cuando la pista elegida no esté disponible; si un video de YouTube tiene DRM, buscar y usar automáticamente la mejor versión sin DRM de la misma canción (YouTube Audio/Letra o SoundCloud vía `yt-dlp`) con un aviso discreto al usuario. | P0 |
| RF-058 | Gestionar automáticamente el caché temporal local de audio: aplicar un límite de espacio en disco, eliminar pistas ya reproducidas que no se necesiten y limpiar temporales al finalizar la sesión. | P0 |
| RF-059 | Mantener la sesión activa ante una caída temporal de internet reproduciendo pistas ya disponibles en caché local o biblioteca local, mostrando un aviso claro no bloqueante y retomando YouTube automáticamente al recuperarse la conexión. | P0 |

### C. Inicio y reproducción

| ID | Requisito | Prioridad |
|---|---|---|
| RF-020 | Permitir iniciar manualmente con una pista confirmada por el usuario. | P0 |
| RF-021 | Si no se elige pista inicial, permitir que DJ IA seleccione una según el contexto. | P0 |
| RF-022 | Mostrar pista, artista/fuente disponible, duración, progreso y estado de reproducción. | P0 |
| RF-023 | Disponer de pausar, reanudar, siguiente (saltar pista actual en 1 clic con transición rápida y limpia, sin alerta de confirmación), búsqueda sin salir de la sesión y desplazamiento manual en la pista (*seek*) disponible dentro de la mesa DJ colapsable para evitar saltos accidentales. | P0 |
| RF-024 | Mantener reproducción al abrir búsquedas, modificar cola o preferencias. | P0 |
| RF-025 | Preparar con antelación la siguiente pista para minimizar silencios. | P0 |
| RF-060 | Normalizar automáticamente el volumen percibido (loudness) entre pistas de distinta procedencia y ofrecer control de volumen maestro y silencio (mute) en la pantalla en vivo. | P0 |
| RF-061 | Permitir finalizar o reiniciar la sesión actual mediante alerta explícita de confirmación, deteniendo el audio con un desvanecimiento suave (fade-out corto) y limpiando el caché temporal de la sesión. | P0 |
| RF-062 | Mostrar aviso nativo del navegador ante cierre o recarga accidental mientras exista una sesión activa y recuperar automáticamente el estado de la sesión (contexto, cola y memoria) tras una recarga accidental. | P0 |

### D. Inteligencia musical y recomendación

| ID | Requisito | Prioridad |
|---|---|---|
| RF-026 | Analizar cada pista mediante un **enfoque híbrido** sin entrenar modelos propios ni APIs de pago: análisis acústico local (tempo/BPM, pulsos, energía, estabilidad rítmica y señales de estructura), metadatos/texto de la fuente (título, canal, género, artista) y memoria local. | P0 |
| RF-027 | Incorporar análisis de tonalidad y compatibilidad armónica (Rueda de Camelot `1A`–`12B`). | P0 |
| RF-028 | Mantener una memoria de sesión: pistas reproducidas, solicitudes, omisiones y cambios de ambiente. | P0 |
| RF-029 | Seleccionar automáticamente una siguiente pista acorde a contexto, gustos, cronología y posibilidad de transición, usando la clasificación híbrida (acústica + contexto textual/metadatos + memoria de sesión). | P0 |
| RF-030 | Evitar repetir la **misma canción** dentro de un periodo configurable o razonable, pero permitir encadenar canciones consecutivas o un set completo del mismo artista (p. ej., un set nostálgico de Marqués o de perreo de Jombriel) cuando encaje con el contexto o la elección del usuario. | P0 |
| RF-031 | Ajustar gradualmente la intensidad cuando el contexto así lo requiera (tanto en intensidad «automática» como al elegir «Cambio gradual» en vivo). | P0 |
| RF-032 | Elegir entre continuidad de estilo y cambios de género, sin romper arbitrariamente la intención del usuario. | P0 |
| RF-033 | Aprender localmente preferencias a partir de interacciones (canciones más escuchadas, pedidos y reducción automática de estilos omitidos 2 veces seguidas), con posibilidad de conservar o restablecer la memoria. | P0 |

### E. Transiciones y motor de mezclas

| ID | Requisito | Prioridad |
|---|---|---|
| RF-034 | Reproducir, sincronizar y mezclar simultáneamente al menos dos pistas —incluyendo capas/stems (voz, percusión, instrumental), loops y efectos— a partir de cualquier canción disponible sin bloqueo DRM (YouTube o biblioteca local), hacia una sola salida de audio principal (parlantes), sin requerir doble canal ni pre-escucha por audífonos. | P0 |
| RF-035 | Identificar puntos candidatos de salida/entrada sin exigir que termine la pista actual. | P0 |
| RF-036 | Preparar y ejecutar transiciones con **beatmatching y ajuste de tempo (sin deformar el tono)** cuando el material sea compatible; usar `RF-038` como alternativa segura cuando el ritmo sea irregular o el salto sea demasiado grande. | P0 |
| RF-037 | Ejecutar transición programada sin silencio inesperado ni interrupción de la pista actual. | P0 |
| RF-038 | Utilizar técnicas alternativas, como transición corta, corte en pausa o crossfade controlado, cuando la mezcla rítmica no sea apropiada. | P0 |
| RF-039 | Decidir dinámicamente cuánto tiempo mantener una canción de acuerdo con el momento de la sesión; no esperar obligatoriamente al final ni fijar duración total obligatoria. | P0 |
| RF-040 | Identificar intro, verso, coro/drop, breakdown o final con suficiente confianza para elegir puntos de entrada/salida y cambios internos. | P0 |
| RF-041 | Conectar segmentos de una misma canción (por ejemplo, intro → coro) de manera temporal, sin modificar el archivo original. | P0 |
| RF-042 | Implementar efectos de sonido DJ sincronizados al BPM (HPF/LPF resonante, Echo-Out, Reverb wash-out, Brake/Backspin), loops/loop-roll de *buildup*, separación de stems (`vocals`, `drums`, `bass`, `other`) y mashups creativos (vocal sobre beat) reutilizando librerías gratuitas (p. ej. `Spotify Pedalboard` + `FFmpeg`), adaptando la agresividad al género y ambiente (explosiva en urbano/fiesta; fluida respetando la voz en despecho/balada/salsa romántica). | P0 |
| RF-063 | Disponer de una **mesa de mezcla DJ virtual opcional y colapsable** (vista limpia por defecto + botón «Ver mesa DJ» con EQ 3 bandas, filtros, crossfader, rack de FX, loops, *seek* y sampler/pads) operada autónomamente por DJ IA (efectos musicales limpios automáticos; efectos llamativos como sirena/*airhorn* solo en ambientes festivos o disparo manual). | P0 |
| RF-043 | Mostrar que una transición se está preparando y cuál es la pista siguiente, sin saturar la interfaz. | P0 |
| RF-044 | Si falla el análisis, emplear una alternativa musical conservadora antes de bloquear la sesión. | P0 |

### F. Control e intervención

| ID | Requisito | Prioridad |
|---|---|---|
| RF-045 | Buscar una canción mientras otra continúa sonando. | P0 |
| RF-046 | Mostrar una **alerta/diálogo explícito de validación** antes de confirmar cualquier canción añadida manualmente («Siguiente», «Agregar a cola» o «Mezclar ahora»). | P0 |
| RF-047 | Incorporar canción confirmada como «siguiente», «cola» o «mezclar ahora». | P0 |
| RF-048 | Dar prioridad a solicitudes expresas sobre recomendaciones automáticas, con continuidad de audio. | P0 |
| RF-049 | Permitir consultar, eliminar (acción directa en 1 clic) y reordenar la cola. | P0 |
| RF-050 | Recalcular las recomendaciones pendientes cuando cambia el contexto, permitiendo elegir **«Cambio gradual»** o **«Lo antes posible»** y preservando la pista actual y las solicitudes confirmadas. | P0 |
| RF-051 | Ofrecer modo automático y modo asistido; el automático es el principal. | P1 |
| RF-052 | Incorporar instrucciones conversacionales o voz como complemento, no como interfaz obligatoria. | P2 |

### G. Planificación e historial

| ID | Requisito | Prioridad |
|---|---|---|
| RF-053 | Crear una sesión planificada indicando contexto, géneros, duración e intención musical; al acercarse el cierre, bajar energía en los últimos 10–15 min en fiestas largas (o mantener ritmo en rutinas cortas energéticas) mostrando botón «Extender 30 min». | P1 |
| RF-054 | Proponer etapas y evolución musical editables por el usuario. | P1 |
| RF-055 | Ejecutar el plan de forma adaptable a solicitudes realizadas en vivo. | P1 |
| RF-056 | Permitir guardar un resumen automático de cada sesión finalizada y consultarlo en el historial. | P0 |
| RF-057 | Investigar aprendizaje de técnicas de DJs a partir de grabaciones y datos adecuados. | P2 |

## 6. Reglas de comportamiento

| ID | Regla |
|---|---|
| RN-01 | Evento y emoción se eligen por separado: fiesta ≠ alegre obligatoriamente. |
| RN-02 | Intensidad musical ≠ emoción: un reguetón nostálgico puede tener energía alta. |
| RN-03 | La configuración explícita de la sesión prevalece sobre hábitos históricos. |
| RN-04 | El usuario no debe aprobar cada recomendación automática; DJ IA actúa por iniciativa propia. |
| RN-05 | Las acciones manuales de incorporar o mezclar canción («Iniciar con esta canción», «Siguiente» desde búsqueda, «Agregar a cola», «Mezclar ahora») y finalizar/reiniciar sesión requieren alerta explícita de confirmación; saltar la pista actual («Siguiente» en controles en vivo) y eliminar elementos de la cola son acciones directas en 1 clic. |
| RN-06 | «Mezclar ahora» significa máxima prontitud musicalmente viable, no corte brusco garantizado. |
| RN-07 | Cuando se selecciona una canción durante otra, la actual debe continuar mientras se prepara la transición. |
| RN-08 | La cola mezcla solicitudes fijas del usuario y recomendaciones sustituibles de la IA; una nueva dirección puede cambiar estas últimas. |
| RN-09 | DJ IA no debe afirmar que conoce el estado emocional real de los asistentes; responde a objetivos y señales explícitas disponibles. |
| RN-10 | Si no hay un punto de mezcla avanzado fiable, usar transición simple y segura. |
| RN-11 | No modificar permanentemente las pistas al editar o saltar segmentos. |
| RN-12 | Una pista solo es mezclable cuando existe acceso real al audio para procesarla. |
| RN-13 | El sistema no requiere una IA generativa de pago ni conexión a Antigravity durante la reproducción. |
| RN-14 | El sistema permite configurar cualquier situación o momento personalizado (fiestas, reuniones, celebraciones deportivas o rutinas diarias), priorizando siempre la calidad audible y las mezclas creativas reales. |
| RN-15 | En recomendaciones automáticas desde YouTube se filtran videos < 45 s y > 10 min para priorizar pistas reales; en búsquedas manuales el usuario puede elegir cualquier duración (p. ej., cánticos cortos o megamixes). |
| RN-16 | Se permite encadenar varias pistas o un set completo del mismo artista cuando el contexto o el usuario así lo favorezcan; la restricción de no repetición aplica a la misma canción, no al artista. |

## 7. Ejemplos completos de uso

### Escenario 1: Fiesta de despecho
1. El usuario pulsa «Iniciar sesión».
2. Selecciona **Fiesta**; luego **Despecho**, intensidad **Moderada**.
3. DJ IA propone vallenato romántico, bachata y reguetón nostálgico; el usuario elimina bachata y agrega salsa romántica.
4. Selecciona **«Sorpréndeme, DJ IA»**.
5. DJ IA inicia una canción disponible, analiza los candidatos y prepara otra compatible.
6. Tras algunos minutos, el sistema introduce una nueva pista en un punto musical adecuado, sin esperar obligatoriamente al final.
7. Si aparecen solicitudes de reguetón nostálgico, DJ IA puede incorporar ese género sin interpretar que el grupo «ya está alegre».

### Escenario 2: Canción solicitada a mitad de reproducción
1. La pista A está en 1:20 de 3:40.
2. El usuario busca B, la selecciona y confirma **«Siguiente»** en la alerta de validación.
3. A continúa sonando; DJ IA prepara B y busca el siguiente punto razonable de salida.
4. Por ejemplo, programa un cambio cerca de 1:48 (momento ilustrativo; el análisis real determina el tiempo).
5. Ejecuta la mezcla, B pasa a ser pista actual y el DJ continúa autónomamente.
6. Si el usuario elige **«Mezclar ahora»**, utiliza una transición más corta, sin esperar al final de A.

### Escenario 3: Cánticos de LDU Quito
1. El usuario selecciona **Celebración deportiva + Energético**.
2. Busca «barras de LDU Quito» o «Muerte Blanca».
3. DJ IA presenta grabaciones diversas y distingue cuáles tienen audio disponible para procesamiento.
4. Con dos archivos procesables, analiza pulsos, pausas, repeticiones e intensidad, incluso si el tempo es irregular.
5. Realiza una transición apropiada; no obliga a encajar ambos cánticos en BPM artificialmente.

### Escenario 4: Edición interna (posterior)
1. La canción contiene intro 0:00–0:25, verso 0:25–1:10 y coro 1:10–1:40.
2. Para sostener la energía, DJ IA propone **intro → coro**.
3. Evalúa compases y continuidad; si la unión no resulta convincente, conserva la estructura normal.
4. La edición se ejecuta solo durante la sesión y preserva el archivo de origen.

### Escenario 5: Cambio de ambiente en vivo
1. Una reunión empezó como **Alegre**, pero el organizador elige **Nostálgico**.
2. DJ IA ofrece cambio gradual o lo antes posible.
3. Mantiene la pista actual mientras prepara la dirección nueva.
4. Ajusta recomendaciones sin borrar solicitudes confirmadas del usuario.

## 8. Requisitos no funcionales iniciales

| ID | Requisito | Validación sugerida |
|---|---|---|
| RNF-01 | **Continuidad:** la reproducción no debe detenerse sin intención al navegar por la app. | Prueba de navegación mientras suena música. |
| RNF-02 | **Audio:** evitar clics, distorsiones evidentes y saltos injustificados de volumen. | Escucha controlada + mediciones de audio cuando estén disponibles. |
| RNF-03 | **Respuesta:** las solicitudes manuales deben mostrar un estado de preparación sin bloquear la interfaz. | Prueba interactiva con tareas de análisis activas. |
| RNF-04 | **Resiliencia:** si la siguiente canción falla, mantener la actual y buscar alternativa. | Simulación de fuente no disponible. |
| RNF-05 | **Usabilidad:** iniciar una sesión sin conocimientos de DJ ni instrucciones de chat. | Prueba de recorrido de configuración. |
| RNF-06 | **Compatibilidad:** interfaz web responsiva, con prioridad inicial a uso en computadora; móvil después de validar audio. | Pruebas de viewport y navegadores objetivo a definir. |
| RNF-07 | **Costo:** uso habitual sin pagos obligatorios a APIs, nube o modelos. | Revisión de dependencias y costos antes de aprobar diseño. |
| RNF-08 | **Privacidad:** preferencias e historial bajo control del usuario; preferencia por almacenamiento local. | Revisión de opciones de conservación y borrado. |
| RNF-09 | **Trazabilidad:** las decisiones relevantes deben permitir investigar por qué se seleccionó una transición. | Registro local de decisiones resumidas. |
| RNF-10 | **Robustez musical:** transiciones avanzadas solo con suficiente confianza; si no, alternativa segura. | Batería de pistas con géneros y ritmos diferentes. |

Los valores numéricos (latencia máxima, tolerancia de sincronización, tiempo de preparación y CPU/RAM) se definirán **después de medir** el prototipo y durante la validación de requisitos no funcionales.

## 9. Historias de Usuario (alcance P0)

Cada historia de usuario resume un comportamiento esencial de la primera versión funcional (P0) con criterios de aceptación verificables.

### HU-01: Configurar sesión multidimensional sin cuenta
**Como** organizador, **quiero** configurar tipo de evento, ambiente emocional, intensidad y preferencias (o aceptar las sugerencias) sin crear una cuenta, **para** iniciar la sesión rápido y acorde al momento.  
*Trazabilidad:* `RF-001`–`RF-008`, `RN-01`–`RN-03`.
- **Dado** que abro DJ IA por primera vez, **cuando** pulso «Iniciar sesión musical», **entonces** accedo directamente a la configuración sin registro ni inicio de sesión obligatorio.
- **Dado** que selecciono un tipo de evento (p. ej., Fiesta), **cuando** elijo el ambiente emocional y la intensidad, **entonces** puedo combinarlos libremente (p. ej., Fiesta + Despecho + Alta) y el sistema los trata como dimensiones independientes.
- **Dado** que el sistema propone géneros y artistas según el contexto, **cuando** añado, quito o acepto sugerencias sin ajustes extensos, **entonces** la configuración elegida queda lista y prevalece sobre cualquier hábito previo.

### HU-02: Iniciar con canción elegida o modo «Sorpréndeme, DJ IA»
**Como** organizador, **quiero** iniciar la sesión eligiendo una canción confirmada o delegando la primera pista a DJ IA, **para** arrancar la música al instante.  
*Trazabilidad:* `RF-014`, `RF-020`, `RF-021`, `RN-05`.
- **Dado** que terminé de configurar la sesión, **cuando** busco una canción y pulso «Iniciar con esta canción», **entonces** aparece una alerta explícita de confirmación y solo al aceptarla comienza la reproducción.
- **Dado** que no quiero elegir la primera pista, **cuando** pulso «Sorpréndeme, DJ IA», **entonces** DJ IA selecciona, prepara y reproduce una pista acorde al contexto sin pedir confirmación adicional.
- **Dado** que la canción manual seleccionada no está disponible o no es procesable, **cuando** intento iniciar con ella, **entonces** el sistema informa claramente el motivo y me ofrece alternativas compatibles.

### HU-03: Buscar en YouTube y respaldo local con disponibilidad clara
**Como** organizador, **quiero** buscar canciones por nombre, artista o texto libre (incluyendo remixes, música regional y cánticos) desde YouTube o archivos locales, **para** saber de inmediato cuáles se pueden reproducir y mezclar.  
*Trazabilidad:* `RF-012`–`RF-017`, `RF-019`, `RN-12`.
- **Dado** que ingreso un término de búsqueda libre, **cuando** se muestran los resultados, **entonces** cada elemento presenta título, autor/canal, duración, origen e imagen (cuando existan).
- **Dado** que existen resultados con distintas capacidades técnicas, **cuando** reviso la lista, **entonces** el sistema distingue claramente cuáles son descubribles, reproducibles o procesables para mezcla, sin prometer mezclas sobre audio inaccesible.
- **Dado** que no tengo archivos locales cargados, **cuando** uso DJ IA normalmente, **entonces** YouTube funciona como fuente principal y los archivos locales quedan disponibles como respaldo opcional.

### HU-04: Selección autónoma híbrida con memoria de sesión y variedad
**Como** organizador, **quiero** que DJ IA elija automáticamente las siguientes canciones usando análisis de audio, metadatos y lo ocurrido en la sesión, **para** mantener coherencia musical sin aprobar cada pista.  
*Trazabilidad:* `RF-016`, `RF-026`, `RF-028`–`RF-032`, `RN-04`, `RN-09`, `RN-15`, `RN-16`.
- **Dado** que hay una sesión activa en modo autónomo, **cuando** DJ IA necesita elegir la siguiente pista, **entonces** combina análisis acústico local, metadatos/texto de la fuente y memoria de sesión (reproducidas, omitidas, pedidas y cambios de ambiente) sin exigir modelos propios ni APIs de pago, filtrando automáticamente videos < 45 s y > 10 min en recomendaciones de YouTube.
- **Dado** que una pista ya sonó recientemente en la sesión, **cuando** el sistema evalúa candidatos, **entonces** evita repetir la misma canción dentro del periodo razonable de la sesión, pero puede encadenar canciones o incluso un set completo del mismo artista cuando encaje con el contexto o la elección del usuario.
- **Dado** que la intensidad está en «automática» o hay una evolución contextual en curso, **cuando** encadena varias pistas, **entonces** ajusta la intensidad gradualmente y alterna continuidad y variedad sin romper la intención configurada.

### HU-05: Mezcla continua con beatmatching, duración dinámica y alternativa segura
**Como** organizador, **quiero** que DJ IA prepare y mezcle la siguiente canción antes de que termine necesariamente la actual, **para** disfrutar una sesión continua de nivel DJ.  
*Trazabilidad:* `RF-025`, `RF-034`–`RF-039`, `RF-043`, `RF-044`, `RN-10`.
- **Dado** que una pista compatible está sonando, **cuando** se acerca un punto musical adecuado de salida, **entonces** la siguiente pista ya está preparada en segundo plano, se muestra en pantalla el estado de preparación y se ejecuta la transición sin silencio inesperado ni esperar obligatoriamente al final.
- **Dado** que ambas pistas tienen ritmo estable y tempo compatible, **cuando** DJ IA planifica la mezcla, **entonces** aplica beatmatching con ajuste de tempo sin deformar el tono.
- **Dado** que una pista tiene ritmo irregular (p. ej., cánticos), salto de BPM elevado o falla su análisis, **cuando** toca transicionar, **entonces** utiliza una técnica alternativa segura (corte limpio o crossfade controlado) antes que forzar la mezcla o detener la sesión.

### HU-06: Intervenir en vivo con alertas de validación y gestionar la cola
**Como** organizador, **quiero** buscar canciones, confirmar su acción y editar la cola mientras la música sigue sonando, **para** atender pedidos sin cortar la fiesta ni equivocarme por un toque accidental.  
*Trazabilidad:* `RF-023`, `RF-024`, `RF-045`–`RF-049`, `RN-05`–`RN-08`.
- **Dado** que una canción está sonando, **cuando** abro el buscador, reviso la cola o cambio preferencias, **entonces** la reproducción continúa sin interrupciones ni pausas involuntarias.
- **Dado** que selecciono una canción manualmente, **cuando** elijo «Siguiente», «Agregar a cola» o «Mezclar ahora», **entonces** se muestra una alerta explícita de confirmación; al confirmar, la solicitud manual tiene prioridad sobre recomendaciones automáticas y la pista actual sigue sonando mientras se prepara.
- **Dado** que una canción ya está en preparación como siguiente pista, **cuando** la elimino (en 1 clic) o la reemplazo en la cola, **entonces** el sistema cancela limpiamente esa preparación y recalcula la próxima transición sin cortar el audio actual; del mismo modo, pulsar «Siguiente» en los controles en vivo salta la pista actual en 1 clic con una transición rápida y limpia.

### HU-07: Cambiar ambiente o intensidad en vivo
**Como** organizador, **quiero** cambiar el evento, ambiente, intensidad o preferencias durante la sesión eligiendo «Cambio gradual» o «Lo antes posible», **para** adaptar el clima de la fiesta a mi ritmo.  
*Trazabilidad:* `RF-009`, `RF-010`, `RF-031`, `RF-050`.
- **Dado** que la sesión está en curso, **cuando** miro la pantalla en vivo, **entonces** veo claramente el contexto actual (evento, ambiente, intensidad y preferencias activas).
- **Dado** que modifico el ambiente o la intensidad durante la sesión, **cuando** aplico el cambio, **entonces** el sistema me ofrece elegir explícitamente entre «Cambio gradual» y «Lo antes posible».
- **Dado** que confirmo el nuevo contexto, **cuando** DJ IA recalcula la estrategia, **entonces** actualiza solo las recomendaciones automáticas pendientes y preserva la pista actual y las solicitudes manuales confirmadas.

### HU-08: Mantener volumen equilibrado y control maestro
**Como** organizador, **quiero** que el volumen percibido se mantenga parejo entre canciones de YouTube y contar con control de volumen maestro y silencio (mute), **para** evitar sustos o picos entre pistas distintas.  
*Trazabilidad:* `RF-060`, `RNF-02`.
- **Dado** que dos pistas consecutivas tienen niveles de grabación muy diferentes (p. ej., tema oficial y cántico en vivo), **cuando** se realiza la transición, **entonces** el sistema normaliza automáticamente el volumen percibido (loudness) para evitar saltos bruscos.
- **Dado** que necesito bajar o silenciar la música en un momento puntual, **cuando** uso el control de volumen maestro o el botón de mute en la pantalla en vivo, **entonces** el ajuste responde de inmediato sin afectar la cola ni la sesión.

### HU-09: Resistir fallos, pérdida de internet y controlar caché temporal
**Como** organizador, **quiero** que DJ IA resista fallos de pista o cortes temporales de internet y limpie su caché temporal, **para** evitar silencios en la fiesta y no llenar el disco de la computadora.  
*Trazabilidad:* `RF-019`, `RF-058`, `RF-059`, `RNF-04`.
- **Dado** que falla la obtención o análisis de la siguiente pista planificada, **cuando** ocurre el error, **entonces** la pista actual continúa sonando y DJ IA selecciona automáticamente una alternativa disponible.
- **Dado** que se pierde temporalmente la conexión a internet, **cuando** el sistema detecta la caída, **entonces** sigue reproduciendo lo ya disponible en caché local o biblioteca local, muestra un aviso claro no bloqueante y retoma YouTube automáticamente al volver la conexión.
- **Dado** que la sesión dura varias horas, **cuando** el caché temporal alcanza su límite de espacio, **entonces** elimina automáticamente pistas ya reproducidas que no se necesiten sin afectar la reproducción ni la siguiente pista preparada.

### HU-10: Finalizar, reiniciar o proteger la sesión frente a cierres accidentales
**Como** organizador, **quiero** una confirmación explícita antes de finalizar o reiniciar la sesión y protección ante recarga accidental del navegador, **para** evitar cortar la música por error y dejar el disco limpio al terminar.  
*Trazabilidad:* `RF-061`, `RF-062`, `RF-058`.
- **Dado** que la sesión está activa, **cuando** pulso «Finalizar sesión» o «Nueva sesión», **entonces** aparece una alerta explícita de confirmación; si cancelo, la reproducción sigue intacta.
- **Dado** que confirmo finalizar o reiniciar, **cuando** se cierra la sesión, **entonces** el audio se detiene con un desvanecimiento suave (fade-out corto) y se eliminan los archivos temporales del caché de la sesión.
- **Dado** que existe una sesión activa, **cuando** intento cerrar o recargar la pestaña accidentalmente, **entonces** el navegador muestra un aviso nativo de confirmación y, si la recarga ocurre igualmente, el sistema recupera automáticamente el contexto, la cola y la memoria de la sesión.

## 10. Criterios de aceptación de la primera versión funcional (P0)

La primera versión funcional (P0) estará validada si podemos demostrar, con audio real procesable:

1. El usuario configura **evento + emoción + intensidad + géneros**, sin escribir prompts.
2. Puede aceptar recomendaciones o modificarlas.
3. Puede iniciar eligiendo una pista o con selección automática.
4. La pantalla en vivo muestra la canción actual, el progreso y la siguiente elección.
5. El sistema selecciona una pista siguiente compatible con el contexto y la sesión.
6. Puede preparar y ejecutar una transición real entre dos pistas, antes de que termine obligatoriamente la primera.
7. Una búsqueda o una modificación del contexto no detiene la pista actual.
8. La solicitud manual confirmada tiene prioridad, y el usuario puede diferirla, ponerla en cola o pedir cambio inmediato.
9. Un fallo de preparación no produce bloqueo total ni declara una mezcla inexistente.
10. Las mezclas se evalúan **por resultado audible**, no únicamente por pruebas de software.

Las pruebas audibles de la primera versión funcional (P0) se realizarán en **computadora** utilizando pistas obtenidas desde **YouTube** (incluyendo fiesta, despecho y cánticos/ritmos irregulares), manteniendo el soporte de archivos locales como respaldo para pruebas controladas. La factibilidad técnica de obtención y preparación anticipada desde YouTube se comprobará al iniciar Diseño.

## 11. Delimitación del alcance

### Primera versión funcional (P0 — estándar producción)
- Configuración visual de eventos y ambientes, con recomendaciones editables (priorizando por defecto repertorio latino/ecuatoriano, abierto a cualquier género o idioma).
- Primera canción manual o autónoma («Sorpréndeme, DJ IA»).
- **YouTube como fuente principal** (con caché temporal local de sesión, limpieza automática y filtros `< 45 s` / `> 10 min` solo en recomendaciones automáticas) y archivos locales como respaldo.
- **Clasificación híbrida** (análisis acústico local + metadatos/texto + memoria local), sin entrenar modelos propios ni APIs de pago; se permite encadenar canciones o sets completos del mismo artista.
- Sesión en vivo, cola editable y preparación anticipada en segundo plano hacia **una sola salida de audio principal**.
- **Beatmatching con ajuste de tempo (sin deformar el tono)**, **duración dinámica** de pistas, ajuste gradual de intensidad y alternativa segura para ritmos irregulares.
- **Normalización automática de volumen (loudness)** y control de volumen maestro / silencio (mute).
- Alertas/diálogos explícitos de confirmación para incorporar/mezclar canciones manuales y finalizar/reiniciar la sesión; 1 clic directo para saltar pista actual y eliminar de cola.
- Cambio de ambiente/intensidad en vivo con selector **«Cambio gradual»** vs. **«Lo antes posible»**.
- Continuidad ante fallos de pista o caída temporal de internet, aviso nativo y recuperación de estado ante recarga accidental del navegador, y validación audible en computadora (interfaz web responsiva; móvil completo después).

### Evolución planificada por bloques (`B02`–`B08`)
- **`B02`:** fluidez total, cero trabas, eliminación de delay en controles/búsqueda y arranque rápido sin frío.
- **`B03`–`B04`:** mesa de mezcla DJ virtual propia (`RF-063`), filtros resonantes, Echo-Out al BPM, loops de *buildup*, sampler/pads de efectos, separación de stems, mashups creativos (`RF-042`) y resolución automática de alternativas sin DRM en YouTube (`RF-019`).
- **`B05`–`B07`:** narrativa/fases adaptable a cualquier situación, UI pro con visualizador de onda/puntos de mezcla, planificador editable de eventos (`RF-053`–`RF-055`), modo asistido (`RF-051`) y aprendizaje local restablecible (`RF-033`).
- **`B08`:** pruebas integrales audibles, validación de replicación en otra PC Windows y Release v2.0.

### Visión futura (post v2.0)
- Aprendizaje de estilos a partir de sets de DJs.
- Control conversacional/voz.
- Solicitudes de invitados mediante otros dispositivos.

## 12. Dependencias y riesgos que deben validarse (sin decidir tecnologías aún)

- **Audio y mezcla:** la calidad de una mezcla depende del acceso efectivo al audio, su análisis y la capacidad de procesarlo a tiempo.
- **Catálogo amplio:** la búsqueda en YouTube o herramientas no oficiales puede variar, fallar o no proporcionar audio procesable de todas las grabaciones. `yt-dlp` es una posibilidad técnica a evaluar, no una garantía universal.
- **Uso de contenidos:** el funcionamiento local no elimina automáticamente las condiciones de las plataformas y los derechos aplicables; verificar según cada integración, sin crear documentos separados de licencias.
- **Variación musical:** los cánticos deportivos y grabaciones ambientales pueden ser rítmicamente irregulares; requieren técnicas alternativas a BPM fijo.
- **IA gratuita:** priorizar recomendaciones explicables, análisis local y componentes gratuitos antes de requerir modelos pesados.
- **Web + audio local:** decidir durante diseño cómo comunicar la interfaz y el motor sin depender de infraestructura de pago.

## 13. Decisiones validadas y único punto abierto para Diseño

Decisiones cerradas para la primera versión funcional (P0):

1. **Fuente principal (YouTube):** se integra desde P0 mediante caché temporal local de sesión (con límite de espacio y limpieza automática al finalizar) para desacoplar el motor de mezcla; archivos locales quedan como respaldo y pruebas controladas.
2. **Clasificación sin entrenamiento propio:** enfoque híbrido de 3 capas (análisis acústico local + metadatos/texto de la fuente + memoria local), costo \$0.
3. **Calidad de mezcla P0:** estándar producción desde el inicio — beatmatching con ajuste de tempo sin deformar el tono, duración dinámica de pistas, ajuste gradual de intensidad y fallback seguro para ritmos irregulares o saltos grandes.
4. **Audio equilibrado y resiliencia:** normalización automática de loudness + control de volumen maestro/mute; continuidad ante caída temporal de internet usando caché o biblioteca local.
5. **Confirmación de acciones críticas y agilidad en vivo:** alerta/diálogo explícito de validación antes de «Iniciar», «Siguiente» desde búsqueda, «Agregar a cola», «Mezclar ahora» y antes de finalizar o reiniciar la sesión; acción directa en 1 clic para saltar la pista actual y eliminar elementos de la cola.
6. **Cambio de ambiente en vivo:** selector explícito **«Cambio gradual»** vs. **«Lo antes posible»**.
7. **Repertorio, duración y sets por artista:** sugerencias iniciales priorizando repertorio latino/ecuatoriano (abierto a cualquier género/idioma), filtros `< 45 s` / `> 10 min` únicamente en recomendaciones automáticas de YouTube, y permiso explícito para encadenar canciones o sets completos del mismo artista (no repetir la misma canción, sí permitir el mismo artista).
8. **Salida de audio y protección de sesión:** una sola salida de audio principal (parlantes de la fiesta) sin pre-escucha por audífonos en P0; aviso nativo ante cierre/recarga accidental y recuperación automática del estado de sesión tras una recarga.
9. **Validación y pruebas:** en computadora (diseño responsivo, validación móvil completa después) usando pistas obtenidas de YouTube (fiesta, despecho y cánticos/ritmos irregulares) evaluadas por resultado audible.
10. **Alcance P1 / P2:** se mantienen fuera de P0 (P1: edición interna `intro → coro`, análisis armónico avanzado, planificador por etapas, historial/sesiones guardadas, modo asistido; P2: stems/mashups, aprendizaje desde sets de DJs, voz/chat, invitados desde otros dispositivos y contextos estudio/entrenamiento/relajación).

**Único punto a fijar con mediciones en Diseño/prototipo:**
- Tiempos numéricos aceptables para preparación anticipada desde YouTube, «mezclar ahora» y solicitud «siguiente», límite exacto del caché temporal en disco, así como tolerancias de sincronización y uso de CPU/RAM.

**Estado de la etapa:** Etapa 1 (Requisitos) cerrada y aprobada. **Siguiente paso:** iniciar **2. Análisis y Diseño** (verificación de entorno/factibilidad técnica de YouTube y audio, arquitectura, diagrama de clases/dominio, diagramas de secuencia/estados, flujo de pantallas y definición del stack a costo $0).
