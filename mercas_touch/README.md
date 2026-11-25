# Mostrador táctil de Mercas (`mercas_touch`)

Pantalla de mostrador para mercados mayoristas de fruta, pensada para tablet o pantalla táctil. Reúne en una aplicación las tareas del puesto, cada una con su tecla de función:

- **F1 · Venta:** presupuestos en borrador que se van completando (cliente, producto, lote, kg, cajas y precio) y se venden y entregan en un paso.
- **F2 · Compra:** compras en borrador que se van completando y se compran y reciben en un paso, con lote nuevo (o el que se indique), origen y facturación firme.
- **F3 · Cajas:** cajas que devuelve un cliente (su importe, como saldo para próximas facturas o pagado en el momento), o que devolvemos a un proveedor.
- **F4 · Lotes:** stock de cada lote (recibido, vendido, desechado, en almacén), desechos y liquidación al proveedor.
- **F5 · Cobros:** cobra las facturas pendientes de un cliente, aplicando si se quiere su saldo a favor.
- **F6 · Etiqueta dañada:** reimprime etiquetas de un lote, escaneando la etiqueta o escribiendo su lote.

La aplicación se llama *Mostrador* y aparece en la pantalla de inicio de Odoo. Su dirección es `/odoo/mercas-touch`.

Depende de `mercas_base` (y con él de los módulos de lotes de OCA), de `barcodes` y de `l10n_es_deca_oca` (documento de control del transporte, que necesita `pypdf`). Funciona en Odoo 20 Community y Enterprise.

## Criterio

Sigue el mismo criterio que *Despiece cárnico* (`meat_cutting`) y *Ruta de venta* (`sale_route_offline`):

- **Tarjetas grandes y teclado numérico en pantalla**, sin formularios ni listas del backend.
- **Cajas y total sobre fondo gris** en el ticket (todas las resoluciones), para distinguirlos de las líneas y de los botones.
- **Calculadora en el teclado numérico.** Columna de operadores (÷ × − +) y tecla `=`: el campo muestra la operación (`12,5×3`) y se calcula con `=` o al confirmar, multiplicación y división primero. En los campos de cajas los operadores se desactivan y en el teclado de palets no aparecen. En los campos decimales (cantidad y precio de la línea, precio del cambio rápido, altura del palet, cantidad a desechar e importe a cobrar) también se puede escribir la operación con el teclado del dispositivo (`50*2-3`, `12,5x3`): se sustituye por su resultado al pulsar Intro o salir del campo. Se admite además el `=` de Odoo (`=(2+3)^2`).
- **Teclado numérico en pantalla según el usuario.** En *Mi perfil → Preferencias* (y en la ficha del usuario), **Teclado numérico del Mostrador**: *Automático* (por defecto) lo muestra en una pantalla táctil (el puntero principal es un dedo, `pointer: coarse`) y lo oculta con ratón y teclado; *Mostrar* y *Ocultar* lo fuerzan. No se mira el sistema operativo: un PC con pantalla táctil lo muestra y un iPad también. Sin él, todo se escribe con el teclado del equipo, también el precio del *Cambio rápido de precios* y las *Cajas a mover* entre palets, y las operaciones (`12,5*3`) se calculan con Intro. En el móvil no sale nunca (ver *Resolución especial para móvil*). Sin él, en la venta y la compra el ticket ocupa la mitad de la pantalla (en lugar de un ancho fijo) y sus líneas son más compactas: producto, lote, cantidad y cajas en una fila, y precio e importe uno al lado del otro, así que caben más líneas; por debajo de 992 px el ticket sigue debajo de los productos. Con el teclado en pantalla no cambia nada.
- **Intro pasa al campo siguiente en la línea.** En la línea de venta o compra, Intro calcula la operación escrita (si la hay) y pasa al siguiente campo: bruto (en lo que se pesa) → neto → precio → cajas → tipo de caja (si hay cajas; Intro elige la primera caja de lo escrito, o deja la que había) y, en la compra, → lote → precio de venta. En el último añade la línea, como *Añadir*; **Mayús+Intro** vuelve al anterior. Así una línea se mete entera con el teclado (o con una báscula que termine en Intro). En los campos sueltos (cantidad a desechar, precio del lote, importe a cobrar, altura del palet) Intro solo calcula la operación: no confirma, para que un toque de más no deseche ni cobre.
- **Coma decimal en el teclado numérico del teclado físico.** En España la tecla del punto del bloque numérico escribe la coma decimal en esos campos decimales (y en el precio de venta del lote). En los campos de texto (búsquedas, nombre del lote) sigue escribiendo un punto, y si el teclado ya da una coma no se toca.
- **Se guarda mientras se trabaja.** La venta y la compra en curso se guardan como borrador (presupuesto o petición de presupuesto) con cada cambio, en segundo plano. Se puede dejar una a medias, pasar a otra y retomarla después, en el mismo puesto, en otro o desde el backend, sin perder nada.
- **Una llamada por operación.** Cada botón final (*Vender y entregar*, *Comprar y recibir*, *Recibir y abonar*, *Cobrar*…) es un único método del servidor que valida lo que recibe y ejecuta el flujo de `mercas_base`. La pantalla no depende de onchanges ni manipula el DOM del backend.
- **Sin duplicados.** Cada operación lleva un identificador (`mercas_touch_uuid`). Si se pulsa dos veces o se reintenta tras un corte, el servidor devuelve el documento ya creado.
- **Solo con conexión.** El stock de los lotes tiene que ser el real en ese momento. Cuando otro puesto vende o desecha, la pantalla recibe un aviso por el bus y actualiza los lotes que muestra.

## Uso

### Inicio

Un botón por modo, con su tecla de función. Arriba, la **cuadrícula de puntos** vuelve a Odoo y el botón de descarga **instala Odoo como aplicación** en la tablet (se abre en esta pantalla con una pulsación larga sobre el icono).

Dentro de cada modo, la flecha (o **Esc**) vuelve atrás, y los botones F1-F6 de la cabecera cambian de modo. Las teclas F1-F6 tienen prioridad sobre las de `mercas_keys` mientras la pantalla está abierta, y sobre las del navegador: F5 abre *Cobros* y no recarga la página (también Ctrl+F5 y Mayús+F5; para recargar, el botón del navegador). Solo cuando el foco está en la página: si está en la barra de direcciones, la tecla es del navegador.

### F1 · Venta

1. **Presupuesto.** Al entrar se ven todos los presupuestos en borrador, el último modificado primero, con su cliente, líneas, importe y comercial, y un buscador. Se toca uno para seguir con él, o **Nuevo presupuesto**.
2. **Cliente** (en un presupuesto nuevo). Se busca por nombre, referencia, NIF o teléfono. La cabecera muestra su deuda (vencida en rojo), si supera el riesgo y las cajas que tiene nuestras. Si supera su crédito, el ticket lo avisa con el crédito usado y el concedido, por ejemplo «(50,00 € / 30,00 €)»; si el riesgo se supera por otro límite y el cliente no tiene límite de crédito, el aviso sale sin importes. El presupuesto se crea al añadir la primera línea.
3. **Producto.** En tarjetas por categoría, o buscando. Solo los productos de las categorías marcadas como *Mercancía de mercado* (ver `mercas_base`), igual en compras. En venta, los productos con lote solo aparecen si tienen algún **lote para vender** (con stock disponible, sin completar y sin facturar al proveedor), así que no se elige un producto que luego no tiene lote; la lista se actualiza al entrar en Venta y cuando otro puesto vende, compra o desecha. Los productos sin lote salen siempre. También se puede **escanear la etiqueta de una caja**: el código es el nombre del lote, y abre directamente ese lote.
4. **Lote.** Los productos con lote muestran sus lotes con stock como tarjetas, el más antiguo primero: disponible, proveedor, fecha, origen, si es de facturación firme y su **precio de venta**, si lo tiene. Los lotes ya facturados al proveedor no se venden, igual que en el pedido.
5. **Línea.** Si el producto tiene atributos que se eligen en cada venta (los que nunca crean variantes, como la **calidad** y el **calibre** de la mercancía a granel, ver `mercas_base`), arriba aparece una fila de botones por atributo: se toca el valor, y tocándolo otra vez se quita. No son obligatorios. Después, kg, precio y cajas (con el tipo de caja del producto por defecto), con el teclado numérico, el del dispositivo o una báscula que escriba como teclado. En los productos que se venden por peso se escribe primero el **Bruto** de la báscula (el teclado empieza en él): el **Neto** (la cantidad) es el bruto menos las cajas × el peso de su producto envase, y se recalcula al añadir o quitar cajas o cambiar el tipo de caja. Escribir el neto directamente deja el bruto vacío. Igual en las compras. El **precio propuesto** es el del pedido de venta: la tarifa del cliente aplicada sobre el **precio de venta del lote** si lo tiene, o sobre el del producto si no (ver *Ventas — Precio de venta del lote* en `mercas_base`); los descuentos y recargos de la tarifa se aplican sobre el del lote y los precios fijos de la tarifa mandan. Opcionalmente, un texto que va bajo el producto en el pedido. No deja vender más de lo que queda en el lote, contando las líneas ya añadidas.
6. **Ticket.** A la derecha, las líneas, las cajas y el total orientativo (sin impuestos). Las líneas muestran su calidad y calibre. Tocando una línea se modifica entera, también la calidad y el calibre: la descripción del pedido se actualiza y se conserva el texto de la línea. Arriba se ve si el presupuesto está guardado. Cada cambio se guarda en él: la flecha atrás vuelve a la lista de presupuestos sin perder nada, y la papelera cancela el presupuesto (pide confirmación).
   - **Cambio rápido de precios:** el precio de cada línea es un botón. Al tocarlo se abre un editor solo de precio, con el teclado numérico. La primera tecla sustituye el precio, como en un TPV, y el subtotal se ve al momento. *Siguiente* y *Anterior* pasan de una línea a otra; con teclado, **Intro** o **↓** va a la siguiente, **Mayús+Intro** o **↑** a la anterior y **Esc** termina. Pasada la última línea, el editor se cierra.
7. **Palets.** Con alguna línea con cajas, el botón **Palets** del ticket guarda el presupuesto y abre el reparto de sus cajas en palets (ver *Palets y packing list* en `mercas_base`):
   - **Rápido:** se elige el número de palets y su tipo y *Repartir las cajas*: cada línea va entera, la mayor primero, al palet con menos cajas; solo se parte una línea si algún palet quedaría vacío.
   - **Gráfico:** una columna por palet y otra *Sin palet*, con una ficha por línea y sus cajas. Se toca una ficha, se indica cuántas cajas mover (todas por defecto, con el teclado o − / +) y se toca *Poner aquí* en el palet de destino (o *Quitarlas del palet* en *Sin palet*). Se pueden añadir y quitar palets y cambiar el tipo y la altura de cada uno. Se toca y se suelta, sin arrastrar, para que funcione bien en tableta.
   - *Guardar los palets* los graba; la flecha atrás o *Cancelar* los descarta (pide confirmación si hay cambios).
8. **Vender y entregar.** Guarda las últimas líneas en el presupuesto y ejecuta *Vender y Entregar* de `mercas_base`: confirma y valida el albarán. Después se pueden imprimir los documentos, abrir el pedido o imprimir las **etiquetas de caja** (aparte: van a la impresora de etiquetas).
   - **Imprimir:** un solo botón para los documentos del cliente que salen por la misma impresora (A4). Abre una lista con el **albarán**, la **DeCA** (solo si está completa: si no, avisa de completarla antes con el botón *DeCA*), el **packing list** (si tiene palets) y la **factura** (cuando la hay), marcados los disponibles. *Imprimir* los junta, en ese orden, en un solo PDF: el informe *Documentos de la venta* (`mercas_touch.action_report_sale_documents`, también en el menú Imprimir del pedido, con todos los disponibles). Cada documento sale de su propio informe, como si se imprimiera solo (la factura guarda su PDF). Al ser un informe más, si se instala el envío directo a impresora de OCA (`base_report_to_printer`, ver `PROPUESTA_IMPRESION_CORREO.md`) se le asigna la impresora A4 como a los demás. El botón **Palets** sigue disponible en la venta entregada para corregir el reparto: se corrige su albarán, y si cambia el número de europalets avisa de registrar la diferencia en *Cajas* (F3).
   - **DeCA (documento de control del transporte, opcional):** el botón *DeCA* abre un diálogo del albarán con el transportista, las matrículas de la tractora y del remolque, las autorizaciones especiales y el peso, y avisa de lo que aún falta (matrícula, transportista, NIF del transportista, del cliente o de la empresa, o el peso de los productos). *Imprimir DeCA* guarda los datos e imprime el documento (`l10n_es_deca_oca`). El transportista se propone según *Transportista por defecto* de la pestaña Mercas de la compañía: el del último albarán del cliente con sus matrículas, el propio cliente o ninguno; también en los albaranes creados desde el backend, y al abrir el diálogo en albaranes anteriores. Cambiar estos datos tras imprimir genera una nueva versión del DeCA.
9. **Facturar y cobrar.** *Facturar* crea y publica la factura del pedido, que se puede imprimir. *Cobrar* abre el cobro del cliente con esa factura ya marcada y su importe pendiente propuesto: se elige el diario y se cobra, total o parcialmente.
10. **Comentarios.** En la venta confirmada, un texto libre que se imprime en el pedido, el albarán y la factura (`sale.order.mercas_comment` de `mercas_base`). Se guarda con *Guardar comentarios* y ya no se puede cambiar cuando la factura se ha enviado o se ha guardado su PDF, para que no quede desfasado.
11. **Enviar por correo.** Abre una lista con el **albarán**, la **DeCA** (solo si está completa: si no, avisa de completarla antes) y la **factura**, marcados los disponibles cuyo contacto tiene correo, con la dirección a la que irá cada uno. Con *Enviar*:
    - **la factura** va al contacto de facturación del pedido con el envío estándar de facturas de Odoo (plantilla de factura, queda marcada como enviada y su PDF guardado);
    - **el albarán y la DeCA** van al contacto de entrega, con la plantilla *Táctil: documentos de la entrega* (editable en Ajustes › Técnico › Plantillas de correo), y quedan en el historial del último albarán;
    - si los dos contactos tienen el mismo correo, todo va en un solo correo (el de la factura);
    - si falta el correo de algún contacto, no se envía nada y se avisa.

    El correo sale por el servidor de correo saliente de Odoo: sin él configurado, se queda en la cola.

Si el cliente supera su riesgo (con `sale_financial_risk` y sin permitir confirmar por encima del riesgo), el pedido queda en presupuesto y se abre el aviso estándar de OCA, donde un gestor de riesgo puede continuar.

### Presupuestos y compras confirmados

La lista inicial de ventas y de compras tiene tres filtros:

- **En curso** (por defecto): los borradores que se están preparando.
- **Para facturar:** los pedidos confirmados que aún no están facturados del todo.
- **Todos:** cualquier pedido salvo los cancelados, con su estado y su estado de facturación.

Al tocar un pedido confirmado se abre su **resumen**: estado, estado de facturación, líneas (producto, lote, calidad y calibre, cantidad, precio e importe; en una compra, bajo la cantidad de cada línea con lote, el stock, lo vendido y lo facturado del lote: en kg si es firme, en importe si es de liquidación) y la última factura. Desde ahí:

- En una **venta:** imprimir el albarán y las etiquetas, el **DeCA**, **Facturar**, imprimir la factura y **Cobrar**.
- En una **compra:** imprimir las etiquetas y facturar (los botones para facturar, solo a los **administradores de facturación**, ver *Permisos*). **Crear factura de proveedor** crea la factura estándar en borrador (con sus secciones y cajas) y la abre en un diálogo para revisarla: lleva los lotes de **facturación firme**, que cuentan como facturados en el lote, y las líneas sin lote. Los lotes en **liquidación de venta** se facturan desde el lote: **Liquidar** o **Facturar adelanto**; la primera de esas facturas incluye las cajas pendientes de facturar. Un lote firme que ya se facturó desde el lote (un adelanto antes de pasar a firme, o una factura firme de F4) sigue por **Factura firme**, para descontar lo ya facturado. **Facturas** despliega la lista de facturas de la compra, aunque haya una sola (las estándar y las de sus lotes), para abrirlas o consultarlas; las publicadas se imprimen desde la propia lista (botón de impresora, con el informe estándar: la autofactura sale con sus datos de emisor y destinatario) y las que están en borrador se pueden borrar, previa confirmación. En el backend, *Crear factura* del pedido y el autocompletado de la factura desde el pedido dejan fuera las líneas que se facturan desde el lote.

*Volver a la lista* (o la flecha atrás) vuelve a la lista con el mismo filtro.

### F2 · Compra

Igual que la venta: al entrar se ven las **compras en borrador** para seguir con una, o **Nueva compra**, que pregunta el proveedor. La compra se guarda como petición de presupuesto con cada cambio, así que se puede pasar a otra compra sin cerrar la primera.

Por línea: kg, precio, cajas, país y provincia de origen (si están activados en la compañía; por defecto, los de la dirección del proveedor). Sin el *Filtro origen* de la compañía se ofrecen todos los países y las provincias del país elegido; con el filtro, solo los países marcados como *Origen Mercas*, con todas sus provincias; **facturación firme** (por defecto la del proveedor) el **lote**: si se deja vacío, se crea uno nuevo; y el **precio de venta** del lote (por kg o la unidad del producto): vacío, el lote se vende al precio del producto; con un lote existente, solo lo cambia si se escribe uno. Mientras la compra está en borrador, el lote pedido se guarda solo por su nombre (*Lote a recibir*), sin crear todavía el lote. *Comprar y recibir* confirma, recibe y crea los lotes, y muestra los lotes creados para imprimir sus **etiquetas de caja**.

### F3 · Cajas

Se elige el contacto y el sentido:

- **El cliente devuelve cajas:** se registra con el flujo de devolución de envases de `mercas_base`, que recibe las cajas y crea y publica la factura de proveedor de la fianza. En cada devolución se elige qué hacer con su importe (el botón *Recibir y abonar* no se activa hasta elegirlo):
  - **Saldo para próximas facturas:** se compensa (*Compensar* de `mercas_base`, con el diario de compensación de la pestaña Mercas de la compañía; sin él la opción sale desactivada): la factura de proveedor queda pagada y el importe pasa a saldo a favor del cliente, que se aplica en *Cobros* (F5).
  - **Pagar ahora:** se elige el diario (caja o banco) y se paga la factura de proveedor en el momento.

  La pantalla final muestra el importe y cómo quedó.
- **Devolvemos cajas al proveedor:** con el flujo de entrega de envases, que entrega las cajas y factura.

Cada tipo de caja muestra cuántas tiene el cliente (o cuántas tenemos del proveedor) y se ajusta con +/−.

### F4 · Lotes

Los lotes pendientes de facturar al proveedor, el último recibido primero, con buscador (o escaneando una etiqueta). Cada tarjeta muestra una barra de vendido, desechado y en almacén, y los kg de cada cosa.

- **Detalle:** abre en un diálogo el formulario del lote del menú Mercas (compras, ventas, facturas, desechos) con sus botones, entre ellos **Inventario** para fijar la cantidad contada. Al cerrarlo se recargan los lotes.
- **Precio:** el precio de venta del lote (el botón lo muestra si tiene uno), con el teclado numérico; vacío o 0, se vende al precio del producto. Vale para las ventas que se hagan desde entonces: lo ya vendido no cambia.
- **Desechar:** cantidad con el teclado numérico; se desecha de la ubicación con más stock del lote.
- **Etiquetas:** reimprime las etiquetas de caja del lote, o de todos los marcados, con el asistente de `mercas_base` (ver *F6 · Etiqueta dañada*).
- **Liquidar**, **Facturar adelanto** y **Factura firme**, sobre los lotes marcados, con las mismas reglas que el asistente de liquidación de `mercas_base`. Al terminar se abre la factura. Solo los ven los administradores de facturación.

### F5 · Cobros

Facturas pendientes del cliente (las vencidas en rojo). Al marcarlas se propone su importe, que se puede cambiar para un cobro parcial. Se elige el diario (banco o caja) y, opcionalmente, un concepto. El cobro se publica y se concilia con las facturas marcadas; sin facturas queda como anticipo del cliente.

Debajo, el **saldo a favor del cliente** (cajas devueltas y compensadas, anticipos, cobros sobrantes; los abonos salen con las facturas). Al marcarlo se aplica primero a las facturas marcadas y se propone solo lo que queda por cobrar: con una factura de 120 € y 30 € de cajas se cobran 90 €. Si el saldo cubre la factura, el importe queda vacío y *Cobrar* solo aplica el saldo; lo que sobra sigue a favor del cliente.

### F6 · Etiqueta dañada

Para reponer las etiquetas de una caja cuya etiqueta se ha estropeado. El campo de búsqueda está listo al entrar:

- **Escanear la etiqueta:** el código es el nombre del lote, y abre directamente sus etiquetas.
- **Escribirlo**, si la etiqueta no se puede leer: el lote impreso, o parte de él, el producto o el proveedor, e **Intro** o *Buscar*. Si un lote se llama exactamente así (sin distinguir mayúsculas), se abren sus etiquetas; si no, se muestran los lotes que coinciden, y se toca el que sea. Sin escribir nada se ven los últimos recibidos.

Salen todos los lotes, también los ya facturados al proveedor. Las etiquetas se imprimen con el asistente de `mercas_base`, que propone tantas como cajas se compraron del lote: se puede cambiar el número (por ejemplo, 1 para la caja dañada) y el formato.

## Resolución especial para móvil

Dos cortes distintos, para no tener que bajar varias páginas hasta los botones del pedido:

- **Ticket debajo de los productos** (pantalla de menos de 992 px, el mismo corte `lg` en el que el ticket deja de caber a la derecha de los productos: un móvil, también en horizontal, o una tablet pequeña en vertical): barra fija al pie, *Ocultar productos* y la etiqueta *Palets* del botón.
- **Móvil** (menos de 768 px, el corte `ui.isSmall` de Odoo): además, sin teclado numérico en pantalla.

Qué cambia:

- **Sin teclado numérico en pantalla (móvil):** se usa el teclado del móvil (Android o iOS), que ya sale al tocar los campos. En tablet y escritorio el teclado numérico sigue igual. Al no estar, en el móvil no hay calculadora: el teclado decimal del sistema no tiene operadores.
- **Campos que solo usaban el teclado numérico (móvil):** el precio del *Cambio rápido de precios* y las *Cajas a mover* entre palets abren en el móvil el teclado numérico del sistema (en tablet siguen bloqueados para que no salga, y las cajas se cambian con − / + o el teclado numérico).
- **Barra fija al pie** (ticket debajo de los productos) en la venta y la compra: una fila en gris (el mismo que el de cajas y total del ticket) con **Ocultar productos / Ver productos** (este en color destacado, ámbar), cajas y total; debajo, la goma, **Palets** (con su etiqueta, si la venta tiene cajas) y **Vender y entregar** o **Comprar y recibir**, siempre a la vista. Sustituye a los botones del pie del ticket, y se oculta mientras se edita una línea o un precio (para no tapar los campos con el teclado del móvil: la línea tiene sus propios botones).
- **Ocultar productos:** quita el buscador, las categorías y los productos para dejar arriba el ticket; en su lugar queda **Añadir producto** para volver a verlos. Tocar una línea del ticket abre su edición igualmente. El dispositivo recuerda la elección.

Para quitarlo, todo lo que hace está marcado con el comentario *Resolución especial para móvil* en `touch_screen.js` (`isMobile`, `isStacked` e import de `SIZES`, `catalogHidden`, `showMobileOrderBar`, `onToggleCatalog`, `onMoveQtyInput`, estado `hideCatalog` y servicio `ui`) y `touch_screen.xml` (barra `o_mercas_touch_mobile_bar`, botón `o_mercas_touch_show_catalog`, plantilla `TouchScreenOrderActions` y etiqueta de *Palets*, `inputmode` de los dos campos y `d-none d-md-grid` del teclado numérico).

## Permisos

Se aplican los permisos normales del usuario: la pantalla no salta ninguna regla. Para usar todos los modos, el usuario del mostrador necesita ventas, compras, inventario (con lotes) y facturación. La deuda, el riesgo y las cajas del cliente se leen como información aunque el usuario no vea todas las facturas.

**Facturar las compras** (*Crear factura de proveedor*, *Liquidar*, *Facturar adelanto* y *Factura firme*, en el resumen de la compra y en F4) es solo para los **administradores de facturación** (*Facturación / Administrador*, `account.group_account_manager`): al resto no les aparecen los botones y el servidor rechaza la llamada. Consultar, imprimir y borrar los borradores de las facturas de la compra (*Facturas*) sigue con los permisos normales. Facturar y cobrar las ventas no cambia.

## Notas técnicas

- **Servidor:** el modelo abstracto `mercas.touch` (`get_screen_data`, `get_origin_states`, `search_partners`, `get_partner_info`, `get_line_price` (con el lote, si lo hay), `get_sellable_product_ids`, `get_product_lots`, `find_by_barcode`, `get_lots`, `get_drafts`, `get_draft`, `save_draft`, `cancel_draft`, `get_order_summary`, `invoice_sale`, `invoice_purchase`, `invoice_purchase_lots`, `get_purchase_invoices`, `delete_purchase_invoice`, `get_purchase_invoice_print_action`, `sell`, `purchase`, `move_boxes`, `scrap_lot`, `set_lot_sale_price`, `invoice_lots`, `register_payment`, `get_deca_action`, `get_print_action`, `get_pallets`, `save_pallets`, `set_sale_comment`, `get_sale_documents_print_action`, `send_sale_documents`, `search_label_lots`, `get_lot_label_action`).
- **Calidad y calibre:** cada producto de `get_screen_data` trae sus `attributes` (los que nunca crean variantes y tienen más de un valor), y las líneas de venta de `save_draft`/`sell` llevan `attribute_value_ids`, que el servidor comprueba (valores del producto, uno por atributo) y guarda en `product_no_variant_attribute_value_ids`.
- **Facturar las compras:** `_can_bill` (administrador de facturación) va en `get_screen_data` como `can_bill` para los botones de F4 y vacía `bill_pending` y `lot_invoice_modes` del resumen; `invoice_purchase`, `invoice_purchase_lots` e `invoice_lots` lo comprueban con `_check_can_bill` (`AccessError`).
- **Facturas de la compra:** `_get_purchase_invoices` reúne las del pedido (`invoice_ids`) y las de sus lotes, que no están enlazadas a las líneas del pedido. `_get_purchase_lots_to_invoice` da los lotes por modo (firme, liquidar, adelanto) solo de las líneas que se facturan desde el lote (`_mercas_is_invoiced_from_lot` de `mercas_base`); el resto va con la factura estándar (`invoice_purchase`).
- **Cajas devueltas y saldo a favor:** `move_boxes` acepta `settle` (`compensate`, con `action_compensate` de `mercas_base`, o `pay`, con `journal_id`) y lo aplica a la factura de proveedor de la devolución en la misma transacción (`_settle_box_bills`). `get_partner_info` trae `credits`: apuntes a cobrar del cliente con saldo pendiente negativo que no son facturas ni abonos (`_open_credit_domain`). `register_payment` acepta `credit_line_ids`: los concilia primero con las facturas marcadas (`js_assign_outstanding_line`) y cobra `amount` del resto; con importe 0 solo aplica el saldo. `get_screen_data` trae `can_compensate`.
- **Pedidos enviados por la pantalla:** `_browse_order(model, id)` comprueba el id y que el pedido siga existiendo; `is_record_id`/`are_record_ids` validan los ids recibidos.
- **Pantalla:** acción cliente Owl 3 `mercas_touch.screen` con un componente `TouchNumpad` para el teclado numérico. El teclado solo emite la tecla pulsada; la pantalla la aplica al campo que se está editando.
- **Escáner:** usa el plugin de `barcodes`; un código escaneado mientras se escribe en un campo va al campo.
- **Aviso de lotes:** el servidor envía `mercas_touch/lots_changed` a los usuarios internos cuando vende, compra, desecha o se hace inventario de un lote.

## Tests

- **Python:** facturar las compras solo como administrador de facturación (botones y llamadas); pesos de los productos (bruto, neto y tara); filtros *En curso*, *Para facturar* y *Todos*, resumen de un pedido confirmado; factura de proveedor desde la compra (factura estándar con los lotes firmes, las cajas y las secciones; adelanto y liquidación desde el lote con sus cajas; lote firme ya facturado desde el lote fuera de la factura estándar); facturas de la compra (lista, impresión y borrado de borradores); facturar una venta (una sola vez) e imprimir la factura; presupuestos y compras en borrador (crear, actualizar línea a línea, conservar secciones, retomar los del backend, cancelar, vender y comprar desde el borrador, lote de compra por nombre); venta con lote, cajas, precio y texto; venta a granel con calidad y calibre, cambiados después conservando el texto, y valores no válidos; compra con lote nuevo o con nombre y origen; origen por defecto del proveedor; precio de venta del lote (desde la compra y desde Lotes) como base del precio propuesto, también con descuento de tarifa; productos con lote para vender; idempotencia; validación de las líneas; lotes con stock y lotes ya facturados; escáner; devolución y entrega de cajas; cajas devueltas pagadas en el momento o como saldo a favor, aplicado después al cobrar una factura (también un saldo mayor que la factura); desechos; liquidación; cobros con y sin facturas; impresión, documentos de la venta en un PDF y DeCA; palets; comentarios de la venta (también en las facturas hechas después) y envío de los documentos por correo; etiqueta dañada (búsqueda del lote escaneado o escrito y reimpresión); riesgo superado (si está `sale_financial_risk`).
- **Python (preferencias):** el teclado numérico elegido por cada usuario llega a la pantalla.
- **Tours en el navegador:** facturar desde *Para facturar* una venta y una compra ya cerradas (la compra, con un adelanto de su lote en liquidación); venta completa con el teclado numérico, facturada y cobrada desde la propia venta, retomar un presupuesto del backend y dejarlo a medias, pasar de una compra en borrador a otra y volver, cambio rápido de precios línea a línea, venta con el teclado numérico oculto en las preferencias, línea metida entera con Intro (y Mayús+Intro para volver), venta sin teclado numérico (oculto en las preferencias), compra con lote nuevo, impresión de sus etiquetas y desecho, y cobro parcial.

```bash
odoo-bin -c odoo20.conf -d <bd> -i mercas_touch --test-tags /mercas_touch --stop-after-init
```

Los tours necesitan Chrome y el paquete de Python `websocket-client`.
