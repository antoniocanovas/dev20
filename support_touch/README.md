# Support Touch (`support_touch`)

Portal táctil de **autoformación** para los clientes de implantaciones Odoo: chat, autoevaluación, exámenes, videotutoriales, podcasts y tickets.

- **Solicitado por:** Inforges - Verticales (I+D)
- **Creado:** 2026-11-19
- **Última modificación:** 2026-11-22
- **Versión:** 20.0.1.0.0 (Odoo 20 Community)
- **Dependencias:** `base`, `mail`, `web` y `portal` (los clientes entran como usuarios de portal)
- **Demo:** módulo aparte `support_touch_demo`

## Objetivo y alcance

En esta fase solo se construye el **esqueleto funcional**: menús, modelos, vistas, permisos, flujo de publicación y la pantalla táctil. El contenido se carga a mano o con la demo.

**Fuera de alcance:** IA, OpenRouter/OpenAI, TTS, generación de contenidos, Telegram/WhatsApp, wiki, HERMES, el webhook de sincronización de contexto (recepción en el portal y módulo emisor `support_touch_sync`, que irán en otra fase) y el control de presupuesto de IA.

## Diseño: instancia central con usuarios de portal

El portal es **una instancia central de Inforges** a la que entran todos los clientes (decisión del 2026-11-19, en lugar de una compañía por cliente):

- **El cliente es un contacto de empresa** (`res.partner` con `is_company`), no una compañía. Sus empleados son **usuarios de portal**: se les da acceso con *Conceder acceso al portal* del contacto, sin licencia de usuario interno ni acceso al backend.
- **Los consultores son usuarios internos** de Inforges, con el grupo Consultor.
- El contenido es **común** (sin cliente: lo ven todos los clientes) o **de un cliente** (`partner_id`). Los chats y los tickets son del usuario, y su cliente se calcula de él (`partner_id` = la empresa del usuario).
- La multicompañía de Odoo sigue funcionando (`company_id` y una restricción por compañía en cada modelo), pero no se usa para separar clientes.

## Pantalla táctil

Un único componente OWL (`static/src/touch_screen/`) que se usa en dos sitios:

- **Portal (clientes):** **`/my/soporte`**, dentro del diseño del portal, con su tarjeta *Autoformación* en `/my` (`portal.entry`) y su miga de pan. El controlador está en `controllers/portal.py` y el componente se monta con `<owl-component name="support_touch.screen">` (registro `public_components`).
- **Backend (consultores):** acción cliente `support_touch.screen`, ruta `/odoo/soporte`, primera entrada del menú *Soporte*.

El componente solo usa servicios que existen en los dos sitios (`orm`, `notification`). La instalación como aplicación y el menú de inicio de Odoo solo aparecen en el backend. `support.touch` trabaja siempre en el idioma del usuario, porque el portal no lo manda en sus llamadas. Las traducciones JS también se cargan en el portal (`ir.http._get_translation_frontend_modules_name`).

- **Inicio:** seis teselas grandes (dos columnas en el móvil, tres en la tableta o el PC): Chat, Autoevaluación, Examen, Videotutoriales, Podcast y Tickets. Bajo el título, el nombre del cliente.
- **Filtro por tema** (Todo / un tema; solo los temas con contenido para el usuario), en todas las pantallas salvo con un elemento abierto. Se recuerda en el dispositivo (`localStorage`). Los elementos sin tema solo aparecen con *Todo*.
- **Recientes:** en el inicio, los 10 últimos elementos abiertos por el usuario (de cualquier sección) y, dentro de cada sección, los de esa sección. *Retomar* abre el elemento. Solo se ofrecen los que el usuario aún puede abrir.
- **Autoevaluación:** la pregunta y el botón *Ver solución*.
- **Examen:** opción única, o varias si la pregunta tiene más de una correcta («Elige todas las opciones correctas»). *Corregir* guarda un intento y muestra la nota, qué preguntas se han acertado y cuáles eran las correctas; *Repetir* vuelve a empezar. En la lista: número de preguntas, última y mejor nota.
- **Videotutoriales:** YouTube o Vimeo se incrustan; un archivo subido se reproduce con `<video>`; cualquier otro enlace se abre en una pestaña nueva.
- **Podcast:** reproductor `<audio>` con el archivo o la URL, y el enlace.
- **Chat:** conversaciones propias, nueva conversación, escribir y enviar (Intro envía; Mayús+Intro, salto de línea). Aviso fijo «Esto es IA y me puedo equivocar».
- **Tickets:** los propios (al consultor, también los asignados). *Nuevo ticket* con asunto y descripción. Al abrir uno: estado, consultor, descripción y la **conversación** (los comentarios del cliente y del consultor, no las notas internas), con un cuadro para escribir mientras no esté cerrado. Lo que escribe el cliente queda en el chatter del ticket.
- **Consultores:** ven el contenido de todos los clientes, con el nombre del cliente y la etiqueta *Borrador*, y tienen *Publicar* / *Volver a borrador* en el detalle.

### Archivar por usuario y seguir donde se dejó

En **tarjetas, exámenes, vídeos, podcasts y conversaciones del chat**, cada usuario tiene su propio control (`support.progress`, una fila por usuario y elemento):

- **Archivar:** interruptor en el detalle. Un elemento archivado ya no se le propone a ese usuario, ni en *En curso* ni en *Recientes*. Cada sección tiene los botones **En curso** y **Archivadas**, y desde las archivadas el usuario puede volver a dejarlo *En curso* quitando el interruptor. A los demás usuarios no les afecta. Los tickets no lo llevan: tienen su estado.
- **Posición de vídeos y audios:** se guarda cada 10 segundos de reproducción, al pausar y al salir. Al acabar vuelve a 0. Al abrirlo otra vez empieza donde se dejó, y la lista y el detalle muestran «Seguir en m:ss» (no se reanuda en los 5 primeros segundos ni en los 5 últimos).
  - Archivos subidos y enlaces directos (`<video>` / `<audio>`): probado en el navegador (un audio de 40 s pausado en 0:12 vuelve a 0:12).
  - YouTube y Vimeo: se reanuda con el parámetro de inicio y la posición se lee con los mensajes de su reproductor (`postMessage`). **Sin probar con un vídeo real**: la demo enlaza a búsquedas de YouTube, que no se incrustan.
- Consultores: *Soporte > Contenidos > Progreso de los usuarios* (solo lectura).

**Publicar no es esto:** *Publicar* lo hace el consultor (el contenido en borrador no lo ve ningún cliente), mientras que *Archivar* es una decisión de cada usuario sobre lo ya publicado.

## Modelos

| Modelo | Descripción |
|---|---|
| `res.partner` (heredado) | Ajustes del cliente, en la pestaña **Soporte** del contacto (empresas, solo consultores): `support_auto_validate`, `support_sector`, `support_activity`. |
| `support.content.mixin` (abstracto) | Común a tarjetas, exámenes, vídeos y podcasts: `name`, `sequence`, `topic_id`, `partner_id` (cliente; vacío = común), `company_id`, `active`, `state` (draft / validated), `action_validate`, `action_draft`. |
| `support.topic` | Tema: `name`, `category_id` (`ir.module.category`), `sequence`, `company_id` (vacío = de todas), `active`. |
| `support.glossary` | Glosario de un cliente: `term`, `meaning`, `partner_id` (obligatorio), `company_id`, `active`. Término único por cliente. |
| `support.card` | Tarjeta de autoevaluación: `question` y `answer` (Html). |
| `support.exam` | Examen: `description`, `question_ids`, intentos (botón inteligente para los consultores). Solo se valida si tiene preguntas y cada una tiene al menos dos opciones y una correcta. |
| `support.exam.question` | Pregunta: `name`, `option_ids`, `multiple` (calculado: más de una correcta). |
| `support.exam.option` | Opción: `name`, `is_correct`. **`is_correct` solo lo leen los consultores** (`groups`), para que el cliente no vea la solución antes de responder. |
| `support.exam.attempt` | Intento: `exam_id`, `user_id`, `date`, `option_ids` (respuestas), `right_count`, `question_count`, `score` (%). Se puede repetir. |
| `support.media.mixin` (abstracto) | `description`, `url`, `file` (adjunto) y `file_name`. Necesita una URL o un archivo. |
| `support.video`, `support.podcast` | Videotutorial y podcast. |
| `support.chat` | Conversación: `name`, `user_id`, `partner_id` (cliente, calculado), `topic_id`, `message_ids`, `last_date`, `active`. |
| `support.chat.message` | Mensaje: `chat_id`, `role` (user / system), `body`, `date`. |
| `support.ticket` | Ticket (`mail.thread`): `name`, `description`, `state` (nuevo / en curso / cerrado), `user_id`, `partner_id` (cliente, calculado), `consultant_id`, `topic_id`. |
| `support.progress` | Progreso de cada usuario: `user_id`, `res_model`, `res_id`, `archived`, `date_archived`, `position` y `duration` (segundos). Una fila por usuario y elemento (`UNIQUE`). |
| `support.recent` | Recientes: `user_id`, `res_model`, `res_id`, `name`, `date`. Una fila por usuario y elemento (restricción `UNIQUE`). |
| `support.touch` (abstracto) | Los métodos que llama la pantalla: `get_screen_data`, `get_items` (con `archived`), `get_recent`, `open_item`, `set_state`, `set_archived`, `save_position`, `submit_exam`, `post_chat_message`, `create_ticket`, `post_ticket_message`. |

### Nota del examen

Una pregunta se acierta si las opciones elegidas son **exactamente** las correctas: ni falta ninguna ni sobra una incorrecta. Nota = aciertos / preguntas × 100, con un decimal. Se calcula al crear el intento y **se conserva** aunque después cambien las respuestas correctas (`@api.depends('exam_id', 'option_ids')`).

### Punto de extensión del chat (futura IA)

La respuesta del sistema sale de **un único método**, `support.chat._get_reply(message)`, que de momento devuelve el texto fijo «Chat en preparación: esta respuesta es un marcador de posición.». Para conectar la IA basta con heredarlo y devolver texto plano. Tiene a mano la conversación (`self.message_ids`), el tema (`self.topic_id`) y el cliente (`self.partner_id`), con su glosario y su contexto (`support_sector`, `support_activity`). El mensaje del usuario y la respuesta se guardan con `sudo` en `action_post_message`, después de comprobar que el usuario puede escribir en la conversación: el usuario no puede crear mensajes «del sistema».

### Tickets desacoplados

`support.ticket` es deliberadamente mínimo. La pantalla solo usa `create_ticket`, `get_items('tickets')`, `open_item('tickets', …)` y `post_ticket_message`. Para cambiarlo por un módulo de la OCA (`helpdesk_mgmt`) basta con adaptar esos métodos de `support.touch`.

## Temas de partida

`data/support_topic_data.xml` (`noupdate`) crea **51 temas**, uno por cada categoría de módulos que tiene alguna **aplicación** (`'application': True` en el manifiesto) en Odoo 20 **Community o Enterprise**: Ventas, CRM, Punto de venta, Contabilidad, Inventario, Compras, Fabricación, Calidad, Proyecto, Servicio de asistencia, Nómina, Sitio web, Documentos, Conocimiento, Studio, etc. Los nombres están en inglés en los datos y en español en `es.po`. Quedan fuera *Hidden* y *Shipping Connectors* (conectores de transportistas), y las categorías técnicas, de localización o de temas web, que no tienen aplicaciones.

Cada tema se vincula a su `ir.module.category` con `support.topic._link_module_categories` (la tabla `SUPPORT_TOPIC_CATEGORIES` de `models/support_topic.py`), llamado desde los datos. Las categorías de Enterprise no existen en una base Community: se crean con la misma función de Odoo (`odoo.modules.db.create_categories`), con la misma ruta y el mismo xmlid (`base.module_category_<ruta>`), así que, si después se añaden esos módulos, Odoo las reutiliza en lugar de duplicarlas. Algunas de `base` tienen otro nombre o padre con ese xmlid (por ejemplo, *Accounting/Accounting* se llama «Invoicing»); se usa la de `base`, igual que hace Odoo.

**En la pantalla, el filtro solo muestra los temas que tienen algo que el usuario puede abrir** (contenido publicado común o de su cliente, o sus chats y tickets; al consultor, todo). Así, los 51 temas no llenan la barra.

## Ajustes del cliente

Pestaña **Soporte** del contacto de empresa (solo la ven los consultores):

- `support_auto_validate` (*Publicar automáticamente el contenido de soporte*, por defecto desactivado). Si está activo, el contenido nuevo **de ese cliente** nace **publicado**; si no, nace en **borrador** y solo lo ven los consultores hasta que lo publican. El contenido común nace siempre en borrador. Cuenta la empresa del contacto elegido (`commercial_partner_id`). Al duplicar, el estado se vuelve a decidir así.
- `support_sector` y `support_activity`: contexto del cliente, para la futura IA.

## Flujo de publicación

Estados `draft` → `validated` (en pantalla, *Borrador* → *Publicado*). *Publicar* y *Volver a borrador* (botones del formulario y de la pantalla) solo para el grupo consultor: el método lo comprueba y, además, el cliente no tiene permiso de escritura. Los clientes solo ven el contenido publicado, común o suyo.

2026-11-22: los textos *Validar* / *Validado* pasan a *Publicar* / *Publicado*, a petición del usuario. Solo cambian los textos: el valor técnico del estado (`validated`), el método `action_validate` y el campo `support_auto_validate` se mantienen, así que no hace falta migrar datos.

## Grupos y permisos

- `support_touch.group_support_user` (**Usuario del portal**): el cliente. **`base.group_portal` lo implica**: en esta instancia todo usuario de portal es un cliente del portal de soporte, y basta con *Conceder acceso al portal*. Lee los temas, el glosario de su cliente y el contenido publicado, común o de su cliente (también las preguntas y opciones de esos exámenes); crea y lee sus intentos de examen; crea, lee y modifica sus chats; lee sus mensajes; crea y lee sus tickets; gestiona sus recientes. Los comentarios del ticket se escriben desde la pantalla (`post_ticket_message`, con `sudo` tras comprobar el acceso).
- `support_touch.group_support_consultant` (**Consultor**, privilegio *Soporte*, implica *Usuario interno*): gestiona todo. Se asigna a `admin` al instalar.

Odoo 20 une `ir.model.access` e `ir.rule` en **`ir.access`** (`security/ir.access.csv`, con las columnas `operation` y `domain`). Los permisos con grupo se suman entre sí (OR) y las restricciones sin grupo se aplican siempre (AND). El cliente del usuario en los dominios es `user.partner_id.commercial_partner_id.id`.

`/my/soporte` solo responde a los usuarios de los dos grupos; al resto le da 404.

## Menús de backend (consultores)

**Soporte** (aplicación, solo consultores), con *Inicio* (la pantalla táctil) · *Contenidos* (Temas, Tarjetas, Exámenes, Intentos de examen, Vídeos, Podcasts) · *Chats* · *Tickets* · *Configuración > Glosario*. Las listas permiten agrupar por cliente y filtrar el contenido común.

## Instalación y pruebas

```
cd /Users/acanovas/pycharmprojects/20odoo
/Users/acanovas/pycharmprojects/venv312/bin/python odoo-bin -c /Users/acanovas/pycharmprojects/conf/odoo20com.conf \
    -d <bd_prueba> -i support_touch_demo \
    --test-tags /support_touch,/support_touch_demo --stop-after-init --http-port 8079 --gevent-port 8084
```

Tests (`tests/test_support_touch.py`, post_install). Aíslan su contenido del que ya hubiera en la base (archivan lo existente dentro de la transacción):

- **Publicación:** estado al crear según `support_auto_validate` del cliente (también con un contacto del cliente; el contenido común nace en borrador), al duplicar, solo los consultores publican (también desde la pantalla), el cliente solo ve lo publicado y un examen sin preguntas completas no se publica.
- **Examen:** nota con preguntas de opción única y múltiple, intentos repetidos, nota conservada, corrección desde la pantalla sin enviar `is_correct`, el cliente no lee `is_correct`, intentos solo propios y de exámenes visibles (ni de otro cliente ni en borrador).
- **Recientes:** una sola fila por usuario y elemento (y `UNIQUE` en la base de datos), límite de 10, filtro por sección y sin elementos que ya no se pueden abrir.
- **Seguridad:** los usuarios de portal son usuarios de soporte; **multicliente** (común + propio, nunca el de otro cliente, tampoco preguntas ni opciones; glosario por cliente; el consultor lo ve todo con el nombre del cliente); multicompañía; chats y mensajes propios; tickets propios con su conversación (sin notas internas); el consultor gestiona todo; filtro por tema.
- **Progreso:** archivar y volver a *En curso* por usuario (sin afectar a otros, fuera de recientes, una fila por elemento), en todas las secciones salvo tickets; posición de vídeos y audios por usuario, acotada y solo en vídeos y podcasts; el progreso de un usuario no lo lee otro.
- **Temas de partida:** los 51 temas vinculados a la categoría con el xmlid que le daría Odoo (también una de Enterprise, PLM, creada en Community), y volver a vincular no crea categorías.
- **Portal (`HttpCase`):** `/my/soporte` responde al usuario de portal y monta el componente, `/my` tiene la tarjeta y un usuario interno sin el grupo recibe 404.

2026-11-20: 0 fallos (27 de `support_touch` y 2 de `support_touch_demo`), instalando solo `support_touch_demo` en una base nueva sin demo. Revisado en móvil (390×844) y tableta (1024×768) con Chrome sin interfaz: `/my` con la tarjeta, `/my/soporte` (inicio, tarjeta, examen, chat, ticket con su conversación, recientes) como cliente, y la lista de la consultora en el backend con los dos clientes. Todo en español y sin errores en la consola.

## Decisiones y limitaciones conocidas

- Los textos de la interfaz están en inglés en el código y traducidos en `i18n/es.po`, como el resto de módulos de dev20. Los datos de la demo están en español.
- Que `base.group_portal` implique el grupo de usuario de soporte supone que **la instancia es solo el portal de soporte**. Si convive con otros usos del portal, hay que quitarlo y asignar el grupo a mano.
- El contenido común nace en borrador: lo crea Inforges y lo valida un consultor.
- Los **recientes** del inicio no se filtran por tema. Dentro de una sección se muestran los de esa sección.
- En la pantalla, el consultor ve sus propios chats; todos los demás están en el backend (*Soporte > Chats*).
- Tras la corrección del examen se enseñan las opciones correctas. Si se quiere que el cliente repita sin verlas, basta con no devolver `option_ids` en `submit_exam`.
- Al cliente no le llega aviso por correo cuando el consultor contesta un ticket (no es seguidor). Queda para una fase posterior, o para el módulo de helpdesk que lo sustituya.
- La pantalla no tiene tour automatizado (recorrido JS); se ha probado con capturas. Queda como mejora.
- Odoo 20 guarda en caché, durante la transacción, el permiso de lectura de cada registro. En una petición real no afecta; en los tests hay que invalidarla (`env.transaction.invalidate_access_cache()`) tras cambiar un estado.
- Odoo 20: un campo `Binary` no admite `bytes` desde Python; hay que pasar `odoo.tools.binary.BinaryBytes(...)`.
- Si cambia el texto de una traducción que ya existe, hace falta `-u support_touch --i18n-overwrite`.
