Este sitio no es solo un CV: es un **producto reutilizable** — un portfolio bilingüe con búsqueda, contenido estructurado, artefactos Markdown y un asistente de IA con herramientas, anclado en la misma base de datos que estás explorando.

La experiencia pública y el CMS del admin están pensados juntos. Aquí tienes el recorrido corto; {repo_blurb}

## Qué estás viendo

### El inicio como CV vivo

La portada es deliberadamente compacta: identidad y bio primero, luego saltos y etiquetas, y bloques por sección (historias, portfolio, experiencia, competencias, herramientas, formación…). Una **barra de búsqueda fija** abajo permite consultar todo el corpus sin salir del inicio. Si el asistente está activo, el **chat flotante** convive con esa barra.

### Secciones con un trabajo cada una

| Área | Función |
| --- | --- |
| **Historias** | Casos narrativos — qué pasó, por qué importó, detalle opcional. |
| **Portfolio** | Estudios con PDF/HTML y Markdown con **gráficos, tablas y listas de recursos** en vivo. |
| **Experiencia / competencias / herramientas / formación** | Estructura clásica de CV, bilingüe, con etiquetas y búsqueda. |
| **Contacto** | Formulario endurecido (límites, honeypot, captcha opcional) hacia una bandeja privada. |
| **Documentación** | Esta página — el proyecto explicándose a sí mismo. |
| **Asistente** | Chat a página completa en `/assistant/` y burbuja en todo el sitio. |

Las secciones se pueden renombrar, reordenar u ocultar del menú o del inicio sin borrar contenido: es configuración del admin.

### Búsqueda y etiquetas

La búsqueda a texto completo (FTS en SQLite) cubre lo publicado. Filtra por tipo o sigue etiquetas desde el inicio, las historias y los estudios. Es lo bastante rápida para teclear en vivo en la barra del home.

### Bilingüe de origen

Las URLs van prefijadas (`/en/`, `/es/`). La primera visita sigue el idioma del navegador; el desplegable del encabezado recuerda la elección. Las traducciones de contenido se editan por idioma en el admin; los textos de interfaz (botones, vacíos) vienen de catálogos gettext.

## Cómo se gestiona el contenido

El día a día se edita en el **admin de Django** (UI Unfold, OTP opcional):

- **Ajustes del sitio** — nombre, bio, CV en PDF, SEO, correo de contacto privado, enlace al repositorio.
- **Tema** — colores, tipografías, paleta oscura, logo — como variables CSS en cada página.
- **Modelos de CV y relato** — competencias, herramientas, experiencia, historias, estudios, páginas, etiquetas.
- **Publicación** — borrador vs público; la búsqueda y el asistente solo ven lo publicado.

Hay una carga inicial (`load_demo`) para instalaciones nuevas. Después, la base de datos es la fuente de verdad: no hay otro CMS en runtime.

## Cómo funciona el asistente de IA

Es un **agente con tool-calling** compatible con OpenAI, no un chatbot abierto a toda la web.

1. La pregunta se limita por tasa y se guarda en una conversación de sesión.
2. El modelo recibe un prompt de sistema montado desde plantillas del admin (persona, secciones, idioma, fuentes de datos, instrucciones de enrutado).
3. Puede llamar **herramientas reales** en bucle: buscar/leer el portfolio, consultar conectores de datos abiertos (p. ej. CIS, INE, datos.gob.es o un MCP remoto), o leer documentación/código allowlisteado para explicar cómo funciona este software.
4. Cada llamada se registra y se muestra bajo la respuesta como una pastilla (ves qué usó de verdad).
5. La respuesta final son **bloques** estructurados — Markdown, recursos, gráficos, tablas — el mismo formato de artefactos que los estudios. Las listas largas se pliegan tras un «más».

Las instrucciones de enrutado en el admin son la «skill» de comportamiento: cuándo navegar, leer a fondo, hacer un análisis de datos en varios pasos o explicar el producto. Las claves API viven en el entorno del servidor; en la base solo se guarda el *nombre* de la variable.

## Por qué esto es una pieza de portfolio

- **Un stack que puedes alojar**: Django, SQLite, HTMX, plantillas nginx/systemd, CI → staging/producción.
- **Contenido y producto juntos**: los mismos artefactos e índice de búsqueda alimentan a personas y al agente.
- **Anclaje honesto**: el modelo se orienta a citar ítems del portfolio y fuentes de datos abiertos, no a inventar una carrera.
- **Reutilizable**: cambia la persona seed, el tema y los textos — conserva el shell.

Si evalúas la ingeniería, empieza por la documentación del repositorio (`docs/overview.md`, `docs/admin.md`, `docs/agent.md`) o el crédito al código fuente del pie (siempre visible). Si evalúas al analista, usa **Historias**, **Portfolio** y el asistente en este sitio.
