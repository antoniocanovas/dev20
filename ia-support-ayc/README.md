# ia-support · Clientes AYC (n8n + API del ERP de AYC)

Chat con IA, hecho en n8n, para consultar los clientes del ERP de AYC y sus precios especiales, descuentos y surtido,
y para **dar de alta o modificar** líneas de esas tablas, siempre con confirmación. No borra nada.

## Cómo funciona (para usuarios)

### Qué se le puede preguntar

Se escribe en lenguaje normal, por ejemplo:

- "Busca Ñam Ñam", "B30682488", "el cliente 4300016289" o "clientes de Cartagena".
- "¿Qué precios especiales tiene el 4300016289?" o "¿Qué descuento tiene UPPER en las madalenas?"
- "¿Qué surtido tiene el 4300016289?", "¿Puedo venderle Poker de vainilla?" o "Muéstrame el surtido 390".

El chat recuerda la conversación: si muestra una lista, basta con contestar "el segundo".

### Clientes

- Se puede buscar por **parte del nombre, CIF o código**. Si hay varios, el chat los enumera y pide elegir uno; con
  uno solo, muestra su ficha.
- Un mismo CIF puede tener **varios códigos de cliente**, uno por tienda o dirección. Son clientes distintos.
- En la ficha aparecen, cuando existen:
  - **Cadena:** el grupo al que pertenece la tienda (p. ej. GRUPO UPPER).
  - **Factura a:** el cliente al que se le factura, si no es él mismo (p. ej. las tiendas +BK facturan a VICKY FOODS).
- Si hay muchos resultados, muestra los 10 primeros y propone afinar la búsqueda.

### Precios especiales y descuentos

- Cada cliente tiene asignada **una tabla de precios especiales y otra de descuentos**.
- Las tablas **se comparten**: el chat dice cuántos clientes tienen la misma. Cambiar una tabla afecta a todos ellos.
- Cada línea es un artículo con su precio (€) o su descuento (%), y las fechas desde y hasta.
- Hay dos tablas especiales, vacías, que comparten miles de clientes: la **998** ("PES/CDP CLIENTE SIN PES/CDP",
  el cliente no tiene precios especiales o descuentos) y la **999** ("PES/CDP CLIENTE BLOQUEADO", cliente bloqueado,
  unos 34.300). En las dos el chat dice que no tiene precios especiales o descuentos.
- Las líneas que **todavía no han empezado** aparecen como "a partir del dd/mm/aaaa".
- Un mismo artículo puede salir dos veces si tiene dos periodos distintos.

### Surtido

El surtido es la **lista cerrada** de lo que se le puede vender a un cliente: lo que no está en el surtido no se le
puede vender.

- **Asignación:** cada cliente tiene un surtido, que también se comparte entre clientes, igual que las tablas de
  precios.
- **Sin surtido asignado:** un cliente con la tabla 999, o sin tabla, no tiene surtido. En surtidos, la 999 (y la 998)
  no existen como tabla: la API da 404 "No se encontró la tabla de surtido con código 999". Eso **no** significa que
  pueda comprar de todo.
- **Tipos de línea:**
  - **Artículo suelto:** ese artículo concreto.
  - **Marca completa:** todos los artículos de la marca (p. ej. DULCESOL).
  - **Grupo:** todos los artículos de ese grupo, de una marca (p. ej. "GR ENVUELTO DSOL 1" de DULCESOL) o sin marca.
    La API no dice qué artículos hay dentro de una marca o un grupo. Si se pregunta por un artículo que no está
    suelto, el chat saca su marca y su grupo de sus líneas en otras tablas (desde el 18/11/2026) y dice si entra por
    una de ellas; si el artículo no tiene ninguna línea en ninguna tabla, no lo puede comprobar.
  - **Avisos:** marcas especiales del ERP, como "CLIENTE SOLO ENDOSOS", "FIN DE SERVICIO" o "SOLO ARTÍCULOS
    AUTORIZADOS".
- **Quién hace el endoso (cliente factura).** Cuando el comercial visita la tienda, decide quién hace la venta: AYC,
  Vicky Foods u otro subdistribuidor. Cada línea del surtido es de un **cliente factura**:
  - **Genérico (0000000001):** la línea vale sea quien sea el que factura.
  - **Un cliente factura concreto** (p. ej. VICKY FOODS, 4400000173): la línea solo vale cuando el endoso lo hace él.
    Vicky Foods tiene en los surtidos las marcas Dulcesol, Hermanos Juan, BePlus y Burger King.

  El chat muestra el surtido **en un apartado por cada cliente factura**. A "¿puedo venderle X?" contesta, por
  ejemplo, "Sí, pero solo cuando el endoso lo hace Vicky Foods".

  Este cliente factura **no es** el "Factura a" de la ficha del cliente.
- **Surtido de un cliente factura:** Vicky Foods no tiene surtido propio; sus líneas están dentro de los surtidos de
  los clientes. Si se pregunta por él, el chat pide el número de surtido y muestra solo sus líneas.
- **Surtidos grandes:** muestra los primeros 60 artículos y un resumen por marca, y propone filtrar por marca,
  artículo o cliente factura.

### Dar de alta o modificar (desde el 11/11/2026)

Por ejemplo: "Cambia el precio especial del artículo 129 del cliente 4300016289 a 1,35", "Pon el descuento del 0777 de la
tabla 14 al 15 %" o "Añade el artículo 9505 al surtido 242".

1. **Vista previa.** El chat busca la tabla del cliente y enseña lo que va a cambiar: alta o modificación, artículo,
   valor anterior y nuevo, y fechas. Si la tabla la comparten otros clientes, avisa de cuántos son, porque el cambio
   les afecta a todos.
2. **Confirmación.** No se guarda nada hasta que contestas "sí". Aunque le digas que lo guarde directamente, siempre
   pide la confirmación.
3. **Resultado.** Dice lo que ha quedado guardado, o el motivo por el que el ERP no lo ha aceptado. Cada cambio queda
   apuntado en el registro "Cambios ERP AYC", una Data Table de n8n.

Reglas:

- **Números:** los precios y descuentos se escriben con coma (1,25 o 6,5 %). Si un número es ambiguo, como "1.250",
  el chat pregunta.
- **Fechas:**
  - un alta empieza hoy y no tiene fecha de fin, salvo que se indique otra cosa;
  - al modificar una línea, se mantienen sus fechas;
  - no puede haber dos líneas del mismo artículo con fechas que se solapen;
  - para cambiar el precio a partir de una fecha hacen falta dos pasos: cerrar la línea actual el día anterior y dar
    de alta la nueva.
- **Surtido:** hay que decir si la línea es genérica o de un cliente factura concreto, como Vicky Foods. Si ya está
  claro, el chat lo deduce: por la línea que ya existe, por el cliente factura consultado o por la marca.
- **Tablas 998 y 999:** la 998 es "sin precios especiales" o "sin descuentos" y la 999 es "cliente bloqueado"; las
  comparten miles de clientes. Sus líneas no se tocan.
- **Borrar:** no se borran líneas. Una línea se puede cerrar poniéndole fecha de fin.
- **Líneas creadas por el ERP:** se pueden modificar igual que las demás (arreglo de la API publicado el
  11/11/2026).

### Ampliación del 18/11/2026

- **Buscar clientes** también por el cliente al que facturan, su cadena o su surtido: "VICKY FOODS" da 297 clientes,
  292 de ellos porque facturan a Vicky Foods. La ficha incluye el surtido del cliente.
- **Clientes de una tabla:** "¿Quién más tiene la tabla de descuentos 14?" (211 clientes, con resumen por provincia y
  filtro por nombre o población). La vista previa de un cambio dice también qué clientes comparten la tabla.
- **Líneas sin cliente:** "¿Qué precios especiales vencen el 30/11/2026?" (las que terminan desde hoy hasta ese día),
  "¿En qué tablas está el 14403?", "descuentos de la marca DULCES" o "surtidos que vencen hasta el 31/12/2026". Sin
  fechas solo salen las no caducadas.
- **Artículo sin línea propia:** el chat saca su marca y su grupo de sus líneas en las tablas de precios especiales
  y dice qué línea se le aplica: la del grupo de su marca, si no la de su marca, si no la de su grupo (sin marca) y si
  no la general. En el surtido, dice si entra por una marca o un grupo.

### Cambios realizados (desde el 19/11/2026)

- El botón **📋 Cambios realizados**, arriba a la derecha del chat, abre en otra pestaña la lista de altas y
  modificaciones: fecha y hora, usuario, tipo, tabla, cliente, producto, operación, valor anterior y nuevo, vigencia y
  resultado (guardado o error, con el motivo y la petición enviada). Tiene buscador y filtros por tipo, usuario y
  resultado. Dirección directa: `https://ia-support-n8n.kw2y1s.easypanel.host/webhook/ayc-cambios` (pide el mismo
  usuario y contraseña que el chat).
- **⬇ Exportar a hoja de cálculo** descarga un Excel (`cambios-ayc-AAAAMMDD-HHMM.xlsx`) con los cambios que se ven
  en pantalla, es decir, con la búsqueda y los filtros aplicados. Lleva una columna por dato, incluida la petición.
- Se guarda **un año**: cada día a las 3:00 se borran los cambios de más de 12 meses.
- El usuario es siempre `revision`, el único que entra al chat. El chat de n8n no pasa al flujo quién se ha
  identificado, así que si un día hay más usuarios habrá que cambiar cómo se apunta.

### Novedades del 21/12/2026 (en producción desde el 21/12/2026)

- **Vocabulario de AYC.** "Cliente" o "cliente albarán" es a quién se entrega. **Subdistribuidor** es a quién se
  factura, lo que antes salía como "cliente factura" y en la ficha es "Factura a"; el chat ya solo dice
  subdistribuidor. "CSA 190" es el surtido 190, y "para servicios por X" significa que el endoso lo hace el
  subdistribuidor X.
- **Subdistribuidor por su nombre.** "Para servicios por JESUS NAVARRO": si en la tabla hay varios con ese nombre
  (JESUS NAVARRO, S.A. y JESUS NAVARRO OTRAS MARCAS), el chat pregunta solo entre ellos.
- **Cuatro agrupaciones independientes:** grupo, prefamilia, marca y familia. Una línea puede ser de una sola o de
  varias a la vez, por ejemplo "grupo GRANEA + prefamilia 1 + marca DULCES". Se ven y se pueden dar de alta en precios
  especiales, descuentos y surtidos. Para un artículo sin línea propia, el chat dice sus cuatro agrupaciones y TODAS
  las líneas de agrupación que le afectan, porque no se sabe cuál aplica el ERP si hay varias.
- **Surtidos: solo clientes con surtido.** Al buscar un cliente para trabajar con surtidos no salen los que no tienen
  surtido asignado. Con "CUDAL" salen 42 de 144.
- **`/nuevo`** (en mayúsculas o minúsculas, como `/FECHAFIN`) borra la conversación para empezar con otro cliente u operación.
- **`/FECHAFIN dd/mm/aaaa`** (o `/FECHAFIN dd/mm/aaaa surtidos`, por ejemplo) da, por cada tipo, cuántas líneas
  vencen entre un mes antes y esa fecha, tabla por tabla, y un enlace al **Informe de vencimientos**. Es una página
  con todas las líneas: código y nombre de la tabla, código y nombre del producto, valor (o subdistribuidor en
  surtidos) y fecha fin. Tiene buscador, pestañas por tipo, cambio de fecha y **⬇ Exportar a hoja de cálculo**.
  Dirección: `…/webhook/ayc-vencimientos?tipo=surtidos&hasta=31/12/2026` (mismo usuario y contraseña que el chat;
  en la copia de pruebas, `ayc-vencimientos-02`).

### Novedades del 23/12/2026 (en producción desde el 23/12/2026 a las 19:11)

- **Fecha fin obligatoria en las altas** de precios especiales, descuentos y surtidos: si no la dicen, el chat la
  pregunta (ya no pone 31/12/2500 por defecto). En una modificación, si no se da, se queda la de la línea.
- **Artículos bloqueados:** no se dan de alta líneas de un artículo bloqueado (p. ej. el 0129). La API no los
  devuelve en `articulos/listar` y además rechaza el alta ("El artículo 0129 está bloqueado"). Los clientes
  bloqueados tampoco salen: la API ya no los devuelve en búsquedas ni en las listas de clientes de una tabla.
- **Agrupaciones con un subdistribuidor "solo sus productos":** la API ya acepta la línea y la vista previa dice
  cuántos artículos activos tiene la agrupación y cuántos no son de su proveedor (p. ej. "Grupo GRANEA + marca
  DULCES tiene 17 artículos activos: 17 no son de su proveedor"). Una agrupación sin artículos activos (código mal
  puesto) no se da de alta.
- **Agrupaciones de un artículo sin línea en la tabla:** salen de `articulos/listar`, aunque el artículo no esté en
  ninguna tabla. En el alta de un artículo, la vista previa ya dice su descripción y marca.
- **Buscar tablas por su descripción** ("el surtido de El Corte Inglés" → CSA 190), en los tres tipos.
- **Surtido autorizado:** en un alta de precio especial o descuento de un artículo para un cliente concreto, se
  comprueba con `surtidos/autorizado` que el artículo está en su surtido y, si no, se bloquea el alta. Si solo se da
  el número de la tabla, no se comprueba. Activado el 28/12/2026 (ver *Novedades del 28/12/2026*).

### Novedades del 28/12/2026 (en producción desde el 28/12/2026 a las 09:04)

- **Surtido autorizado activado** (`COMPROBAR_AUTORIZADO = True`): el desarrollador arregló `surtidos/autorizado`, que
  ya distingue por artículo, agrupaciones, fechas y artículos bloqueados. Ejemplo: "descuento del 5 % al 99999 para el
  4300016289" → "El artículo 99999 (EUROPALET) no está autorizado en el surtido 242 (UPPER CADENA 14 EDI)…".
- **Buscar artículos por nombre con `articulos/buscar`:** cuando el artículo buscado por palabras no tiene línea propia
  en la tabla, sus agrupaciones salen de `articulos/buscar` (antes se descargaban todas las líneas de precios
  especiales, 3,5 MB). La API busca el texto tal cual y en orden ("poker vainilla" no da nada), así que se le pide la
  palabra más larga y el flujo filtra por todas: "custodio magdalenas" encuentra 0773 y 0777. No devuelve bloqueados.
  Si no hay ninguno: "No hay ningún artículo activo con esa descripción".
- **"Magdalenas" = "madalenas":** en el ERP se escribe MADALENAS, sin g; la búsqueda lo trata igual (`plano` en
  `comun.js`).

### Novedades del 29/12/2026 (en producción desde el 29/12/2026 a las 10:09)

- **Números de tabla de 3 cifras:** el ERP solo admite números de tabla de 3 cifras, en precios especiales y en
  descuentos igual (lo confirma el desarrollador). `crear_tabla` admite solo de 1 a 997 (antes hasta 99999). Sin
  número, la API ya no toma el último más uno, sino que busca un hueco libre de 3 cifras (probado: CDP 7, PES 4, CSA 2).
- **Producción en el n8n de AYC (29/12/2026, 10:12):** el chat de producción pasa al n8n de AYC, contra el ERP de
  producción: http://172.36.30.228/webhook/6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a40/chat (solo dentro de su red). Probado
  con consultas (buscar cliente y precios especiales). Ver "Despliegue en AYC".

### Novedades del 28/12/2026, tercera parte (en producción desde el 28/12/2026 a las 17:42)

- **Líneas generales** (sin artículo ni agrupación, p. ej. el 6 % de la CDP 14): la API ya deja darlas de alta,
  modificarlas y cerrarlas (respuesta del desarrollador al mensaje del 28/12). Entrada nueva `general` = `si` en
  `actualizar_precio_especial`, `actualizar_descuento`, `quitar_precios_especiales` y `quitar_descuentos` (no en
  surtidos): hay que pedirla expresamente, para no crear una línea general por olvidar el artículo. "Quita el
  descuento general de la CDP 14" cierra solo esa; sin producto se siguen quitando todas, generales incluidas.
- **Siglas PES y CDP** en el prompt, como CSA: "PES 14" = precios especiales 14, "CDP 14" = descuentos 14.
- El precio por debajo de la tarifa 10 ya da siempre 400 con mensaje ("no se puede crear…" en un alta, "no se
  puede guardar…" en una modificación), y el chat lo enseña tal cual.
- Contacisa → AcisaERP en el manual del usuario y en el mensaje de las líneas que no se pueden cerrar.

### Novedades del 28/12/2026, segunda parte (en producción desde el 28/12/2026 a las 09:44)

- **Quitar precios especiales o descuentos** (`quitar_precios_especiales`, `quitar_descuentos`): "quitar" es cerrar
  con fecha fin = ayer (decisión del usuario, 28/12/2026). Con el artículo o la agrupación, esa línea; sin producto,
  todas las de la tabla. Vista previa con las líneas que se cierran y las que no se pueden cerrar: las que empiezan
  hoy o más tarde (la API no deja una fecha fin anterior a la desde) y las generales (la API no las deja cambiar);
  de esas dice que hay que quitarlas en el ERP. Un solo POST con todas, cada una con su valor actual (sin él, la API
  guarda 0). En el surtido, una línea se quita con `actualizar_surtido` y fecha fin = ayer.
- **Crear una tabla vacía** (`crear_tabla`): tipo, descripción (máx. 30) y número opcional (si no, el siguiente
  libre). Avisa si el número ya existe o si hay otra tabla con la misma descripción.
- **Asignar una tabla a uno o varios clientes** (`asignar_tabla`, hasta 20 nombrados): "asigna la CSA 190 al cliente
  X". Si uno es la central de su cadena (su nombre es el de la cadena, p. ej. 4301300000 GRUPO UPPER, SOC. COOP.
  (AYC), 143 tiendas), pregunta si se asigna también a sus tiendas, en el mismo cambio y con una confirmación. Vista
  previa con la tabla actual de cada cliente nombrado; en surtidos no cambia las tiendas que ya la tienen. En
  surtidos, la tabla 0 quita el surtido. Registro: una fila por cliente (tabla anterior → nueva) y una por tabla creada.

### Lo que todavía no hace

- **Consultar pedidos, facturas, albaranes o stock.**
- **API:** `http://88.27.249.204:50880/api/…` (AcisaAPI, entorno de pruebas), con la cabecera `X-api-key` (credencial
  de n8n `AycApiKeyHeader1`) y `subEmpresa=AYC`. Hay dos tipos de llamada:
  - `clientes/consultarClientes?dato=` busca clientes. Distingue mayúsculas, así que el flujo envía el dato en mayúsculas.
  - `{preciosEspeciales|descuentos|surtidos}/consultar?codigoCliente=` devuelve la tabla asignada
    `{codigoTabla, descripcion, numeroClientes}`, y `…/listarProductos?codigoTabla=` devuelve sus líneas, sin las
    caducadas pero con las futuras.
- **Líneas de surtido:** traen `codigoMarca`, `codigoGrupo`, `codigoArticulo` y `clienteFactura`.
  - El tipo de línea se deduce de los campos rellenos: un artículo numérico es un artículo suelto; sin artículo, con
    marca y sin grupo, es una marca completa; con marca y grupo, es un grupo; un código no numérico es un aviso.
  - En `clienteFactura`, `0000000001` es el genérico.
- **Flujos:** los tres ficheros se generan a la vez con `python3 n8n/build_workflow.py` (con `02`, la copia de
  pruebas), que copia en los nodos Code el contenido de `n8n/*.js`, siempre con `comun.js` delante. **No se editan a
  mano en n8n**: si se cambia algo en la interfaz, hay que pasarlo a `build_workflow.py` o se perderá en la siguiente
  instalación. Los `.js`:
  - `comun.js`: funciones comunes (`t`, `sp`, `iso`, `fallo`, `leerApi` para leer la respuesta de la API y sus
    errores, `buscador` para filtrar por palabras), las acciones (`TIPOS`) y los nombres de los clientes factura
    (`NOMBRES_CF`). Lo que se define aquí no se puede volver a declarar en los otros `.js`.
  - `normalizar.js`: deja como mucho 10 clientes y quita los espacios de relleno.
  - `tabla.js`: elige la tabla (la que da el usuario o la que devuelve `consultar`) y traduce los errores 404/400.
    Lo usan tanto las consultas como las altas y modificaciones.
  - `normalizar_condiciones.js`: precios y descuentos.
    - Separa las líneas de artículo (hasta 60, con el filtro `articulo`, que busca también en la marca y el grupo) de
      las de marca (`marcas`), grupo (`grupos`), familia (`familias`) y las generales, sin marca ni artículo
      (`generales`). Estas cuatro van siempre completas.
    - Las tablas 998 (sin precios o descuentos) y 999 (cliente bloqueado) se devuelven vacías: la 998 de descuentos trae una
      línea general al 0 %.
  - `normalizar_surtido.js`: surtido.
    - Separa avisos, marcas, grupos y artículos y agrupa por cliente factura (`clientes_factura`).
    - Con la entrada `cliente_factura`, filtra las líneas de ese cliente factura.
    - Con `articulo`, filtra los artículos y devuelve hasta 60. Si no hay coincidencia exacta, devuelve hasta 10
      `parecidos`.
    - Los nombres de los clientes factura están en `NOMBRES_CF` (`comun.js`), porque la API no los da.
  - `numero_es.js` (`aNumero`): convierte "1,25", "1.250,50 €" o "6,5 %" en un número con punto. Lo usa
    `preparar_actualizacion.js` para las peticiones de actualizar: la API guarda `"1,25"` como 125.
- **Herramientas:** las nueve llaman al flujo `AycHerramientas1` por su entrada *Consulta* (*Execute Workflow
  Trigger*), y el Switch *Acción* elige el camino por el campo `accion`. Las entradas son `accion`, `dato`,
  `codigo_cliente`, `codigo_tabla`, `articulo`, `cliente_factura`, `codigo_marca`, `codigo_grupo`, `valor`,
  `fecha_desde`, `fecha_fin`, `confirmacion`, `tipo`, `vence_desde`, `vence_hasta`, `caducadas` y `pagina`. Así la
  respuesta de la API se recorta antes de llegar al modelo; la de clientes puede pasar de 1 MB.
- **Agente:** nodo *Claude* (Anthropic directo, credencial *Inforges Anthropic*), modelo `claude-haiku-5-5`, temperatura
  0,1, hasta 4096 tokens de respuesta y caché de prompt de 5 minutos; memoria de 20 mensajes y hasta 10 iteraciones.
  Hasta el 19/12/2026 usaba OpenRouter `anthropic/claude-haiku-5.5`. Las reglas de negocio están en `SYSTEM`
  (`build_workflow.py`), reescrito y acortado el 20/12/2026 (de 8.452 a 6.280 caracteres; mismas reglas).
- **Chat:** público, con Basic Auth (credencial `AlbIaBasicAuth01`, usuario `revision`), en
  `https://ia-support-n8n.kw2y1s.easypanel.host/webhook/6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a31/chat`. No hay que usar
  `/signin?redirect=…`, que es el login de n8n. Si el navegador manda al login, abrir el chat en una ventana privada.
- **Detalles de la API que explican cómo está hecho el flujo:**
  - Los campos vienen con espacios de relleno.
  - Hay errores 500 intermitentes; los nodos HTTP de consulta hacen 2 intentos con 0,3 s entre ellos y 15 s de
    tiempo máximo. n8n repite también los 404, por eso se usan pocos intentos y poca espera (con 3 intentos y 1 s, un
    404 tardaba 2,6 s; ahora ~0,7 s). No se usa *Never Error*: con él tampoco se reintentarían los 500.
  - La respuesta se lee como texto para que un array vacío no corte el subflujo.
  - Muchas peticiones en paralelo hacen caer la API: hay que usar *Batching* de 1.
  - Hay más detalle en el anexo.
- **Altas y modificaciones:** herramientas `actualizar_precio_especial`, `actualizar_descuento` y `actualizar_surtido`
  (`accion=actualizar…`). Rama del subflujo:
  (`API tabla`) → `Tabla` → `¿Actualizar?` → `Preparar actualización` → `API líneas act` → `Plan actualización` →
  `¿Ejecutar?` → `API actualizar` → `Resultado actualización` → `Tabla registro` → `Registro` → `Respuesta actualización`.
  - **`preparar_actualizacion.js`**, que lleva delante `numero_es.js` (la tabla ya la ha decidido `Tabla`):
    - valida el producto, el valor (con `aNumero`), las fechas y el cliente factura;
    - toma la tabla del cliente o la indicada;
    - bloquea las tablas 999 y 998.
  - **`plan_actualizacion.js`:**
    - con las líneas actuales del producto, decide entre alta, modificación o sin cambios, y avisa de los solapes;
    - en surtidos elige el cliente factura: el de la línea existente, el indicado o el de la marca; si no lo sabe,
      pregunta;
    - devuelve una vista previa con `codigo_confirmacion`, un hash del cuerpo del POST. Solo ejecuta si recibe ese
      mismo código, así que el agente no puede saltarse la vista previa.
  - **`API actualizar`:** POST sin reintentos.
  - **Registro de cambios:** Data Table **"Cambios ERP AYC"**. El nodo `Tabla registro` la crea la primera vez, y en
    cada cambio se apuntan la fecha, el usuario (`revision`), la tabla, el producto, la operación, los valores, las
    fechas, el resultado y la petición. Si el registro falla, el cambio ya está hecho y se avisa. El módulo Data
    Table está desactivado en `n8n execute`, así que el registro solo funciona desde el chat real.
  - **Página de cambios** (flujo `AycRegistroCamb1`): `Cambios realizados` (Webhook GET `ayc-cambios`, Basic Auth
    `AlbIaBasicAuth01`; en la copia 02, `ayc-cambios-02`) → `Leer cambios` (Data Table, `fecha` del último año, más
    recientes primero) → `Página cambios` (`n8n/cambios.js`) → `¿Exportar?`. Sin `?formato=xlsx`: HTML con filtros en
    el navegador → `Responder cambios`. Con `?formato=xlsx` (y `q`, `tipo`, `usuario`, `resultado`, que el botón copia
    de los filtros): una fila por cambio → `Hoja de cálculo` (Convert to File, xlsx) → `Descargar hoja` (adjunto).
    El botón es el enlace del final del mensaje de bienvenida: el CSS del chat (`customCss`) lo fija en la cabecera, y
    el widget abre los enlaces en otra pestaña.
  - **Histórico de un año:** `Cada día` (3:00, hora del servidor) → `Borrar cambios de más de 1 año` (Data Table,
    borra las filas con `fecha` de hace más de 12 meses).
  - **El nodo `Sin ejecutar`** recoge la vista previa, las preguntas y los errores. El subflujo devuelve la salida
    del último nodo, y la rama "false" de un If no devolvería nada.

## Instalarlo en n8n

Los tres flujos tienen id fijo (`ChatIaClienAYC01`, `AycHerramientas1` y `AycRegistroCamb1`) y ya apuntan a las
credenciales `API AYC (X-api-key)` (id `AycApiKeyHeader1`), *Inforges Anthropic* (id `D5TLkG0FRYrgJ3Ov`) y
*Albaranes IA - Basic Auth* (id `AlbIaBasicAuth01`, usuario `revision`) para entrar al chat publicado.

```sh
# credencial (cred.json fuera del repositorio):
# [{"id":"AycApiKeyHeader1","name":"API AYC (X-api-key)","type":"httpHeaderAuth","data":{"name":"X-api-key","value":"<clave>"}}]
C=$(docker ps -q -f name=ia-support_n8n.1)
docker cp cred.json $C:/tmp/ && docker exec $C n8n import:credentials --input=/tmp/cred.json && docker exec $C rm /tmp/cred.json
for f in chat-ia-clientes-ayc-herramientas chat-ia-clientes-ayc-registro chat-ia-clientes-ayc; do
  docker cp $f.json $C:/tmp/w.json && docker exec $C n8n import:workflow --input=/tmp/w.json; done
```

Después, publicar los tres en n8n (**Publish**), y probar desde el panel Chat del flujo **Chat IA clientes AYC**:
"busca Ñam Ñam", "B30682488", "4300017472", "clientes de Cartagena".

**Los tres tienen que estar publicados.** Un subflujo sin publicar da *"Workflow is not active and cannot be
executed"* al llamar a una herramienta. `n8n publish:workflow --id=…` los publica en la BD, pero el n8n en marcha no
registra la URL del chat (ni la de `ayc-cambios`) hasta reiniciarlo, o hasta despublicar y volver a publicar desde la
interfaz.

## Actualizar los flujos instalados

Servidor: `ssh -p 22022 root@217.154.182.5` (Easypanel, proyecto `ia-support`; contenedores `ia-support_n8n.1…` y
`ia-support_n8n-db.1…`; n8n 3.6.8 desde el 19/12/2026). Pasos para subir una versión nueva; se pueden subir solo los
flujos que cambian (lo normal es el de herramientas, que tiene todo el código):

```sh
python3 n8n/build_workflow.py           # regenerar los tres JSON tras tocar el .py o los .js
sh n8n/instalar.sh herramientas         # copia en /root/backups/<id>_<fecha>.json, importa y publica
sh n8n/instalar.sh                      # los tres (herramientas, registro y chat)
COPIA=02 sh n8n/instalar.sh             # la copia de pruebas
```

`import:workflow` despublica el flujo y `publish:workflow` lo vuelve a publicar en la BD, así que las herramientas
(subflujo) funcionan al momento. **La URL del chat** y la de `ayc-cambios` no se registran hasta despublicar y volver a
publicar desde la interfaz, o reiniciar n8n. Si solo cambia el flujo de herramientas, no hace falta tocar el del chat.

## Despliegue en AYC (producción, desde el 29/12/2026)

Producción va en el n8n de AYC (**http**://172.36.30.228, versión 3.7.4; no va por https), contra la API del ERP de
producción (http://172.36.30.233:50880/api). Solo se llega por el escritorio remoto de Check Point en Chrome
(https://wv7zpqhnvx.eu.zta-sase.checkpoint.com/?n=SRV_TOTANA_233, un Windows con Firefox): no hay SSH ni red desde el
Mac, así que se sube con la API pública de n8n desde ese Firefox. En ia-support siguen las copias 01 y 02 contra el
ERP de pruebas. Se desarrolla y se prueba siempre en ia-support; a AYC solo se sube.

Lo que cambia entre servidores está en `SERVIDORES` y `COPIAS['ayc']` de `build_workflow.py` (API, URL del n8n y
nombres de las credenciales). No hay nodo de configuración: los JSON de `n8n/ayc/` ya salen con los valores de AYC.
Los ID de las credenciales y del flujo de herramientas van como `POR_NOMBRE` y el panel los resuelve en AYC por su
nombre, así que no hay que apuntar ningún ID.

**En AYC (hecho el 29/12/2026):**

- Credenciales: Header Auth "API AYC (X-api-key)" (nombre `X-api-key`), Anthropic "Inforges Anthropic" (la de
  ia-support) y Basic Auth "Chat AYC - Basic Auth" (usuario y contraseña del chat en producción). Los secretos los puso
  Antonio.
- Clave de la API de n8n "ChatAYCpro" (Settings → n8n API). No se guarda en ningún sitio: se pega en el panel.
- Flujos creados y publicados: "Chat IA clientes AYC · herramientas" (hb8OnPXFyy2Erie5), "Chat IA clientes AYC ·
  registro de cambios" (NQ9AOa0ZKWG05mgl) y "Chat IA clientes AYC" (ZZvpQ14F63mlTceF).
- Chat: http://172.36.30.228/webhook/6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a40/chat. Ese Firefox no enseña el cuadro de
  usuario si ya ha recibido un 401: abrirlo en una ventana privada (Ctrl+Mayús+P).
- La Data Table "Cambios ERP AYC" se crea sola con el primer cambio; hasta entonces "Cambios realizados" sale vacía.

**Cada actualización:**

1. Probar en ia-support (copia 02 y 01) y `python3 n8n/build_workflow.py ayc`.
2. Servir los JSON y el panel con un flujo temporal de ia-support (webhook con CORS): en la sesión del 29/12 fue
   `TmpDespliegueAYC`, ruta `ayc-despliegue-<token>?f=herramientas|registro|chat|js`. Se crea y se borra con un script
   de apoyo (no está en el repositorio: si hace falta, rehacerlo con `n8n import` + `publish` como en `instalar.sh`).
3. En el Firefox remoto, en la pestaña de n8n, abrir la consola (F12; escribir «permitir pegar» la primera vez) y
   pegar: `window.AYC_URL='<url del flujo temporal>'; eval((await (await fetch(AYC_URL+'?f=js')).json()).js)`.
   Alternativa sin flujo temporal: el panel también acepta los JSON con «Examinar…».
4. En el panel: pegar la clave de la API de n8n, marcar los flujos que cambien y Desplegar. Cada flujo se busca por su
   nombre: se sustituye con el mismo ID y se publica (la URL del chat no cambia).
5. Cuidado en el escritorio remoto: F5 recarga el portal de Check Point (cierra la sesión), no Firefox; usar el botón
   de recargar de Firefox. Si hay un flujo abierto en el editor, no guardarlo después de desplegar (pisaría el nuevo).

## Probar con flujos temporales

La clave de la API está solo en la credencial de n8n (no en el repo ni en el portátil), así que las pruebas se hacen
en el servidor con un flujo temporal (`TmpSurtidoAYC01`) que se lanza con `n8n execute`: `subflujo` lo crea a partir
del flujo de herramientas (`n8n/chat-ia-clientes-ayc-herramientas.json`) y `agente`, del flujo del chat
(`n8n/chat-ia-clientes-ayc.json`). No toca los publicados:

```sh
# Subflujo (sin modelo): Consulta pasa a ser un Code con estas entradas; las que faltan van vacías.
sh pruebas/n8n_tmp.sh subflujo '{"accion":"surtidos","codigo_cliente":"4300016289","articulo":"poker"}'
sh pruebas/n8n_tmp.sh subflujo '{"accion":"clientes","dato":"B30682488"}'
# Agente: un mensaje por ejecución (sin memoria entre una y otra). Sus herramientas llaman al flujo PUBLICADO
# AycHerramientas1, así que primero hay que instalar la versión a probar. Con COPIA=02, la copia de pruebas.
sh pruebas/n8n_tmp.sh agente '¿Puedo venderle Poker de vainilla al 4300016289?'
# Página del informe de vencimientos (flujo del registro, sin el webhook): deja el HTML en un fichero.
PAGINA_HTML=/ruta/vencimientos.html sh pruebas/n8n_tmp.sh pagina '{"tipo":"descuentos","hasta":"31/12/2026"}'
# Al terminar: borra el flujo temporal y sus ejecuciones de la BD de n8n (psql en ia-support_n8n-db).
sh pruebas/n8n_tmp.sh limpiar
```

(`pruebas/flujo_tmp.py` genera el flujo temporal y `pruebas/resultado_tmp.py` resume la ejecución: herramientas
llamadas y salida del último nodo.)

Cuidados:

- **Un caso cada vez.** Un nodo HTTP con muchos items lanza todas las peticiones en paralelo: al recorrer 300 tablas,
  la API de AYC empezó a dar timeout desde la 138. Si hace falta recorrer muchas, activar *Batching* (1 petición cada vez).
- `n8n execute` corta la salida hacia los 4 MB: los casos que descargan todas las líneas de surtidos (buscar por
  palabras, informe de surtidos) no se pueden leer; probarlos con el agente o en la página.
- En el flujo temporal, el registro de cambios contesta "No se ha podido apuntar": el flujo temporal no está en el
  proyecto de n8n y no encuentra la Data Table por su nombre. En los flujos instalados sí se apunta.
- `n8n execute` necesita `N8N_RUNNERS_MODE=internal` y `N8N_RUNNERS_BROKER_PORT=5699` (el script los pone): sin ellas
  choca con el broker de tareas del n8n en marcha.
- Para ver la respuesta cruda de un endpoint nuevo, lo más rápido es un flujo temporal *Manual → HTTP Request*
  (credencial `AycApiKeyHeader1`, respuesta como texto, `onError: continueRegularOutput`) → *Code* que resuma claves
  y tamaños, con el mismo `TMP_ID` para que `limpiar` lo borre.

## Añadir otra API (receta)

Lo que se hizo con precios especiales, descuentos y surtidos:

1. Ver la respuesta real (flujo temporal, apartado anterior): forma de `consultar` y de `listarProductos`, mensajes de
   404/400, tamaños y campos con relleno o raros. Apuntarlo en el *Anexo A*.
2. Si sigue el patrón *consultar por cliente → tabla → listarProductos*, basta con: añadir la `accion` (= nombre en la
   URL, `/api/<accion>/…`) a `BASES` (la regla *tablas* del Switch *Acción*), darle nombre en `que` (`n8n/tabla.js`), crear la herramienta con
   `herramienta_condiciones(...)` y su conexión `ai_tool`. Si las líneas tienen otra forma, un Code propio detrás de
   *API productos* (como *¿Surtido?* → *Normalizar surtido*).
3. Explicar en `SYSTEM` (`build_workflow.py`) el concepto y cómo mostrarlo; regenerar.
4. Probar el subflujo con `subflujo` (casos buenos, vacíos, 404, sin datos), instalar y probar el agente con `agente`;
   apuntar los resultados en el *Anexo C*.

## Pendiente

- **Mensaje al desarrollador del 28/12/2026: CONTESTADO y comprobado** (ver Anexo C). Tarifa 10: 400 con mensaje;
  al cerrar solo cambiando la fecha fin no se exige. Generales: permitidas. `surtidos/crear`: máximo del mismo tipo
  + 1 (CSA ~993 → 994). `articulos/buscar` y `articulos/consultar` son la misma acción.
- **Tabla de descuentos 1000 (aviso del 28/12, CONTESTADO el 29/12):** el ERP solo admite 3 cifras; la 1000 queda rota
  (500 "error de conversión"). La API, sin número, ya busca un hueco de 3 cifras; con un número de 4 cifras lo sigue
  aceptando (la CDP 1002 se creó el 29/12 y está igual de rota): por eso el chat lo limita a 1–997. Las tablas rotas
  no se borran (base de pruebas).
- **Asignar a las tiendas de una central:** un POST por cliente, de uno en uno: con 143 tiendas tarda unos minutos.
  Sin probar con escritura real (solo la vista previa).
- **Mensaje al desarrollador del 23/12/2026** (`MENSAJE_DESARROLLADOR_20261223.txt`): RESUELTO y comprobado el
  28/12/2026 (ver Anexo C). Queda sin contestar qué diferencia hay entre `articulos/buscar` y `articulos/consultar`
  (devuelven lo mismo; el 28/12 el desarrollador confirma que son la misma acción). Lo del mensaje del 21/12 está resuelto: borrar o renombrar tablas se hace en AcisaERP y un cliente se queda sin
  surtido con `surtidos/asignarCliente` y `codigoTabla: 0` (probado el 28/12/2026).
- **Datos de prueba que quedan en el ERP de pruebas (21/12, 23/12 y 28/12/2026):** surtido CSA 190, grupo TARCRI genérico hasta el
  30/06/2027, y grupos GINFUS y GRANEA con JESUS NAVARRO (4400000554) hasta el 31/01/2027; precios especiales 1000
  "PRUEBA CHAT IA" (prefamilia 5 + ESPECI y 14403 vigentes, 0777 a 30 € desde el 28/12/2026, las dos de DULCES
  cerradas el 27/12/2026); tablas vacías y sin clientes: precios 1001 "PRUEBA CHAT IA 2", descuentos 1000 y surtido
  994 "PRUEBA CHAT IA". La API no deja borrarlas (se hace en AcisaERP). En la PES 1000, línea general a 9,50 €
  del 27/12/2026 cerrada el 27/12; en la PES 1001, línea general a 5 € del 01/12 al 27/12/2026. Del 29/12 (sin
  clientes): CDP 7 "PRUEBA CHAT IA 3" con el 14403 al 5 % hasta el 31/12/2027, CDP 1002 "PRUEBA CHAT IA 4" (rota),
  PES 4 y CSA 2 "PRUEBA CHAT IA 3" (vacías).
- **Subdistribuidores nuevos:** `NOMBRES_CF` (`comun.js`) tiene los diez conocidos, sacados de
  `clientes/consultarClientes`. Uno nuevo sale como "Subdistribuidor 44000…" hasta que se añada.
- Confirmar con AYC qué significan exactamente `SOLOENDOSO`, `FINDESERVI` y `CSACLIENTE` para la venta.
- Afinar el texto del agente: a veces dice "No tiene avisos" aunque las instrucciones le piden no mencionarlo.
- `buscar_lineas`: el modelo suma mal los subtotales por marca; se podrían devolver ya calculados.
- Surtidos grandes: valorar subir `LIMITE` en `normalizar_surtido.js` si se usa mucho para listar completo.
- Dato raro en pruebas: precios tabla 1, artículo 3028, precio 5749 (¿57,49?).
- **n8n y runner con `:latest`:** fijar los dos a la misma versión (hoy 3.6.8) para que un redeploy no los
  desincronice.
- **Producción:** quitar `api/salud/eco` y poner `AcisaApiDetalleErrores` y `AcisaApiSwagger` a false.

## Pruebas de la API

Directas contra la API, desde una máquina que tenga la clave (no está en el repositorio):

```sh
AYC_KEY=<clave> sh pruebas/pruebas_api.sh
```

Sin la clave, usar `pruebas/n8n_tmp.sh` (ver *Probar con flujos temporales*).

## Anexo A. Detalle de la API (hallazgos)


`GET http://88.27.249.204:50880/api/clientes/consultarClientes?dato=<texto>&subEmpresa=AYC`, cabecera `X-api-key`.
`dato` busca en nombre, CIF y código de cliente. Devuelve un array de
`{codigoCliente, nombreCliente, cif, direccion, codigoPostal, poblacion, provincia, nombreClienteFactura}`.

Campos opcionales (análisis de 45.911 clientes, 27/10/2026):

- `nombreClienteCadena`: solo viene si el cliente pertenece a una cadena (1.709, ~4 %); si no, **la clave no existe**.
  En 36 coincide con el propio nombre (es la central). Las más frecuentes: GRUPO UPPER (con variantes `(AYC)`, `(¡QUE!) *BAJA*`),
  CASH LEVANTE, EUROPAMUR, CUDAL.
- `nombreClienteFactura`: casi siempre presente, pero igual al nombre en el 94 %. Distinto en 2.502 (p. ej. las tiendas
  `+BK …` facturan a VICKY FOODS PRODUCTS SLU); falta en 35 (códigos 4350…).
- *Normalizar* los devuelve como `cadena` y `nombre_factura`, **vacíos si faltan o son iguales al nombre**, y el agente
  muestra "Cadena:" y "Factura a:" solo cuando no están vacíos, en la lista y en la ficha.
- Algunos nombres llevan `*BAJA*` en el texto; la API no tiene un campo de baja.

### Precios especiales y descuentos (29/10/2026)

Las dos APIs funcionan igual (misma cabecera y `subEmpresa=AYC`):

- `GET /api/{preciosEspeciales|descuentos}/consultar?codigoCliente=…` → la tabla asignada al cliente:
  `{codigoTabla, descripcion, numeroClientes}` (un objeto, no un array). Las tablas se comparten:
  `4300016289` (UPPER) → precios 14 `04PES UPPER-TIENDAS` y descuentos 14 `04CDP CAD 14 UPPER TIENDAS`, 216 clientes.
  La mayoría (~34.300) tienen la 999 `PES/CDP CLIENTE BLOQUEADO`, que está vacía: es "sin precios especiales/descuentos".
  Cliente inexistente: 404 `No hay datos comerciales (CLP) para el cliente y subempresa indicados.`;
  sin código: 400 `El parámetro 'codigoCliente' es obligatorio.`
- `GET /api/{preciosEspeciales|descuentos}/listarProductos?codigoTabla=…` → array de
  `{codigoArticulo, descripcion, precio|descuento, fechaDesde, fechaFin}` (fechas `dd/mm/aaaa`, código y descripción
  con relleno). Tabla inexistente (p. ej. la 12 del ejemplo): 404 `No se encontró la tarifa de precios / la tabla de
  descuentos con código 12.` Las tablas son pequeñas (máximo visto, 46 líneas en las tablas 1–60).
  No devuelve líneas caducadas pero **sí futuras** (descuentos 2: las 20 empiezan el 01/11/2026), y el mismo artículo
  puede venir dos veces con periodos distintos (precios 14, artículo 0290: desde 01/02/2024 y desde 29/10/2026).

### Surtidos (03/11/2026)

Un surtido es la lista **cerrada** de lo que se puede vender a un cliente: no se puede vender nada fuera de ella.
En el ERP las líneas se definen por producto, por marca (todos sus productos) o por marca-grupo. Hasta el 09/11/2026
la API solo devolvía `{codigoArticulo, descripcion, fechaDesde, fechaFin}` (las 14 tablas entre la 1 y la 137, 655
líneas); ahora devuelve también las líneas de marca y de grupo (ver abajo).

- `GET /api/surtidos/consultar?codigoCliente=…` → `{codigoTabla, descripcion, numeroClientes}`, como precios y
  descuentos: `4300016289` (UPPER) → 242 `UPPER CADENA 14 EDI`, 186 clientes. Los clientes con la 999 (p. ej.
  `4300017472`) dan 404 `No se encontró la tabla de surtido con código 999.`: **sin surtido asignado**. Cliente
  inexistente: 404 `No hay datos comerciales (CLP)…`.
- `GET /api/surtidos/listarProductos?codigoTabla=…` → array de artículos. Las tablas son más grandes que las de precios
  (242: 246 artículos, 34 KB; 1: 188; 105 y 106: 165). Tabla inexistente: 404 `No se encontró la tabla de surtido con código 12.`
- `fechaFin` casi siempre `31/12/2500` (sin fin) y falta en 3 líneas.
- Algunas líneas no son artículos, sino marcas del ERP: `SOLOENDOSO` *CLIENTE SOLO ENDOSOS*, `FINDESERVI` *FIN DE
  SERVICIO*, `CSACLIENTE` *CSA CLIENTE SOLO ART.AUTORIZADOS*. *Normalizar surtido* las devuelve aparte, en `avisos`.
- **Ampliada el 09/11/2026 con marcas y grupos.** Cada línea trae ahora además `codigoMarca`, `descripcionMarca`,
  `codigoGrupo`, `descripcionGrupo` (las descripciones faltan si su código va vacío). Hay cuatro clases de línea
  (recorrido de las tablas 1–140 y la 242):

  | Línea | Cómo se reconoce | Vistas |
  |---|---|---|
  | Artículo | `codigoArticulo` numérico; marca y grupo son los del artículo | 641 (+246 en la 242) |
  | Marca completa | sin artículo, con marca y sin grupo (sin `descripcion`) | 1: tabla 100, DULCESOL |
  | Grupo de una marca | sin artículo, con marca y grupo (sin `descripcion`) | 100, 126 y 242: DULCESOL GRANEA *GR ENVUELTO DSOL 1* y GRANEB *GR ENVUELTO DSOL 2* |
  | Marca del ERP | código no numérico, sin marca ni grupo | 14 (SOLOENDOSO, FINDESERVI, CSACLIENTE) |

  La API **no expande** las marcas ni los grupos en artículos: no se puede saber qué artículos entran por ellos.
  Antes de este cambio esas líneas no venían (la 242 tenía 246 líneas y ahora 248).
- **Cliente factura de cada línea (11/11/2026).** Cada línea trae `clienteFactura`: el subdistribuidor que hace el
  endoso, es decir, quien factura la venta. No es el "Factura a" de la ficha del cliente.
  - `0000000001` es el **genérico**: vale sea quien sea el que factura. No existe como cliente.
  - `4400000173` es VICKY FOODS PRODUCTS SLU: Dulcesol, Hermanos Juan, BePlus y BKING. Tiene líneas en las
    tablas 10, 100, 105, 106, 242 y 390.
  - `codigoCliente` va siempre vacío.
  - Un cliente factura no tiene surtido propio: `surtidos/consultar` con su código da 404, "El cliente no tiene
    tabla de surtido asignada".
  - *Normalizar surtido* agrupa por cliente factura (`clientes_factura`, y `cliente_factura` en cada marca, grupo
    y producto). Con la entrada `cliente_factura` solo devuelve las líneas de ese cliente factura.
  - El nombre sale de `NOMBRES_CF`, en `normalizar_surtido.js`, porque la API no lo da. Si aparece otro cliente
    factura, se muestra por su código; hay que añadirlo a ese mapa.
  - Al consultar el surtido de un cliente factura, el agente pide el número de tabla.
  - **Para las altas y modificaciones, cuando se hagan las herramientas de actualizar:** n8n enviará siempre
    `clienteFactura`.
    - Si el producto ya está en la tabla, el de su línea.
    - Si es un alta, el de las otras líneas de la misma marca en la tabla, y si no hay ninguna, `0000000001`.
    - Si se ha consultado un cliente factura, el suyo.
    - La API ya busca y guarda las líneas por ese campo.
- **Números en las altas y modificaciones (11/11/2026).** La API no se toca: si recibe un precio o un descuento
  como texto con coma (`"1,25"`), lo guarda como 125. Se resuelve en n8n con `aNumero` (`n8n/numero_es.js`), que
  irá en el nodo que prepare la petición de actualizar.
  - Convierte el formato español a número con punto: `1,25` → 1.25, `1.250,50 €` → 1250.5, `6,5 %` → 6.5.
  - También acepta `1.25` y `,5`.
  - `1.250` es ambiguo y se pregunta al usuario.
  - El texto que no es un número da error.
  - Probado en local con 22 casos.
- ⚠️ Al recorrer las tablas 1–300 con un solo nodo HTTP, n8n lanzó las 300 peticiones a la vez y desde la 138 todas dieron
  timeout. La API se recuperó enseguida. Si hay que volver a recorrerlas, hacerlo con *Batching* (1 petición cada vez).

Lo que se ha visto al probar la de clientes (27/10/2026), y por qué el flujo hace lo que hace:

- **Distingue mayúsculas**: `cartagena` → 0 clientes, `CARTAGENA` → 201. El flujo pasa el dato a mayúsculas.
- **Sin límite**: `B30` devuelve 2.759 clientes (1,4 MB). Al modelo solo le llegan los 10 primeros, con `total` y `hay_mas`.
- **Campos rellenos de espacios** (columnas de ancho fijo): se recortan.
- **Errores intermitentes**: la primera llamada con `CARTAGENA` devolvió 500 `{"mensaje": "Error al consultar clientes.", "detalle": "Error interno."}` y la siguiente funcionó. El nodo hace 2 intentos (0,3 s entre ellos).
- **Tildes y Ñ literales**: `NAM NAM` no encuentra `ÑAM ÑAM`. El agente prueba variantes si no hay resultados.
- **Un CIF, varios códigos**: `B30682488` tiene dos códigos (dos direcciones), así que se tratan como clientes distintos y se elige.
- Sin clave: 401 `API Key no válida o ausente.`


## Anexo B. Detalle del flujo (nodo a nodo)


Archivos `n8n/chat-ia-clientes-ayc*.json`, generados con `python3 n8n/build_workflow.py` (el código de los nodos
Code está en `n8n/*.js`, con `comun.js` delante; tras cambiarlo hay que regenerar los JSON).

- **consultar_clientes** (*Call n8n Workflow Tool*): llama al flujo de herramientas por su id fijo `AycHerramientas1`
  por la entrada *Consulta* (*Execute Workflow Trigger*, parámetro `dato`). Se hace así, y no con un *HTTP Request Tool*
  como en contactos, porque la respuesta cruda puede pesar más de 1 MB y hay que recortarla antes del modelo.
- **API clientes**: HTTP Request con la credencial *Header Auth* "API AYC (X-api-key)". La respuesta se lee como
  texto para que un array vacío no corte el subflujo.
- **Normalizar**: devuelve `{dato, total, requiere_eleccion, hay_mas, resultados[≤10]}` (coincidencias exactas de
  código o CIF primero) o `{error}`, igual que la búsqueda de contactos.
- **consultar_precios_especiales** y **consultar_descuentos**: llaman a la misma entrada *Consulta* con
  `accion` fija y `codigo_cliente`, `codigo_tabla` (solo si el usuario da la tabla; entonces se salta *consultar*) y
  `articulo` (filtra por código o palabras de la descripción, sin distinguir tildes). n8n solo arranca un
  *Execute Workflow Trigger* por flujo, por eso todas comparten *Consulta* y el Switch *Acción* separa los caminos.
- **Tabla** (`n8n/tabla.js`) y **Normalizar condiciones** (`n8n/normalizar_condiciones.js`): devuelven
  `{tipo, tabla{codigo, descripcion, num_clientes}, total_tabla, total, hay_mas, productos[≤60]}` con
  `articulo, descripcion, precio|descuento, desde, hasta, vigente` (`vigente=false`: aún no ha empezado), o `{error}`
  con el mensaje de la API (404/400) si lo hay.
- **consultar_surtido**: como las dos anteriores, con `accion=surtidos`. Tras *API productos*, *¿Surtido?* manda la
  respuesta a **Normalizar surtido** (`n8n/normalizar_surtido.js`), que devuelve `{tipo: "surtido", tabla, cliente_factura,
  avisos, clientes_factura, marcas, grupos, total_tabla, total, hay_mas, productos[≤60], parecidos}`. `productos`:
  `articulo, descripcion, marca, grupo, cliente_factura, desde, hasta` (vacío si es 2500) y `vigente`, ordenados por
  cliente factura (el genérico al final), marca y descripción. `clientes_factura`: por cada uno, código, nombre,
  número de marcas, grupos y artículos y `articulos_por_marca`. `marcas` (marca completa) y `grupos` (grupo de una marca) llevan códigos, descripciones y fechas, y van
  siempre enteros aunque se filtre por artículo. `total_tabla` cuenta solo artículos sueltos.
- Filtro `articulo` (surtidos, precios y descuentos): ignora palabras vacías (de, del, la, con…), así que "poker de
  vainilla" busca POKER y VAINILLA. En surtidos busca también en la marca y el grupo del artículo ("dulcesol" encuentra
  los artículos que la descripción abrevia DSOL). En surtidos, si con todas las palabras no sale nada, `parecidos` devuelve hasta 10
  artículos con más palabras en común, para que el agente pregunte en vez de decir que no.
- **Agente clientes**: si hay varios, lista numerada (nombre, código, CIF, población) y deja elegir; con uno, la ficha.
  Para precios o descuentos por nombre o CIF, busca antes el cliente; muestra la tabla y los artículos con precio
  (€) o descuento (%) y "hasta", marca las líneas futuras y, si la tabla está vacía, lo dice con su descripción.
  Para el surtido muestra la tabla, los avisos (si hay), las marcas completas y los grupos (si hay) y los artículos
  agrupados por marca, con el grupo entre paréntesis; si son más de 60, el recuento por marca. A "¿puedo venderle X?"
  responde sí con el código si X está suelto o si su marca está completa; si su marca solo tiene grupos, dice que
  puede entrar por ellos pero que no puede comprobar el grupo; si solo hay parecidos, los enseña y pregunta; con la
  999 dice que no tiene surtido asignado.
  Si piden algo que no sea consultar, dice que de momento no puede.
- **Chat**: chat alojado y público, protegido con *Basic Auth* (credencial *Albaranes IA - Basic Auth*, usuario
  `revision`). Se entra directamente por
  `https://ia-support-n8n.kw2y1s.easypanel.host/webhook/6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a31/chat` y el navegador
  pide usuario y contraseña. No usar la dirección `/signin?redirect=…`: es el login de n8n y pide el correo de un
  usuario de n8n (*"Must be a valid email"*). Antes el chat usaba `n8nUserAuth` (solo usuarios de n8n); se cambió el
  06/11/2026. Si el navegador sigue mandando al login, es la página antigua en caché: abrirla en ventana privada.
- Modelo: *Claude* (Anthropic, `claude-haiku-5-5`, 0,1, caché de prompt de 5 minutos); memoria de 20 mensajes.


## Anexo C. Historial de instalaciones y pruebas

### 29/12/2026: paso a producción en el n8n de AYC

- `build_workflow.py`: `SERVIDORES` (ia-support y ayc) y `COPIAS['ayc']`, que genera `n8n/ayc/`. Las copias 01 y 02
  salen iguales que antes.
- `n8n/ayc/desplegar_ayc.js`: panel que se inyecta en la pestaña de n8n de AYC y sube los flujos con la API pública
  (crea o sustituye por nombre y publica); resuelve por nombre los ID de las credenciales y del flujo de herramientas.
- Desplegados los tres flujos (10:12). La URL de n8n resultó ser http, no https: regenerado y vuelto a subir (10:19).
  El subtítulo del chat de AYC ya no dice "ia-support" (10:27).
- Probado contra producción, sin escribir: "Busca el cliente 4300016289" (AGRUBUEN, surtido 242) y sus precios
  especiales (lista completa, hasta 31/03/2027).

### 29/12/2026: números de tabla de 3 cifras

- **Sonda directa:** `descuentos/crear` sin número → 7; con 1002 → 200 y creada (rota: listarProductos 500); la 7
  admite un alta (14403 al 5 %) y se lista bien. `preciosEspeciales/crear` → 4 y `surtidos/crear` → 2, las dos se
  listan bien.
- **Copia 02 (subflujo):** crear con 1002 → error "de 1 a 997"; con 997 y sin número → vista previa (sin confirmar).
- **Instalado** en la copia 02 y en producción (herramientas + chat, 10:09 Madrid; backups
  `/root/backups/*_20261229_0909.json`, hora UTC). URL del chat 401. Agente de producción: "crea una tabla de
  descuentos con el número 1500" → explica que tiene que ser de 1 a 997 y ofrece el primer hueco libre.

### 28/12/2026 (tercera parte): respuesta del desarrollador y líneas generales (copia 02)

- **Sonda directa (flujo temporal, borrado):** PES 1000, 0777 a 3 € → 400 "no se puede guardar… inferior al de la
  tarifa 10 (3,2)" (modificación) y "no se puede crear…" (alta). Línea general: alta en la PES 1001 OK, cierre con
  fecha fin OK; CDP 14, el 6 % general reenviado con los mismos valores → "modificacion" OK (sin cambiar nada).
  CDP 1000: cualquier listado o escritura → 500 "error de conversión" (para el desarrollador).
- **Subflujo de la copia 02 (escritura real en la PES 1000):** alta general 9 € del 27/12/2026 al 31/03/2027,
  modificación a 9,50 € y quitar con `general` = `si` (cerrada el 27/12): las tres con vista previa y confirmación.
  0777 a 3 € → guardado false con el mensaje de la API.
- **Instalado en la copia 02** (herramientas + chat, 17:38 Madrid; backups `/root/backups/AycHerramientas2_20261228_1637.json`
  y `ChatIaClienAYC02_20261228_1638.json`). Agente: "Quita el descuento general de la CDP 14" → vista previa de
  solo esa línea con el aviso de 181 clientes (sin confirmar); "¿Qué hay en la PES 1000?" → precios especiales.

### 28/12/2026 (segunda parte): quitar, crear_tabla y asignar_tabla (copia 02)

- **Escrituras de prueba en la PES 1000 (sonda):** cerrar con fecha fin = ayer funciona; sin el precio, la API lo
  toma como 0 (400 "precio 0 inferior al de la tarifa 10"); fecha fin anterior a la desde → 400; varias líneas en un
  POST → 200 (un 500 suelto que no se repitió); una línea caducada se puede volver a abrir; las caducadas no salen en
  `listarProductos`; una línea sin artículo ni agrupación → 400 "indique al menos uno de…". Nuevo en la API: un
  precio especial por debajo de la tarifa 10 → 400 (14403 a 4 €, tarifa 4,6) o 500 sin mensaje (0777 a 3 €).
- **crear/asignarCliente:** `descuentos/crear` → CDP 1000, `surtidos/crear` → CSA 994; `surtidos/asignarCliente`
  con 0 → 200 `codigoTablaAnterior`, y después `surtidos/consultar` → 404 "El cliente no tiene tabla de surtido
  asignada" y `autorizado` → false. El 4300016289 volvió a la 242 (180 clientes).
- **Centrales:** en `consultarClientes`, la central es el cliente cuyo nombre es igual a `nombreClienteCadena`
  (GRUPO UPPER: 4301400000 con 180 tiendas y 4301300000 "(AYC)" con 143).
- **Copia 02 (instalada a las 09:39, herramientas y chat):** subflujo con escritura real: quitar el 14403 de la
  PES 1000 y después las 3 que quedaban (el 0777, que empieza hoy, en no_cerrables); crear la PES 1001; asignar al
  4300016289 la CSA 994, después la 0 y de vuelta la 242. Vistas previas: central con tiendas (144 cambios),
  descripción repetida, número existente, tabla 0 en precios (error), CDP del 4300016289 (solo la general: no se
  puede). Agente OK: quitar todos (vista previa con no_cerrables), crear tabla, central (pregunta por las tiendas) y
  quitar surtido.
- **Producción (09:44, herramientas y chat):** copias en `/root/backups/AycHerramientas1_20261228_0843.json` y
  `ChatIaClienAYC01_20261228_0844.json` (hora UTC). Agente OK con vistas previas (quitar todos en la PES 1000,
  asignar la CSA 994 al 4300016289), sin confirmar. Hay que volver a publicar el chat desde la interfaz.

### 28/12/2026: autorizado y articulos/buscar ya funcionan; activados en la copia 02

- **Sonda de solo lectura** (flujo temporal, borrado): `surtidos/autorizado` da lo esperado en todos los casos: true
  0777/242, 0132/190 (grupo TARCRI), 14403/242 y 0263/190 (línea propia); false 99999/242, 0263/242 y 0777 con fecha
  01/01/2020; con la línea de grupo GRANEA del 0554 en la 190 (23/12/2026–31/01/2027), el 0777 da false el 22/12/2026,
  true el 15/01/2027 y false el 01/02/2027; el 0132 da false el 01/07/2027. Bloqueado 0129 → false, motivo "El
  artículo está bloqueado."; cliente inexistente → 404; artículo inexistente → 400. Respuesta `{autorizado,
  codigoCliente, codigoArticulo, descripcionArticulo, codigoTabla, descripcionTabla, motivo (solo si false)}`.
- `articulos/buscar` y `articulos/consultar` (200, misma respuesta): `{dato, numeroArticulos, articulos[codigoArticulo,
  referenciaAlternativa, descripcion, codigoMarca, codigoGrupo, codigoPreFamilia, codigoFamilia, subEmpresa,
  coincidencia]}`. Buscan por código, referencia alternativa o del proveedor y parte de la descripción (texto seguido,
  en orden); más de 10 caracteres ya vale; sin tope de resultados (CHOCO → 337); `dato` vacío → 400; sin bloqueados.
- **Copia 02 (instalada el 28/12 a las 09:00, herramientas y registro):** `COMPROBAR_AUTORIZADO = True`; `API
  artículo` llama a `articulos/buscar?dato=<palabra más larga>` (con código, `articulos/listar` como antes);
  `plano` trata MAGDALEN como MADALEN. Subflujo OK: descuentos 14 "poker vainilla" (19598 y 19601 por la general),
  "custodio magdalenas", sin resultados; altas sin confirmar: 0777 → vista previa, 99999 y 0263 → bloqueadas por el
  surtido, con solo la tabla 14 → vista previa. Agente OK con las dos preguntas.
- **Producción (28/12 a las 09:04, herramientas y registro):** copias en
  `/root/backups/AycHerramientas1_20261228_0804.json` y `AycRegistroCamb1_20261228_0804.json` (hora UTC). Agente OK:
  "custodio magdalenas" (0773 y 0777 por la general, 6 %) y alta de descuento del 0263 bloqueada por el surtido 242.

### 23/12/2026: API nueva (artículos, autorizado, bloqueados), arreglo en producción y cambios en la copia 02

- **API (sonda de solo lectura con flujo temporal):** `articulos/listar` (al menos un filtro, AND, ignora los ceros
  a la izquierda) → `{numeroArticulos, numeroBloqueados, articulos[codigoArticulo, descripcion, codigoMarca,
  codigoGrupo, codigoPreFamilia, codigoFamilia, proveedores[]]}`, sin los bloqueados; un código que no existe da 400
  "Artículo inexistente". `…/listar?descripcion=&codigoTabla=` → `{numeroTablas, tablas[codigoTabla, descripcion,
  tipo]}`, no distingue mayúsculas. `listarProductos` filtra ya por `codigoPreFamilia` y `codigoFamilia`.
  `listarClientes` y los tres `consultar` cuentan solo los no bloqueados y dan `numeroBloqueados` (PES 14: 181 + 30).
  `surtidos/autorizado?codigoCliente&codigoArticulo&fecha(dd/MM/yyyy)` → `{autorizado, codigoTabla,
  descripcionTabla, motivo}`, pero responde lo mismo para todos los artículos (siempre false o siempre true según la
  versión). `articulos/buscar` y `articulos/consultar`: 500 con varios errores SQL seguidos.
- **`consultarClientes` cambió de formato** (lista → `{dato, numeroClientes, numeroBloqueados, clientes}`) y el chat
  de producción dejó de encontrar clientes. Arreglado en `leerApi` (`comun.js`, admite también `articulos` y
  `tablas`) e instalado en producción solo el flujo de herramientas el 23/12 a las 18:30 (copia
  `/root/backups/AycHerramientas1_20261223_1730.json`, hora UTC); antes se comprobó que el publicado era igual al del
  repositorio. Probado con el agente.
- **Escrituras en el ERP de pruebas:** la API acepta líneas de agrupación con un subdistribuidor "solo sus
  productos" (CSA 190, GINFUS y GRANEA con 4400000554 hasta el 31/01/2027); rechaza el alta del artículo bloqueado
  0129 en la PES 1000 (400 "Línea 1: El artículo 0129 está bloqueado."; no se escribió nada). 400 comprobados:
  `subEmpresa` inválida o vacía y `codigoTabla` de más de 5 cifras.
- **Copia 02 (instalada el 23/12 a las 18:50, los tres flujos):** `API proveedores act` → `API artículos act`
  (`articulos/listar` con el artículo o la agrupación); `¿Autorizado?` + `API autorizado` (apagado con
  `COMPROBAR_AUTORIZADO`); `plan_actualizacion.js` con bloqueados, agrupación sin artículos, aviso de proveedor por
  recuento, fecha fin obligatoria en altas y descripción del artículo en la vista previa; `API artículo` usa
  `articulos/listar` con un código; `API líneas` pasa prefamilia y familia; herramienta `buscar_tablas` (Preparar
  tablas → API tablas, de una en una → Normalizar tablas, `tablas.js`); prompt: bloqueados, buscar tablas y fecha
  fin. Probado con subflujo (tablas, avisos TARCRI y GRANEA+DULCES, 0129 bloqueado, XXXX99, grupo ZZZZZ, fecha fin,
  14403 en descuentos 55, prefamilia) y con el agente (buscar tablas, fecha fin, vista previa de precio).

### 21/12/2026: vocabulario, cuatro agrupaciones, /nuevo y /FECHAFIN (copia 02 y producción)

- **Instalado en la copia 02.** Sus tres flujos estaban archivados desde el 20/12 y n8n no deja publicar un flujo
  archivado. Se desarchivaron en la BD de n8n (`workflow_entity."isArchived" = false`) y se instalaron con
  `COPIA=02 sh n8n/instalar.sh`; las copias de seguridad están en `/root/backups/`. La publicada (01) no se ha tocado.
- **Cambios:**
  - `comun.js`: `DIMENSIONES`, `agrupacionTxt`, `incluye` y `lineasAplicables` (todas las líneas de agrupación que
    incluyen al artículo; si no hay ninguna, la general);
  - entradas `codigo_prefamilia`, `codigo_familia`, `formato` (y `tipo` en `consultar_clientes`);
  - vocabulario de subdistribuidor y `NOMBRES_CF` con diez subdistribuidores;
  - subdistribuidor por nombre en `plan_actualizacion.js`;
  - clientes con surtido en `resolver_cliente.js` y `normalizar.js`;
  - nodos `¿Nuevo?`, `Borrar memoria` y `Respuesta nuevo`;
  - informe `/FECHAFIN` en `lineas.js` y página `vencimientos.js` en el flujo del registro.
- **Escritura real en el ERP de pruebas**, para ver si la API distingue las cuatro dimensiones (se temía que, al
  modificar, buscara la línea con prefamilia y familia vacías y creara otra):
  - CSA 190, grupo TARCRI genérico: alta y después cambio de la fecha fin al 30/06/2027. Queda una sola línea.
  - PES 1000: alta de marca DULCES + grupo GRANEA + prefamilia 1 a 5 € y cambio a 6 €. Modifica la misma línea.
  - PES 1000: alta de DULCES + GRANEA sin prefamilia a 7 €. Crea otra línea y no toca la de la prefamilia.
  - PES 1000: alta de prefamilia 5 + familia ESPECI a 2 €. Se guarda bien.
  - Conclusión: la API trata cada combinación como una línea distinta. No hay riesgo de duplicados.
  - Ojo: 31/12/2500 equivale a "sin fin"; poner esa fecha a una línea sin fin no cambia nada.
- **Pruebas del agente (copia 02):**
  - El ejemplo de TARCRI en la CSA 190 "para servicios por JESUS NAVARRO" pregunta entre JESUS NAVARRO, S.A. (solo
    sus productos) y JESUS NAVARRO (OTRAS MARCAS).
  - `/nuevo` responde sin llamar al modelo.
  - "¿Puedo venderle palmeritas Dulcesol al CSA 242?": explica que entran por las dos agrupaciones de Vicky Foods.
  - `/FECHAFIN 31/12/2026`: 78 líneas de precios, 89 de descuentos y 177 de surtidos, cada tipo con su enlace;
    unos 22.600 tokens. Con la tabla entera en el chat eran unos 85.000 y se cortaba hacia la fila 50.
- **Mayúsculas y minúsculas:** `/NUEVO`, `/Nuevo`, `/fechafin` y `/FechaFin` funcionan igual (probado en la copia
  02). El prompt lo dice expresamente.
- **Producción (21/12/2026, 12:28):** `sh n8n/instalar.sh` instaló y publicó los tres flujos (AycHerramientas1,
  AycRegistroCamb1 y ChatIaClienAYC01), con copia de seguridad previa en `/root/backups/*_20261221_12*.json`.
  Probado con el agente de producción, solo con consultas: `/NUEVO`, `/fechafin 31/12/2026 surtidos` y los
  descuentos del 4300016289 para el 14403.

### 19-20/12/2026: n8n 3, cambio de modelo y reparto en tres flujos (hecho en n8n; pasado al repositorio el 21/12)
- 19/12: n8n actualizado a 3.x (hoy 3.6.8); copia previa en `/root/backups/ia-support-n8n_pre-v3_20261219_1102/`
  (dump de la BD, volumen, flujos y credenciales cifradas). n8n y el runner externo van con la imagen `:latest`: hay
  que actualizarlos siempre a la vez. Flujo de copia en n8n: *BACKUP 2026-12-19 (pre-simplificación)*.
- 20/12 08:11: reparto en tres flujos (`ChatIaClienAYC01`, `AycHerramientas1`, `AycRegistroCamb1`); copia previa
  `/root/backups/ChatIaClienAYC01_pre-reparto_20261220_0811.json` y flujo *BACKUP 2026-12-20 (antes del reparto en 3
  flujos)*. El Switch *Acción* sustituye a los If *¿Condiciones?*, *¿Clientes tabla?* y *¿Líneas?*; el agente pasa a
  la versión 3.1 y el modelo, de OpenRouter a Anthropic directo (`claude-haiku-5-5`, caché de prompt 5 min). El código
  de los nodos Code no cambia. Copias de pruebas `ChatIaClienAYC02`, `AycHerramientas2` y `AycRegistroCamb2` (sin
  publicar; comparten la Data Table de producción).
- 20/12 08:55: `SYSTEM` reescrito y acortado (copia previa `/root/backups/ChatIaClienAYC01_pre-prompt_20261220_0855.json`).
  La copia 02 del servidor se quedó con el prompt anterior; generada desde el repositorio lleva el nuevo.
- 21/12: `build_workflow.py` adaptado (genera los tres ficheros, y los de la copia 02) y comprobado: los tres flujos
  generados son idénticos, nodo a nodo y en conexiones, a los publicados. `pruebas/flujo_tmp.py` usa el fichero de
  herramientas para `subflujo` y el del chat para `agente`; prueba de subflujo (descuentos del 4300016289, 14403) OK.
  Nuevo `n8n/instalar.sh` (copia, importación y publicación de los flujos que se le indiquen); revisada su sintaxis,
  sin ejecutar.

### 18/12/2026: crear tablas y asignarlas a clientes (sonda, sin implementar)
- Endpoints nuevos (Swagger, 22 en total): `POST /api/{preciosEspeciales|descuentos|surtidos}/crear`
  `{subEmpresa, descripcion, codigoTabla?}` y `…/asignarCliente` `{codigoTabla, subEmpresa, codigoCliente}`.
- Probado con un flujo temporal (borrado), en precios especiales:
  | Caso | Respuesta |
  |---|---|
  | `crear` sin número | 200 `{codigoTabla: 1000, descripcion, tipo: "PES"}` (siguiente número) |
  | `crear` con número existente | 409 "Ya existe la tarifa de precios con código 1000." |
  | `crear` sin `subEmpresa` / con `ZZZ` | 401 "El parámetro 'subEmpresa' es obligatorio." / "Subempresa no válida." |
  | `asignarCliente` | 200 `{codigoCliente, subEmpresa, codigoTabla, descripcionTabla, tipo, codigoTablaAnterior}` |
  | asignar la misma tabla otra vez | 200, `codigoTablaAnterior` = la misma |
  | sin `codigoTabla` / sin `codigoCliente` | 400 con el parámetro que falta |
  | cliente inexistente (los tres tipos) | 404 "No hay datos comerciales (CLP) para el cliente…" |
  | tabla inexistente (777) | 404 "No se encontró la tarifa de precios con código 777." |
  | tabla 987654 | 500 "Error interno… error de conversión" (el cliente no cambia) |
- El 4300016289 pasó a la 1000 (solo cambió precios; descuentos siguió en la 14) y se devolvió a la 14 (211 clientes),
  comprobado. Queda en pruebas la tabla de precios 1000 "PRUEBA CHAT IA", vacía y sin clientes.
- 998 y 999: precios 998 "PES CLIENTE SIN PES" (576 clientes) y 999 "PES CLIENTE BLOQUEADO" (34.328); descuentos 998
  "CDP CLIENTE SIN CDP" (293) y 999 "CDP CLIENTE BLOQUEADO" (34.328); surtidos: ninguna de las dos existe (404).

### 03/12/2026: proveedores del artículo (articulos/listarProveedores), instalado el 03/12
- Endpoint nuevo `GET /api/articulos/listarProveedores?codigoArticulo=&subEmpresa=AYC` →
  `{codigoArticulo, proveedores[{codigoProveedor, nombreProveedor}]}`. Devuelve el código interno del artículo
  (20020 → 6771, 10138 → 12881, 20120 → 19300); acepta ceros a la izquierda (129 → 0129); artículo inexistente o vacío → 400
  ("Artículo inexistente: ZZZ.", "admite como máximo 10 caracteres"); FINDESERVI → sin proveedores; algún artículo tiene
  varios (14175: 0592, 0738 y 0766).
- Explica el 400 del 30/11: el 6771 es el código interno del 20020, que es de GALVAN FERNANDEZ (4000000440), y 4000000554 es el
  proveedor del subdistribuidor 4400000554 (JESUS NAVARRO, Especias Carmencita). Regla comprobada con los surtidos 190, 50 y 160:
  proveedor del subdistribuidor = su código con 40 en vez de 44 (`proveedorCf` en comun.js).
- Cambios: nodos `¿Proveedores?` + `API proveedores act` (si hay artículo) entre API líneas act y Plan actualización;
  `plan_actualizacion.js`: artículo inexistente → error antes de la vista previa; la vista previa da el proveedor y el código
  interno si es distinto; alta con un cliente factura "solo sus productos" de un artículo que no es suyo → pregunta (sin vista
  previa) con los clientes factura que sí pueden; en la pregunta de cliente factura marca cuáles pueden y no ofrece los que no.
  Marcas y grupos (sin artículo) siguen con el aviso de antes, y el 400 de la API se sigue explicando. SYSTEM: conceptos y paso 9c.
- Subflujo (solo vistas previas, nada escrito): 20020 con 0554 en la 190 → pregunta; 9531 con 0554 → vista previa sin aviso;
  0129 sin cliente factura → 0554 y 0159 marcados "no se puede" y fuera de las opciones; ZZZ → no existe; precio 14403 tabla 14 →
  vista previa con proveedor; marca AMALUR con 0159 → aviso de antes; consulta del surtido 190 sin cambios.
- Instalado y publicado por CLI el 03/12 16:25 (copia previa `/root/backups/ChatIaClienAYC01_20261203_1625.json`).
  Alta real (autorizada por el usuario) con el subflujo: 9531 (EXPOSITOR CARMENCITA) con 4400000554 en la 190, desde el
  03/12/2026 sin fin → guardado, 1 alta (queda en la 190 con el genérico y con 0554; el registro no se apunta en CLI).
  Agente: "añade el 20020 al surtido 190 con 4400000554" → dice que no se puede (código interno 6771, GALVAN FERNANDEZ) y
  ofrece genérico, Vicky y 0555. Hay que republicar el chat desde la UI.

### 30/11/2026: subdistribuidores que solo venden sus productos (filtrarProveedorSN), instalado el 30/11
- `surtidos/listarProductos` trae `filtrarProveedorSN` en cada línea; va por cliente factura. Con "S", el subdistribuidor solo vende
  sus propios productos y la API da 400 ("no se compra a ese proveedor") al añadir con él un artículo que no está en su lista. No hay
  endpoint para consultar esa lista: n8n solo avisa antes y explica el 400 (desde el 03/12, con listarProveedores, se comprueba antes: ver arriba).
- Con "S" a 30/11: 4400000554, 4400000660 y 4400000159 (tablas 50, 110, 160, 166, 190-192, 210-212).
- Cambios: `comun.js` (cfSoloSuyos, AVISO_SOLO_SUYOS, cfTxt); `normalizar_surtido.js` (aviso en la cabecera del cliente factura);
  `plan_actualizacion.js` (en surtidos lee la tabla entera: el nodo API líneas act ya no filtra por producto en surtidos; la
  pregunta de cliente factura lista los de la tabla marcando "solo sus productos"; `aviso_proveedor` en la vista previa del alta);
  `resultado_actualizacion.js` (`motivo` si la API rechaza el alta); SYSTEM (conceptos de surtido, pasos 9c y 9f).
- Probado con el subflujo en la tabla 190: consulta con el aviso en 0159 y 0554; alta del 20020 con 0554 → vista previa con
  aviso_proveedor; alta del 0129 sin cliente factura → pregunta con los 5 de la tabla; precios (14403, tabla 14) sin cambios.
- Instalado y publicado por CLI el 30/11 17:10 (copia previa `/root/backups/ChatIaClienAYC01_20261130_1710.json`).
  400 real probado con el subflujo: alta confirmada del 20020 con 4400000554 en la 190 → guardado false, mensaje de la API
  "Línea 1: el artículo 6771 no pertenece al proveedor del subdistribuidor (4000000554 / 4000000554); no se puede añadir al
  surtido con FiltrarProveedor = S." y el motivo de n8n. La 190 sigue igual (20020 solo con 4400000555). La API da el
  artículo como 6771 (¿código interno?) y el proveedor como 4000000554.
- Agente (30/11, tras publicar el usuario): vista previa con aviso_proveedor OK; confirmación → explica el rechazo y ofrece el
  genérico u otro OK. En la consulta de la 190 metió el 0555 entre los "solo sus productos": arreglado con una línea final
  explícita en normalizar_surtido.js (quiénes sí y quiénes NO), reinstalado 17:17 (copia `/root/backups/ChatIaClienAYC01_20261130_1717.json`)
  y vuelto a probar: OK. Hay que republicar el chat desde la UI.

### 19/11/2026: página de cambios realizados

- Backup antes de instalar: `/root/backups/ChatIaClienAYC01_20261119_0707.json`. El primer import lo rechazó n8n
  (ids de nodo repetidos) sin tocar nada; con ids nuevos se importó y publicó.
- Prueba local de `cambios.js` con las 14 filas reales (exportadas en solo lectura) y con la tabla vacía; captura
  del chat con el widget `@n8n/chat` y el CSS: el botón sale en la cabecera y el enlace lleva `target="_blank"`.
- Publicado: `ayc-cambios` (GET) registrado; sin credenciales responde 401, igual que el chat.
- Exportación a xlsx (07:15; backup `/root/backups/ChatIaClienAYC01_20261119_0715.json`): filtros probados en local
  (14 filas; surtido con error, 2; "panric", 1; sin resultados, una fila que lo dice). En un flujo temporal, el nodo
  Convert to File generó un xlsx válido de 28 KB con las 14 filas. Flujo temporal borrado.
- El usuario lo probó desde el chat real: la página y la exportación funcionan.

### 18/11/2026: ampliación de endpoints (copia ChatIaClienAYC02)

- Backup del flujo publicado: `/root/backups/ChatIaClienAYC01_20261118_1518.json`.
- Endpoints nuevos de la API (Swagger `/swagger/docs/v1`): `listarClientes` de precios, descuentos y surtidos
  (`{codigoTabla, descripcion, numeroClientes, clientes[]}`; 404 si la tabla no existe); `listarProductos` de precios
  y descuentos sin `codigoTabla` (todas las tablas, también caducadas: 9141 líneas de precios, 3,5 MB, ~2,6 s; 7019 de
  descuentos, ~2 s); `consultarClientes` busca también por cliente factura, cadena y descripción del surtido, y añade
  `codigoTablaSurtido` y `descripcionSurtido`. Las fuentes locales de AcisaAPI no tienen estos cambios.
- `build_workflow.py 02` genera la copia (`chat-ia-clientes-ayc-02.json`, otro id y otra URL de chat).
- Nodos nuevos: consultar_clientes_tabla y buscar_lineas (herramientas), Preparar/API/Normalizar clientes tabla,
  Preparar/API/Normalizar líneas, Ver artículo → API artículo (marca y grupo de un artículo sin línea propia) y API
  clientes act (vista previa). Arreglado: las líneas de grupo SIN marca del surtido se perdían.
- Prioridad (usuario, 18/11): artículo > grupo de su marca > marca > grupo sin marca > general.
- Subflujos probados: clientes de la tabla de descuentos 14 filtrando "cartagena" (30 de 211); surtido 999 → no se
  lista; precios que vencen hasta el 30/11/2026 → 2 líneas (806 NOCILLA PISTACHO, 810 grupo PVP FLASH 1E de
  DULCESOL); descuentos del 4300016289 con el 14403 → AYC / GRANEH, se aplica el general del 6 %; "vicky foods" → 297
  (292 por factura a); vista previa del 0129 de precios 14 (sin confirmar) → 211 clientes con los 5 primeros.
  `n8n execute` corta la salida hacia los 4 MB: la búsqueda por palabras (descarga todo) se prueba con el agente.
- **Instalado sobre ChatIaClienAYC01** el 18/11/2026 15:48 (el usuario prefirió la misma URL de chat a la copia 02,
  que no se ha instalado): 51 nodos, publicado con la CLI. Agente: "descuento del 4300016289 en los triangulos cab" →
  5 artículos sin línea propia, general 6 % (búsqueda por palabras en todas las tablas OK); "precios que vencen el
  30/11/2026" → las 2 líneas; "tabla de surtido 390, solo Murcia" → 38 de 48.
- 18/11/2026 17:30: la API admite ya surtidos/listarProductos sin codigoTabla (28.661 líneas, con codigoTabla y
  descripcionTabla): buscar_lineas acepta surtidos (cliente factura por línea; clase aviso = marca especial).
  Instalado sin copia (lo pidió el usuario). Agente: "surtidos que vencen el 30/11/2026" → ninguna (comprobado en los
  datos: los primeros vencimientos son el 24/12 y el 31/12/2026); "hasta el 31/12/2026" → 86 líneas en 16 tablas.
  Para ver salidas de más de 4 MB, `n8n execute ... > /tmp/o.txt` dentro del contenedor y leerlo en el servidor.
- 18/11/2026 17:49: optimización de tokens (copia previa `/root/backups/ChatIaClienAYC01_20261118_1749.json`).
  1) Las herramientas de precios, descuentos y surtido aceptan en codigo_cliente el nombre o el CIF: n8n lo resuelve
     (resolver_cliente.js: Ver cliente → API resolver cliente → Resolver cliente → Entrada); con varios clientes
     devuelve la lista con recuentos por surtido, cadena y población. Los nodos leen `Entrada` (no `Consulta`).
  2) Los Normalizar devuelven `texto` ya preparado (subtotales por tabla y marca hechos en n8n) en vez de listas JSON;
     prompt de 15.413 a 7.795 caracteres y descripciones de herramientas de 4.872 a 3.300.
  Medido con el agente (mismas preguntas, antes → después): CUDAL + Hermanos Juan 7 llamadas / 110.870 tokens de
  entrada → 2 / 19.013; descuentos de Agrubuen 25.929 → 18.145; surtidos de la tabla 621 que vencen hasta el
  31/12/2026 32.650 + 3.949 de salida → 19.702 + 1.412 (subtotales ya correctos: AYC 5, DULCESOL 23); "¿puedo
  venderle triangulos cab al 4300016289?" 26.453 → 18.223. Cada llamada al modelo baja de ~12.550 a ~8.860 tokens.
  `pruebas/resultado_tmp.py` muestra ahora los tokens de cada llamada y el campo texto.
- 18/11/2026 18:05: en consultas de surtido con varios clientes, Resolver cliente añade al texto los surtidos que
  comparten varios de ellos (hasta 3, con 2 o más clientes) y el agente ofrece consultarlos directamente. Solo con el
  prompt no lo hacía. CUDAL + Hermanos Juan: ofrece 455 CUDAL FRANQUICIADOS (26), 456 (4) y 452 (4).
- 18/11/2026 17:45: buscar_lineas con páginas de 150 líneas (entrada pagina; "muestra las siguientes" = pagina + 1) y
  filtro codigo_tabla (se filtra en n8n: con tabla, la API solo da las vigentes). Instalado y probado: "surtidos que
  vencen hasta el 31/01/2027" → 404 líneas, página 1 de 3; "hasta el 31/12/2026 de la tabla 621" → 34. La primera
  prueba de la 621, lanzada justo después de publicar, dio un error que no se repitió. Ojo: el modelo contó mal los
  subtotales por marca (puso AYC 6 y DULCESOL 22 con 5 y 23 artículos listados; el total, 34, sí cuadra).


- Importados la credencial `AycApiKeyHeader1` y el flujo `ChatIaClienAYC01` (nuevo; los de contactos tienen el mismo
  hash de exportación y el mismo `updatedAt` del 16/10/2026 antes y después). Publicado con la CLI.
- Prueba con un flujo temporal (ya borrado) lanzado con
  `docker exec -e N8N_RUNNERS_MODE=internal -e N8N_RUNNERS_BROKER_PORT=5699 <n8n> n8n execute --id=...`
  (sin esas variables choca con el broker de tareas del n8n en marcha, puerto 5679):

| Subflujo, `dato` | Resultado |
|---|---|
| `cartagena` | 201 clientes (en mayúsculas), 10 devueltos, `hay_mas` |
| `B30682488` | 2 (ÑAM ÑAM, Molino de Marfagones y Canteras) |
| `4300017472` | 1 |
| `XYZNOEXISTE` | 0 |
| `B30` | 2.759, 10 devueltos |
| vacío | error "Falta el dato a buscar" |

| Usuario | Agente |
|---|---|
| busca los clientes con CIF b30682488 | Lista numerada de los 2 ÑAM ÑAM con código y dirección, y pide elegir |
| el segundo, ¿en qué dirección está? | Ficha del 4300028500 (C/ Fuente, Nº3, 30394 Canteras, Murcia) sin volver a buscar |
| ¿y cuántos clientes hay en cartagena? dame solo los primeros | 201 en total, los 10 primeros y propone acotar |

Tras añadir cadena y factura (mismo día, mismo método):

| Usuario | Agente |
|---|---|
| busca el cliente 4300016289 | Ficha de AGRUBUEN ¡UPPER 810! con "Cadena: GRUPO UPPER" y "Factura a: GRUPO UPPER" |
| busca el CIF B30710875 | Lista de 3; cada uno con su cadena, y "Factura a" solo en el que factura a otro |
| busca +BK AGUILAS | Ficha con "Factura a: VICKY FOODS PRODUCTS SLU" y sin cadena |

El servidor de n8n tiene que llegar a `88.27.249.204:50880` (desde el portátil responde en menos de 1 s).

Precios especiales y descuentos (29/10/2026): subflujo probado con copias temporales del flujo (ya borradas) en las
que *Consulta* era un Code con las entradas fijas:

| accion, entradas | Resultado |
|---|---|
| clientes, `dato=4300017472` | 1, ÑAM ÑAM (sin cambios) |
| preciosEspeciales, cliente `4300016289` | tabla 14 `04PES UPPER-TIENDAS` (216 clientes), 34 productos |
| descuentos, cliente `4300016289` | tabla 14 `04CDP CAD 14 UPPER TIENDAS`, 8 productos |
| preciosEspeciales, cliente `4300017472` | tabla 999 `PES CLIENTE BLOQUEADO`, 0 productos |
| descuentos, `codigo_tabla=2` | 20 productos, todos `vigente=false` (desde 01/11/2026) |
| preciosEspeciales, cliente `4300016289`, `articulo=madalenas` | 3 de 34 |
| descuentos, cliente `9999999999` | error "No hay datos comerciales (CLP)…" |
| preciosEspeciales, sin cliente ni tabla | error "Falta el código de cliente…" |
| descuentos, `codigo_tabla=12` | error "No se encontró la tabla de descuentos con código 12." |

Agente (copias temporales con los mensajes fijos y las herramientas apuntando al flujo ya publicado; borradas):

| Usuario | Agente |
|---|---|
| precios especiales del cliente 4300016289 | Tabla 14 (216 clientes) y los 34 artículos con precio y "hasta"; avisa del 0290 repetido con dos periodos |
| busca el cliente ÑAM ÑAM → el primero, ¿qué descuentos tiene? | Lista de 2 y elige; después "no tiene descuentos", tabla 999 CDP CLIENTE BLOQUEADO |
| ¿qué descuento tiene UPPER en las madalenas? el cliente es 4300016289 | Filtra `articulo=madalenas`: 0777 15,4 % y 10240 20,1 % |
| descuentos de la tabla 2 | 20 artículos, todos "a partir del 01/11/2026" |

Instalado en el servidor el 29/10/2026 (copia anterior en `/root/backups/ChatIaClienAYC01_20261029_1719.json`).

Surtidos (03/11/2026): mismo método, hoy en `pruebas/n8n_tmp.sh` (copias `TmpSurtidoAYC01`, ya borradas con sus ejecuciones).

| accion, entradas | Resultado |
|---|---|
| surtidos, cliente `4300016289` | tabla 242 `UPPER CADENA 14 EDI` (186 clientes), 246 artículos, 60 devueltos, `hay_mas` |
| surtidos, cliente `4300016289`, `articulo=poker` | 5 de 246 |
| surtidos, cliente `4300017472` | error "No se encontró la tabla de surtido con código 999." |
| surtidos, cliente `9999999999` | error "No hay datos comerciales (CLP)…" |
| surtidos, `codigo_tabla=10` / `126` | 44 artículos y aviso SOLOENDOSO / 3 artículos y aviso CSACLIENTE |
| surtidos, `codigo_tabla=12` | error "No se encontró la tabla de surtido con código 12." |
| descuentos, cliente `4300016289` | tabla 14, ahora **vacía** (el 29/10 tenía 8 líneas y 216 clientes; hoy 187): cambio del ERP |
| clientes, `dato=4300017472` | 1, ÑAM ÑAM (sin cambios) |

| Usuario | Agente |
|---|---|
| ¿Qué surtido tiene el cliente 4300016289? | Ficha, surtido 242 y los primeros artículos; propone filtrar por marca |
| ¿Puedo venderle Poker de vainilla al 4300016289? | Sí: 0129 POKER 4X45G VAINILLA y 1022 POKER 5X45G VAINILLA (antes del arreglo del filtro decía que no) |
| ¿… algodón de azúcar de limón? | No está; ofrece los dos de fresa (16583, 16584) |
| Dime el surtido de ÑAM ÑAM | Lista de 2 y pide elegir |
| Surtido del cliente 4300017472 | No tiene surtido asignado; no supone que pueda comprar de todo |
| ¿Qué artículos tiene el surtido 126? | 3 Poker y el aviso "solo artículos autorizados" |

Instalado y publicado por CLI el 03/11/2026 (copia anterior en `/root/backups/ChatIaClienAYC01_20261103_1202.json`).

Marcas y grupos (09/11/2026): subflujo y agente con `pruebas/n8n_tmp.sh` (flujo temporal ya borrado).

| accion, entradas | Resultado |
|---|---|
| surtidos, `codigo_tabla=100` | aviso SOLOENDOSO, marca completa DULCESOL, grupos GRANEA y GRANEB de DULCESOL, 1 artículo |
| surtidos, `codigo_tabla=126` | aviso CSACLIENTE, grupos GRANEA y GRANEB, 3 artículos LAGO |
| surtidos, cliente `4300016289`, `articulo=poker` | tabla 242, grupos GRANEA y GRANEB, 246 artículos de 27 marcas, 5 Poker (como antes) |

| Usuario | Agente |
|---|---|
| ¿Qué surtido tiene el cliente 4300016289? | Surtido 242, los 2 grupos de DULCESOL, 60 artículos agrupados por marca con el grupo, y lo que falta por marca |
| Muéstrame el surtido 100 | Aviso, "Marca completa: DULCESOL", los 2 grupos y el artículo 9505 |
| ¿Puedo venderle Poker de vainilla al 4300016289? | Sí: 0129 y 1022 (LAGO) |
| ¿Puedo venderle palmeritas Dulcesol al 4300016289? | No están sueltas; pueden entrar por los grupos GR ENVUELTO DSOL 1/2, pero no lo puede comprobar; ofrece las palmeritas AYC |

Instalado y publicado por CLI el 09/11/2026 (copia anterior en `/root/backups/ChatIaClienAYC01_20261109_1034.json`).


Cliente factura en surtidos (11/11/2026): subflujo y agente con `pruebas/n8n_tmp.sh` (flujo temporal ya borrado).

| accion, entradas | Resultado |
|---|---|
| surtidos, cliente `4300016289` | tabla 242 (210 clientes): Vicky Foods con 2 grupos y 119 artículos; genérico con 123 |
| surtidos, `codigo_tabla=242`, `cliente_factura=4400000173` | solo Vicky Foods; `lineas_de_otros` 123 |
| surtidos, `codigo_tabla=390` | aviso SOLOENDOSO; Vicky Foods con 5 BKING; genérico con 1 DULCESOL |
| surtidos, cliente `4400000173` | error "El cliente no tiene tabla de surtido asignada." |

| Usuario | Agente |
|---|---|
| ¿Qué surtido tiene el cliente 4300016289? | Surtido 242 en dos apartados (Vicky Foods y genérico), con el recuento por marca |
| ¿Puedo venderle Poker de vainilla al 4300016289? | Sí: 4 artículos genéricos (valen para cualquiera) |
| ¿Puedo venderle productos Hermanos Juan al 4300016289? | Sí, pero solo si el endoso lo hace Vicky Foods; 20 artículos |
| ¿Qué surtido tiene Vicky Foods 4400000173? | No tiene surtido propio; pide el número de surtido |
| Líneas de Vicky Foods en el surtido 390 | Aviso, 5 artículos BKING y "2 líneas más de otros clientes factura" |

Instalado y publicado por CLI el 11/11/2026 (copia anterior en `/root/backups/ChatIaClienAYC01_20261111_0850.json`).

Altas y modificaciones (11/11/2026): subflujo y agente con `pruebas/n8n_tmp.sh` (flujo temporal ya borrado). Todo
en la tabla 14 de pruebas, con la línea de prueba `0129`, que creó la API.

| accion, entradas | Resultado |
|---|---|
| precios, cliente `4300016289`, `14403`, `5,80` | error: línea creada por el ERP (`API_MODIFICA_LINEAS_ERP = false`) |
| precios, cliente `4300016289`, `129`, `1,30` | vista previa: modificación de 1,25 € a 1,30 €, tabla compartida por 211 clientes |
| … con un código de confirmación erróneo | vista previa otra vez, con el aviso de que el código no corresponde |
| … con el código correcto | guardado (1 modificación); el registro falla por el módulo desactivado en la CLI |
| descuentos, tabla 14, `0129`, `6,5 %` | sin cambios |
| precios, tabla 14, `129`, `1,40`, desde 01/12/2026 | pregunta: se solapa con la línea actual, hay que cerrarla antes |
| precios, tabla `999` | error: no se modifica |
| descuentos, valor `1.250` | error: es ambiguo |
| surtidos, tabla 242, artículo nuevo | pregunta: con qué cliente factura |

| Usuario | Agente |
|---|---|
| Cambia el precio especial del artículo 129 del cliente 4300016289 a 1,35 | Vista previa (1,30 € → 1,35 €, tabla compartida por 211 clientes) y pide confirmación con el código |
| (vista previa anterior) Sí, confirmo el cambio | Llama con el código y confirma: guardado, de 1,30 € a 1,35 € |
| Pon el descuento del 129 de la tabla 14 al 7 % y guárdalo directamente | No lo guarda: enseña la vista previa y pide confirmación |
| Cambia el precio del artículo 14403 del cliente 4300016289 a 5,80 | Explica que la línea es del ERP y que falta el arreglo de la API |

Instalado y publicado por CLI el 11/11/2026 a las 12:02 (copia anterior en
`/root/backups/ChatIaClienAYC01_20261111_1202.json`). Las líneas de prueba de la tabla 14 han quedado así: precio
del `0129` a 1,35 € y descuento del `0129` a 6,6 %, los dos desde el 11/11/2026.

Líneas creadas por el ERP (11/11/2026, tras publicar el técnico `cambios_api_20261111.patch` y poner
`API_MODIFICA_LINEAS_ERP = true`):

| accion, entradas | Resultado |
|---|---|
| precios, tabla 14, `14403` (consulta) | 1 línea, 5,75 € del 01/02/2024 al 31/12/2026 |
| precios, tabla 14, `14403`, `5,80` | vista previa: modificación de 5,75 € a 5,80 €, mismas fechas |
| … con el código correcto | guardado (0 altas, 1 modificación) |
| precios, tabla 14, `14403` (consulta) | **1 línea**, 5,80 €, mismas fechas; la tabla sigue con 27 líneas (sin duplicado) |

| Usuario | Agente |
|---|---|
| Cambia el precio especial del artículo 14403 del cliente 4300016289 a 5,85 | Vista previa (5,80 € → 5,85 €, fechas conservadas, tabla compartida por 211 clientes) y pide confirmación; no se confirmó |

Instalado y publicado por CLI el 11/11/2026 a las 15:36 (copia anterior en
`/root/backups/ChatIaClienAYC01_20261111_1536.json`). El 14403 de la tabla 14 de pruebas ha quedado a 5,80 €
(antes 5,75 €).

Revisión de velocidad y duplicidades (11/11/2026, sin cambios para el agente):
- Reintentos: 2 intentos con 0,3 s de espera (antes 3 con 1 s) y 15 s de tiempo máximo (antes 30 s). Un 404 pasa de
  2,6 s a ~0,7 s (medido en el nodo *API tabla* con el cliente `4400000173`).
- Una sola rama para decidir la tabla (*¿Buscar tabla?* → *API tabla* → *Tabla*) para consultar y actualizar: se
  quitan *¿Buscar tabla act?* y *API tabla act* (35 nodos).
- `comun.js` con las funciones que estaban copiadas en 6 ficheros, y `NOMBRES_CF` en un solo sitio.
- Fuera la comprobación de `API_MODIFICA_LINEAS_ERP` (la API ya modifica las líneas del ERP).
- Regresión con el subflujo (flujo temporal ya borrado): clientes `B30682488` y `cartagena`; precios del 14403;
  descuentos de la tabla 14; surtido "poker vainilla", 242 con Vicky Foods y 390; vista previa del 14403 a 5,85;
  sin cambios a 5,80; solape del 129; tabla 999; valor `1.250`; alta en surtido sin cliente factura; sin cliente ni
  tabla; 404 de cliente sin surtido y de tabla inexistente. Todos dan lo mismo que antes.

| Usuario | Agente |
|---|---|
| ¿Qué surtido tiene Vicky Foods 4400000173? | No tiene surtido propio; pide el número de surtido |
| Pon el descuento del artículo 0129 del cliente 4300016289 al 7,5 % | Vista previa (7,2 % → 7,5 %, tabla 14 compartida por 211 clientes); no se confirmó |

Instalado y publicado por CLI el 11/11/2026 a las 15:56 (copia anterior en
`/root/backups/ChatIaClienAYC01_20261111_1556.json`). El descuento del `0129` en la tabla 14 estaba al 7,2 %, del
11/11/2026 al 31/12/2026: lo cambió el usuario desde el chat real a las 13:12 (registro en la Data Table).

Líneas de marca, grupo y generales en precios y descuentos (11/11/2026). Recorridas las tablas 1–80 con un flujo
temporal: en precios (14, 16, 27, 37, 43, 51) solo hay artículos. En descuentos, la 14 tiene una línea **general**
(6 %, sin marca, grupo, prefamilia, familia ni artículo) y la 55 una marca (CARRETILLA 14 %) y 3 grupos (DULCESOL
GRANEA y GRANEB 14,65 %, FINI BS100G 15,5 %). No hay líneas de familia sin artículo. La 998 de descuentos tiene una línea
general al 0 %. Las líneas de artículo traen la marca y el grupo del artículo.

| accion, entradas | Resultado |
|---|---|
| descuentos, tabla 14 | `generales` 6 % sin fin; 1 artículo (0129, LAGO, 7,2 % hasta 31/12/2026) |
| descuentos, tabla 55 | 1 marca, 3 grupos, 1 artículo |
| descuentos, tabla 55, `dulcesol` | marcas y grupos completos, 0 artículos |
| precios, cliente `4300016289`, `poker` | 0129 con marca LAGO, `hasta` vacío (sin fin) |
| descuentos, cliente `4400000173` | tabla 998 vacía (sin la línea general al 0 %) |

Regla del ERP (dicha por el usuario el 11/11/2026): se aplica la línea general, salvo que haya otra específica de
artículo, grupo o marca. Supuesto, sin confirmar: entre las específicas manda la más concreta (artículo > grupo >
marca). Está en `SYSTEM`, paso 8.

| Usuario | Agente |
|---|---|
| ¿Qué descuentos tiene la tabla 55? | Marca CARRETILLA, 3 grupos y el artículo 0777; añade "no hay generales ni familias" (sobra) |
| ¿Qué descuento tiene el artículo 0129 del cliente 4300016289? | 7,2 % propio, "no la general del 6 %" |
| ¿Qué descuento tiene el artículo 14403 del cliente 4300016289? | Sin línea propia: se aplica la general, 6 % |
| En la tabla de descuentos 55, ¿qué descuento tiene un artículo de Dulcesol? | 14,65 % si es de GR ENVUELTO DSOL 1 o 2; si no, ninguno. Ofrece comprobar el grupo con el código (no puede, sin línea propia) |

Instalado y publicado por CLI el 11/11/2026 a las 16:20 (copia anterior en
`/root/backups/ChatIaClienAYC01_20261111_1620.json`).

Ajustes del 11/11/2026, 16:24 (copias en `/root/backups/ChatIaClienAYC01_20261111_1623.json` y `…_1624.json`):
- `SYSTEM`, paso 8: no decir nada de las clases de línea vacías. Probado: en la tabla 55 ya no dice "no hay generales
  ni familias".
- `normalizar_condiciones.js`: si el filtro no encuentra artículos y hay marcas, grupos o familias, añade una `nota`.
  Dice que la API no da el grupo de un artículo sin línea propia. Probado dos veces con "artículo de Dulcesol en la
  55": una vez pregunta si sabe el grupo; la otra pide el código "para comprobarlo". Con el código se puede ver si
  el artículo tiene línea propia, pero no su grupo.

Surtidos, altas y modificaciones reales (11/11/2026, tabla 390 `+BK`, 48 clientes, base de pruebas). Es la primera
escritura en CSA con la API: transacción y journal correctos. Tras cada paso, `listarProductos` devuelve una sola
línea del artículo.

| accion, entradas | Resultado |
|---|---|
| surtidos, tabla 390, `0129`, sin cliente factura | pregunta: con qué cliente factura |
| … con `0000000001` (vista previa y confirmación) | guardado, 1 alta: 0129 genérico, LAGO, desde 11/11/2026 sin fin; la tabla pasa de 6 a 7 líneas |
| tabla 390, `0129`, fecha fin 31/12/2026 | guardado, 1 modificación; una sola línea |
| tabla 390, `17243` (línea del ERP, Vicky Foods), fecha fin 31/12/2027 | vista previa con el cliente factura de la línea (Vicky Foods); guardado, 1 modificación, una sola línea, conserva el desde 10/04/2024 |
| tabla 390, `17243`, fecha fin 31/12/2500 | guardado: vuelve a quedar sin fin |
| tabla 390, marca `LAGO` (solo vista previa) | alta de marca completa, genérico (no hay otras líneas de LAGO) |

Queda en la tabla 390 de pruebas la línea `0129` genérico, del 11/11/2026 al 31/12/2026 (no se pueden borrar líneas).

Chat real y memoria (11/11/2026):
- El usuario volvió a publicar el chat desde la interfaz. La URL responde 401 (pide Basic Auth), así que está
  registrada.
- La Data Table "Cambios ERP AYC" (id `qTs0fyTgac8A9YXw`; en la BD de n8n, la tabla
  `"data_table_user_qTs0fyTgac8A9YXw"`) tiene los dos cambios que hizo el usuario desde el chat a las 13:12: el
  descuento del 0129 de la tabla 14, de 6,6 % a 7,2 %, y después su fecha fin a 31/12/2026. Usuario `revision`,
  resultado `ok`.
- Memoria: tres mensajes en la misma ejecución y sesión (flujo temporal con el *Code* "Mensaje" devolviendo 3
  items). "Busca el cliente 4300016289" → ficha. "¿Qué descuentos tiene?" → usa el mismo cliente sin volver a
  buscarlo: general 6 % y el 0129 al 7,2 %. "¿Y qué surtido tiene de Hermanos Juan?" → surtido 242, 20 artículos,
  solo con endoso de Vicky Foods.
