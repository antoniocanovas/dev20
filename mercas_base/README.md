# Mercas Base

Módulo base para la gestión de mercados mayoristas de frutas y hortalizas en Odoo 20 Community.

## Funcionalidades

### Ventas — Vender y Entregar

El botón **Vender y Entregar** en el pedido de venta ejecuta en un solo clic:

1. Valida que todas las líneas de producto trazadas tengan lote asignado.
2. Comprueba el riesgo financiero del cliente (requiere `sale_financial_risk` / `account_financial_risk`). Si se supera el riesgo, muestra el aviso estándar de OCA; si el usuario acepta continuar, el flujo continúa automáticamente.
3. Confirma el pedido.
4. Valida el albarán de salida asignando la cantidad hecha igual a la demandada, sin los avisos de la validación estándar (entrega inmediata, pedido pendiente y confirmación del SMS de `stock_sms`). Si el albarán no queda validado, da un error en lugar de dejar el pedido como entregado.

### Ventas — Aviso de edición concurrente

Cuando dos o más usuarios tienen abierto el mismo pedido de venta y uno de ellos crea, modifica o elimina una línea (`sale.order.line`), el resto recibe un aviso flotante en tiempo real ("Pedido actualizado — [Usuario] ha modificado las líneas de este pedido. Haz clic aquí para recargar") con un botón **Recargar** que refresca la vista para traer los datos actuales. El propio usuario que hizo el cambio no se avisa a sí mismo.

Implementación:
- **Backend**: `sale.order.line` sobrescribe `create`/`write`/`unlink`; tras la operación, publica una notificación por proveedor de pedido afectado vía `self.env["bus.bus"]._sendone(...)` al canal `mercas_sale_order_lines-<id del pedido>`, con `order_id`, `user_id` y `user_name` de quien hizo el cambio como payload (tipo `mercas_sale_order_lines_updated`).
- **Frontend**: `static/src/js/sale_order_lines_bus_notification.js` parchea `FormController` (solo para `resModel == "sale.order"`): se suscribe al canal del pedido abierto mientras la vista esté montada (y se desuscribe al cambiar de registro o cerrar), escucha el tipo de notificación, descarta los avisos del propio usuario y muestra el toast con el servicio nativo `notification`. El botón "Recargar" llama a `this.model.load()` para refrescar el registro desde el servidor.

Requiere el módulo `bus` (dependencia estándar de Odoo, añadida explícitamente).

### Ventas — Fecha del último cambio de cantidad

Cada línea de pedido de venta (que no sea sección/nota) guarda en `product_qty_datetime` (Datetime, oculto) la fecha y hora de la creación de la línea (con la cantidad inicial ya puesta) o, si es posterior, de la última vez que se modificó `product_uom_qty` — solo si el valor realmente cambia (escribir la misma cantidad no actualiza la fecha). Se informa también en la creación porque, al añadir una línea desde el formulario, el cliente web manda todo (producto y cantidad) en una sola llamada, sin un `write` posterior que lo dispare.

En la lista de líneas del formulario de pedido de venta se muestra como un icono "i" compacto, sin título de columna, con ancho fijo (`width="32px"`) justo antes del icono de papelera de cada línea. Al pinchar/tocar el icono se abre una ventana emergente (igual que el icono de stock previsto de `sale_stock`) con el texto "Cantidad actualizada el: `<fecha>`" — funciona igual con ratón que en pantallas táctiles. El icono no activa el modo edición de la línea al pincharlo (para que no salte el foco al campo Producto).

Implementación: widget de campo propio `mercas_product_qty_datetime_icon` (`static/src/js/product_qty_datetime_icon.js` + plantilla `static/src/xml/product_qty_datetime_icon.xml`).

### Ventas — Cajas por línea de pedido

Cada línea de pedido tiene los campos **Cajas** (`box_qty`) y **Caja** (`box_product_id`), ocultos si el producto de la línea ya está marcado como caja/envase (`product_id.is_box`) — una línea de caja no necesita indicar en qué caja va empaquetada. Al confirmar el pedido:

- Se inserta la sección **PRODUCTOS** antes de las líneas de producto.
- Se inserta la sección **Envases** al final.
- Por cada línea con `box_qty > 0` se crea automáticamente una línea de caja vinculada (`box_sale_line_id`) usando el producto indicado en `box_product_id` de la línea (que se inicializa desde la plantilla del producto y puede modificarse manualmente antes de confirmar).
- Si después de confirmar se modifica `box_qty`, `box_product_id` o el producto de una línea, la línea de caja se actualiza o elimina en consecuencia.

### Ventas — Palets y packing list

Las cajas de una venta se reparten en **palets** (pestaña **Palets** del pedido, o el botón **Palets** del mostrador táctil). El reparto lo decide quien prepara la venta, sin control de peso ni de número de cajas.

**Configuración** (Inventario › Configuración › Tipos de paquete; el módulo activa la opción **Paquetes** al instalarse):

- La tara de cada caja es el **Peso** de su producto envase (ver *Pesos: bruto, tara y neto*); las cajas no necesitan tipo de paquete.
- Un tipo por cada palet, marcado como **Palet**, con su peso (tara), sus medidas y, si es retornable (europalet), su **Producto envase**. Con prefijo de secuencia (p. ej. `PAL`), los palets se numeran `PAL0000001`…

**Funcionamiento**:

- Cada palet (`mercas.sale.pallet`) dice cuántas cajas de cada línea lleva (`mercas.sale.pallet.line`). Las cajas que no están en ningún palet son **cajas sueltas**. Si una línea pasa a tener menos cajas que las que hay en palets, se quitan de los últimos palets.
- Al entregar la venta, cada palet es un **paquete** (`stock.package`) del albarán: las líneas del albarán de cada producto se reparten entre los paquetes de sus palets en proporción a sus cajas, partiéndolas si hace falta, con el mismo lote y ubicaciones. Las cajas sueltas quedan sin paquete. Las cajas y los propios palets (envases) no se meten en los palets: son el continente, no la mercancía.
- Los **palets retornables** añaden al confirmar una línea de envase en la sección **Envases** (un europalet por palet), como las cajas, y cuentan en el saldo de envases del cliente.
- **Corrección después de vender**: si se cambian los palets de una venta ya entregada (desde el pedido o el táctil), se reescriben las líneas hechas del albarán; Odoo mueve las existencias por sí mismo (sin cambiar el total, el lote ni el destino) y deja la corrección en el historial del albarán. Los palets que siguen conservan su paquete (y su número o SSCC). Si cambia el número de europalets, no se toca la venta: se avisa para regularizarlo como una entrega o devolución de envases.

**Packing list** (botón del pedido, menú Imprimir del pedido y del albarán, y el táctil): cada palet es un bulto (marcas: su número de paquete), con tipo, medidas y volumen (largo × ancho del tipo × altura del palet o, si no tiene, la del tipo); debajo, las cajas de cada línea con producto, lote, origen, nº de cajas y tipo de caja; después las cajas sueltas; y los totales de bultos, cajas, neto, tara, bruto y volumen.

- **Neto**: los kg entregados de la línea (los pedidos si aún no se ha entregado) repartidos por cajas, convertidos a la unidad de peso de los productos (o con el peso del producto si se vende por unidades).
- **Tara**: la de las cajas de cada línea (ver *Pesos: bruto, tara y neto*), en proporción a las cajas del palet, más el peso del tipo de palet.
- **Bruto**: neto + tara; si el paquete del palet tiene **Peso de envío** (pesado en báscula), se usa ese.

### Ventas y compras — Pesos: bruto, tara y neto

La mercancía se pesa por línea en la báscula con sus cajas. La **cantidad** de la línea es el **peso neto**, el que lleva el precio (precio por kg neto): factura, existencias y precio son los estándar.

- **Tara** (`mercas_tare`, en la línea de venta y de compra): cajas × **Peso** del producto envase. Se calcula al cambiar las cajas o el tipo de caja y se guarda, así que un cambio posterior del peso de la caja no cambia lo ya pesado; se puede corregir a mano.
- **Bruto** (`mercas_gross_weight`): neto + tara. En las líneas en una unidad de peso, al escribir el bruto se calcula el neto (bruto − tara). En las que se venden por unidades, el neto sale del peso del producto y el bruto es solo de lectura.
- En las listas de líneas del pedido de venta y de compra, **Bruto** y **Tara** son columnas opcionales ocultas por defecto; se muestran desde el selector de columnas.
- **Factura** (venta, proveedor y autofactura): la línea guarda sus **Cajas** y su **Tara** (`account.move.line.box_qty` y `mercas_tare`), tomadas de la línea de pedido, en proporción si se factura solo una parte. Si alguna línea de mercancía tiene cajas o tara, el PDF muestra **Cajas · Bruto · Tara · Neto · Precio · Importe**; si no (una liquidación de lote, un servicio…), las columnas estándar.
- **Pedido de venta, pedido de compra y solicitud de presupuesto**: las mismas columnas que la factura (**Cajas · Bruto · Tara**, y la cantidad como **Neto**) cuando alguna línea de mercancía tiene cajas o tara (`_mercas_order_weights` del mixin de pedidos). Los envases siguen en su sección *Envases* del pedido.
- **Albarán**: valorado para todos los clientes (dependencia `stock_picking_report_valued` de OCA, que marca *Albarán valorado* en los contactos al instalarse). Una vez hecho, con las mismas columnas por línea del albarán: las cajas de cada línea de venta se reparten en cajas enteras entre sus líneas de albarán (lotes, palets), en proporción a su cantidad. Debajo, los totales: cajas, peso neto, tara de las cajas, **tara de los palets** (el peso de su tipo) y peso bruto; un palet pesado (*Peso de envío* de su paquete) cuenta con su peso, igual que en el packing list.
- **Envases**: las líneas de los productos envase (cajas y europalets) y su sección *Envases* salen de la tabla de la mercancía y van en una tabla aparte, **agrupadas por envase y precio**: envase, cantidad, precio e importe (y en la factura, impuestos). Se siguen facturando como hasta ahora (fianza que se abona al devolverlos). Una factura o albarán que solo tiene envases (una devolución o entrega de cajas) los muestra como líneas normales.

En `mercas_touch` la línea tiene el campo **Bruto** para los productos que se venden por peso (ver su README).

### Ventas — Comentarios

El pedido de venta tiene el campo **Comentarios** (`mercas_comment`, encima de los términos y condiciones), un texto libre que se imprime en el PDF del pedido, en sus albaranes y en sus facturas (`report/report_comment.xml`); en la factura se toma de los pedidos facturados (`account.move.mercas_comment`, calculado). No se puede cambiar cuando alguna factura del pedido se ha enviado o tiene su PDF guardado: el PDF ya no se regenera y quedaría desfasado. Desde `mercas_touch` se escribe en la pantalla de la venta.

### Ventas — Ubicación por cliente

Al confirmar un pedido de venta se verifica si el cliente tiene una sub-ubicación propia bajo el **Almacén clientes** configurado en la empresa. Si no existe, se crea automáticamente con el nombre del partner y se asigna como `property_stock_customer` del cliente (campo dependiente de empresa).

### Ventas — Precio de venta del lote

Cada lote puede tener su **Precio de venta** (`mercas_sale_price`, en la unidad del producto), en la ficha del lote (pestaña *General*) y en la lista de lotes. Se pone al comprar (columna **Precio venta lote** de la línea de compra, `mercas_lot_sale_price`, que pasa al lote al crearlo o asignarlo y cada vez que cambia en la línea; vacía, el lote conserva el suyo) o después en el lote (también desde *F4 · Lotes* del táctil).

En las ventas de ese lote es la **base de la tarifa** en lugar del precio de venta del producto:

- Sin regla de tarifa: el precio del lote (más el extra de la calidad y el calibre).
- Reglas de **descuento** y de **recargo** sobre el precio de venta (con su redondeo, importe extra y márgenes): se aplican sobre el precio del lote.
- Reglas de **precio fijo** (precios especiales): mandan, sea cual sea el lote.
- Reglas sobre el **coste**: no cambian.
- Lote sin precio, o línea sin lote: como siempre, sobre el precio del producto.

El precio se recalcula al elegir o cambiar el lote mientras el pedido está en presupuesto (salvo que se haya escrito a mano). En un pedido **confirmado**, corregir el lote (asistente *Corregir lote*, entrega) **no cambia el precio** de lo ya vendido.

Técnicamente: `sale.order.line._get_product_price_context` pasa el lote en el contexto (`mercas_lot_id`) y `product.product._price_compute('list_price')` toma de él el precio, así que lo usan todos los cálculos de tarifa (también la tarifa basada en otra tarifa).

### Ventas — Calidad y calibre

La calidad y el calibre de lo vendido se guardan para el análisis de ventas, el lote y la liquidación. Se marcan con el campo **Función en Mercas** (`mercas_role`: *Calidad* o *Calibre*) de los atributos de producto (*Ventas > Configuración > Atributos*). Hay dos casos:

- **Mercancía comprada a granel** (por ejemplo, *Manzana granel*): un solo producto, con un único stock y sus lotes. Sus atributos de calidad y calibre tienen *Crear variantes* = «Nunca», así que se eligen **en cada línea de venta**, con el configurador estándar de Odoo al añadir el producto. La misma partida se puede vender un día como *Extra* y días después como *Segunda*, sin fabricar ni reclasificar stock.
- **Mercancía comprada ya clasificada:** otro producto, cuyas variantes son la calidad y el calibre (*Crear variantes* = «Al instante»), con su stock y sus lotes por variante.

Odoo no deja cambiar el modo de creación de variantes de un atributo una vez usado, así que cada caso necesita sus propios atributos (por ejemplo, *Calibre* y *Calibre granel*). Los valores con el mismo nombre se suman juntos en los informes.

No se añaden columnas a la línea del pedido: los valores elegidos aparecen en su descripción («Manzana granel (Extra, 03)»), que pasa al albarán y a la factura. La línea calcula **Calidad** y **Calibre** (`mercas_quality`, `mercas_size`, no almacenados) a partir de la variante y de los valores elegidos.

Dónde se usan:

- **Análisis de ventas:** columnas **Calidad** y **Calibre**, con agrupación por cada una en la búsqueda (`sale.report`, calculadas en la consulta del informe).
- **Lote:** en la pestaña **Ventas**, la tabla *Ventas por calidad y calibre* (cantidad, importe y precio medio de lo entregado) y las columnas Calidad y Calibre en la lista de ventas. Ver *Pestañas de trazabilidad*.
- **Liquidación al proveedor:** solo con el ajuste **Detalle de ventas en factura**, cada venta del desglose termina con su calidad y calibre. Ver *Anticipos en liquidación por venta*.

### Compras — Comprar y Recibir

El botón **Comprar y Recibir** en el pedido de compra:

1. Confirma el pedido (con auto-creación de lotes si está activada).
2. Valida el albarán de entrada asignando cantidad hecha igual a la demandada.
3. Genera la factura de proveedor, le asigna la fecha de hoy y la valida.
4. Abre directamente la factura generada.

La factura no se genera automáticamente para pedidos de devolución de envases (ver más abajo), donde ya se crea y valida dentro del propio flujo de confirmación.

### Compras — Albarán del proveedor y autocompletar de la factura

Las recepciones tienen el campo **Albarán del proveedor** (`supplier_ref`), debajo de *Documento de origen*, para anotar el código del albarán que trae el proveedor. Se puede escribir aunque la recepción ya esté validada, y también está en la lista (columna opcional) y en la búsqueda de albaranes.

En la factura de proveedor, **Autocompletar** muestra las recepciones no canceladas de cada pedido de compra junto a su fecha, por ejemplo `WH/IN/00001 (ALB-778)`. El pedido se encuentra escribiendo su nombre, la referencia del proveedor, el nombre de nuestra recepción o el albarán del proveedor. *Buscar más…* tiene la columna **Recepciones**, y su búsqueda también filtra por ella.

Implementación: `purchase.bill.union` añade la columna `mercas_receipts`, calculada en la consulta de la vista, a su búsqueda por nombre (`_rec_names_search`) y a su nombre visible.

### Compras — Cajas por línea de pedido

Igual que en ventas, cada línea de pedido de compra (que no sea de devolución de envases) tiene los campos **Cajas** (`box_qty`) y **Caja** (`box_product_id`, inicializado desde la plantilla del producto). Al confirmar el pedido:

- Se inserta la sección **PRODUCTOS** antes de las líneas de producto y la sección **Envases** al final.
- Por cada línea con `box_qty > 0` se crea una línea de caja vinculada (`box_purchase_line_id`) con el producto de `box_product_id`, de forma que el envase se incluye en el albarán de entrada generado al confirmar.
- Cambios posteriores en `box_qty`, `box_product_id` o el producto de la línea actualizan o eliminan la línea de caja correspondiente.

### Compras — Ubicación por proveedor

Al confirmar un pedido de compra (que no sea de devolución de envases) se verifica si el proveedor tiene una sub-ubicación propia bajo el **Almacén proveedores** configurado en la empresa. Si no existe, se crea automáticamente con el nombre del partner y se asigna como `property_stock_supplier` del proveedor (campo dependiente de empresa).

### Compras — Auto-creación de lotes

Cuando la opción **Purchase lot auto** está activa en la empresa, al confirmar cualquier pedido de compra se crea automáticamente un lote nuevo (usando la secuencia del producto) para cada línea trazada que no tenga lote asignado. El proveedor del pedido se asigna automáticamente al lote. Requiere el módulo OCA `purchase_lot`.

### Compras — Origen del producto

Las líneas de pedido de compra disponen de los campos **País origen** y **Provincia origen**. Por defecto toman el país y la provincia de la dirección del proveedor (de la empresa, si la compra va a uno de sus contactos), y se vuelven a proponer al cambiar el proveedor o el producto; se pueden cambiar en cada línea. Con **Filtro origen** activo solo se propone el país si está marcado como *Origen Mercas*. Las líneas de cajas, secciones y notas no llevan origen. Su visibilidad en la vista de pedido se controla mediante los toggles **Columna país origen** y **Columna provincia origen** de la parametrización de empresa.

Cuando una línea tiene lote asignado, cualquier cambio en el país o provincia de origen se propaga automáticamente al lote correspondiente (`stock.lot`).

### Compras y Ventas — Imprimir etiquetas de caja

El botón **Imprimir etiquetas** (visible en pedidos de compra confirmados y en pedidos de venta confirmados) abre un asistente (`mercas.label.print.wizard`) que propone, para cada línea del pedido, una etiqueta por cada caja:

- Solo propone líneas con producto **almacenable o consumible** (`product_id.type == 'consu'`) que **no** esté marcado como caja/envase (`product.is_box`) — así no se proponen etiquetas para el propio envase.
- La cantidad propuesta por línea es su campo **Cajas** (`box_qty`), ya calculado/introducido al confirmar el pedido.
- La cantidad es **editable** antes de imprimir: sirve tanto para imprimir de más como para reponer solo las etiquetas que se han roto (poniendo, p. ej., 3 en vez de las 10 propuestas).
- El botón se puede pulsar tantas veces como haga falta (reimprimir), cada vez vuelve a proponer las cantidades desde cero.

**Reimprimir desde el lote:** el formulario del lote tiene también el botón **Imprimir etiquetas** (`stock.lot.action_print_mercas_labels`), para reponer etiquetas sin buscar el pedido. Abre el mismo asistente con una línea por lote, con tantas etiquetas como cajas se compraron del lote (la suma de **Cajas** de sus líneas de compra confirmadas), o una si la compra no lo indica. También se puede abrir con varios lotes a la vez. Es lo que usa la reimpresión de `mercas_touch`.

### Lotes — Inventario

El formulario del lote (**Mercas > Lotes**) tiene, junto a **Desechar**, el botón **Inventario** (`stock.lot.action_open_inventory`, usuarios de inventario). Abre un asistente (`stock.lot.inventory.wizard`) con la ubicación interna donde el lote tiene más stock (o la del almacén de la compañía, si no tiene), el disponible ahí y la **cantidad contada**, propuesta igual al disponible. Al aplicar, `_mercas_apply_inventory` hace el ajuste de inventario estándar sobre el quant del lote (`stock.quant` en modo inventario), con la referencia *Inventario del lote X*: la diferencia va a o viene de la ubicación de pérdidas de inventario y por eso suma o resta en **Desechado** del lote, igual que cualquier ajuste. Si la cuenta coincide, no hace nada. Solo ajusta el quant sin paquete ni propietario; si la cantidad contada es menor que lo que hay en paquetes, pide ajustarlo desde el inventario.

Reutiliza el mecanismo estándar de etiquetas de producto de Odoo (`product.label.layout` / los informes `product.report_product_template_label_*`): el asistente arma su propio `quantity_by_product` (cantidad por producto, no uniforme como en el asistente nativo) y llama directamente al informe, así que las etiquetas impresas son las mismas plantillas y formatos que ya conoce cualquier usuario de Odoo (Dymo, 2x7, 4x7, 4x12, con o sin precio).

### Compras — Facturación firme

Cada línea de pedido de compra tiene el campo **Facturación firme** (`mercas_firm_negotiation`), que por defecto toma el valor configurado en el mismo campo del proveedor (**Facturación firme por defecto** en la ficha de contacto) y se puede cambiar a mano por línea. Al asignar lote a la línea (o al crearse automáticamente, ver más abajo), ese valor se traslada al lote — ver *Lotes de stock* para cómo afecta a la facturación al proveedor.

La opción **Facturación firme** de la compañía (pestaña Mercas) es el valor por defecto del campo en los contactos nuevos; los existentes conservan el suyo. La línea de compra toma el valor de la empresa del proveedor (`commercial_partner_id`), también cuando el pedido va a una de sus personas de contacto.

### Compras — Devolución de envases

**Detección por contenido, no por tipo de pedido**: un pedido de compra se considera devolución de envases (`mercas_is_box_return`, calculado y almacenado) cuando tiene al menos una línea de producto y **todas** sus líneas de producto están marcadas como caja/envase (`product.is_box`). No hace falta ningún wizard ni campo de tipo: un pedido de compra creado a mano con solo productos de caja se detecta igual.

El botón **Devolución cajas** en el pedido de venta abre un nuevo pedido de compra pre-relleno para el mismo cliente (solo un atajo cómodo; el usuario añade las líneas de caja a devolver).

Una vez el pedido de compra está confirmado y es de devolución de envases, aparece el botón **Recibir y facturar** — acción explícita, no automática al confirmar (así un pedido que resulte tener solo productos de caja por cualquier otro motivo nunca dispara esto por accidente):

1. Se verifica la ubicación de stock del cliente (igual que en ventas).
2. Se reciben las cajas desde la ubicación física del cliente (no desde el proveedor virtual).
3. Se genera y valida automáticamente la factura de proveedor (nota de crédito al cliente por el depósito).
4. Se abre la factura para revisión.

El importe de la factura se le debe al cliente: se salda con **Compensar** (saldo a favor para sus próximas facturas, ver *Contabilidad — Compensación de facturas*) o con un pago normal. Desde `mercas_touch` se elige al devolver las cajas: *Saldo para próximas facturas* o *Pagar ahora* con un diario de banco o caja.

El botón **Purchase & Receive** (atajo de "confirmar y procesar todo") también ejecuta este flujo automáticamente si el pedido es de devolución de envases, ya que es en sí mismo una acción explícita de "hazlo todo ahora".

### Compras — Entrega de cajas a proveedor

Simétrico al anterior: un pedido de venta se considera entrega de cajas (`mercas_is_box_delivery`, calculado y almacenado) si viene vinculado a una compra de origen vía `box_delivery_purchase_id` **o** si tiene al menos una línea de producto y todas están marcadas como caja/envase — así un pedido de venta creado a mano también se detecta correctamente.

El botón **Entrega cajas** en el pedido de compra confirmado abre un nuevo pedido de venta pre-relleno para el mismo proveedor (atajo cómodo, con `box_delivery_purchase_id` ya vinculado).

Una vez el pedido de venta está confirmado y es de entrega de cajas, aparece el botón **Recibir y facturar** — igualmente una acción explícita, no automática al confirmar:

1. Se verifica/crea la ubicación de stock propia del proveedor (igual que en compras).
2. Se entregan las cajas a la ubicación física del proveedor (en vez de a la ubicación virtual de clientes).
3. Se genera y valida automáticamente la factura de cliente correspondiente al proveedor.

El botón **Sold & Sent** también ejecuta este flujo automáticamente si el pedido es de entrega de cajas, por el mismo motivo que en compras.

### Contabilidad — Compensación de facturas

El botón **Compensar** en facturas de proveedor (`in_invoice`) en estado publicado y pendiente de pago:

1. Crea un asiento de compensación en el **Diario de compensación** configurado en la empresa:
   - Debe a la cuenta a pagar de la factura de proveedor (salda la deuda con el proveedor).
   - Haber a la cuenta a cobrar del mismo partner (genera un crédito pendiente en sus facturas de cliente).
2. Valida y concilia el asiento con la línea a pagar de la factura de proveedor.
3. El crédito resultante aparece como **crédito pendiente** en las facturas de cliente del mismo partner y puede aplicarse directamente desde ellas.

En `mercas_touch`, ese saldo a favor se ofrece en **Cobros** (F5) del cliente: se marca y se aplica a las facturas que paga, solo o junto con un cobro por el resto.

### Contabilidad — Aviso de líneas vacías en facturas de proveedor

Odoo 19 y 20 avisan de *líneas vacías* en una factura de compra con dos o más líneas a total 0, contando las secciones; una factura con las secciones PRODUCTOS y Envases lo mostraba siempre, y su botón las borraba. `account.move._get_alerts` solo cuenta las líneas de producto.

### Contabilidad — Autofacturación de proveedores

Para los proveedores cuyas facturas expedimos nosotros en su nombre (facturación por el destinatario), con el estándar de Odoo de los diarios de **Autofacturación**:

- **Proveedor:** casilla **Autofacturación** y fecha del **Acuerdo de autofacturación** (el acuerdo previo con el proveedor) en la pestaña de compras del contacto (de la empresa; sus contactos la heredan).
- **Diario:** al instalar o actualizar el módulo, cada compañía con plan contable tiene su diario **Autofacturas proveedores** (código `AF`, de compras, con autofacturación y secuencia propia para las rectificativas), seleccionado en **Diario de autofacturas** de la empresa. Si ya había un diario de autofacturación, se usa ese. Va detrás de los demás diarios de compras, así que nunca es el diario por defecto.
- **Diario automático:** las facturas y rectificativas de un proveedor con autofacturación van a ese diario, se creen como se creen (factura del pedido, liquidación, adelanto o factura firme de lotes, envases, a mano al elegir el proveedor). Se puede cambiar a mano, por ejemplo si un día el proveedor manda su propia factura. Una factura de un proveedor sin autofacturación no se puede confirmar en un diario de autofacturación.
- **Número:** el estándar numera con una serie por proveedor (`AF` + id del proveedor + año/mes/número). Al confirmar, si la factura no tiene referencia del proveedor, toma ese número: es el número de la factura del proveedor (el que se envía al SII y el del 347).
- **PDF:** el informe estándar se titula *Autofactura*; además lleva la mención **Facturación por el destinatario** y los datos del **emisor** (el proveedor: nombre, dirección y NIF) y del **destinatario** (la empresa).
- **Envío:** con el botón *Enviar* de la factura, que usa la plantilla estándar de autofacturación, para su aceptación por el proveedor según el acuerdo.

### Maestros — Categoría: mercancía de mercado

Las categorías de producto tienen la casilla **Mercancía de mercado** (`product.category.is_merca`, marcada por defecto). En el mostrador táctil (`mercas_touch`), el catálogo de ventas y compras solo ofrece los productos de las categorías marcadas (y los que no tienen categoría); también al escanear un código. Los envases se eligen aparte, en cada línea, sea cual sea su categoría. Para ocultar del mostrador material o servicios, se desmarca su categoría.

### Maestros — Producto: caja/envase

En la ficha de producto (`product.template`) hay dos campos junto a la cantidad disponible, y el peso del envase:

- **Es caja/envase** (`is_box`, booleano): marca el producto como caja/envase. Es el campo que usan todos los filtros y detecciones relacionadas con cajas del módulo (devolución/entrega de envases, exclusión en la impresión de etiquetas, cálculo de cajas por contacto) — global, no por compañía.
- **Peso** (campo estándar `weight`, en los productos caja): tara de una caja; con él se calculan la tara y el bruto de las líneas y del packing list (ver *Pesos: bruto, tara y neto*).
- **Caja** (`box_product_id`): producto de envase por defecto a usar al vender/comprar *este* producto (p. ej., "Caja1" para Manzana). Solo admite productos marcados como caja/envase (dominio `is_box = True`), y se oculta si el propio producto ya está marcado como caja (una caja no necesita su propia caja). Si se crea un producto nuevo directamente desde este campo (crear y editar / creación rápida), la vista pasa `context="{'default_is_box': True}"` para que el producto recién creado nazca ya marcado como caja/envase — si no, no cumpliría el propio dominio (`is_box = True`) que exige el campo y no volvería a aparecer al buscarlo.

### Maestros — País y Provincia de origen

El modelo `res.country` dispone del campo booleano **Origen Mercas** (`mercas_origin`), visible en sus vistas de formulario y lista. Permite marcar los países habituales de origen de la mercancía. Con **Filtro origen** activo en la empresa, las compras solo ofrecen esos países y, de provincias, todas las de esos países: las provincias no se marcan. La provincia de origen de una línea de compra se limita además al país de origen de la línea, si lo tiene.

### Lotes de stock (`stock.lot`)

El módulo extiende el lote de stock con las siguientes capacidades:

#### Campos de trazabilidad

| Campo | Descripción |
|---|---|
| **Proveedor** (`partner_id`) | Partner proveedor del lote. Se asigna automáticamente al confirmar el pedido de compra y puede editarse manualmente. |
| **País origen** / **Provincia origen** | Origen geográfico del producto. Se propagan desde las líneas de compra. |
| **Precio de venta** (`mercas_sale_price`) | Base de la tarifa en las ventas del lote, en lugar del precio del producto (ver *Ventas — Precio de venta del lote*). Se propaga desde la línea de compra o se pone en el lote. |

Un lote solo puede tener líneas de compra de un único proveedor (`_check_single_purchase_partner`, por trazabilidad alimentaria): si se intenta vincular a un lote líneas de pedidos de compra de proveedores distintos, salta una validación que lo impide.

#### Dos regímenes de facturación a proveedor

El acuerdo de pago de un lote lo decide el campo booleano **Facturación firme** (`mercas_firm_negotiation`) del propio lote — no el tipo de pedido de compra:

- **Liquidación por venta** (`mercas_firm_negotiation = False`, valor por defecto): se paga al proveedor en función de lo que realmente se ha vendido. Admite **anticipos**: mientras queda stock, puede facturarse una estimación sobre lo vendido + desechado hasta ese momento; al agotarse el stock (`completed`) se da por completamente facturado el lote, descontando los anticipos ya emitidos — el proveedor asume la diferencia por desechos u otros ajustes.
- **Facturación firme** (`mercas_firm_negotiation = True`): se paga al proveedor la totalidad de lo recibido, con independencia de lo vendido. Admite **facturación parcial**: cada factura cubre solo el saldo pendiente (`Kg recibidos - Kg facturados`), y el lote no requiere tener el stock agotado para ser facturable.

**Control del campo `mercas_firm_negotiation`:**
- Solo lo puede cambiar un usuario del grupo **Contabilidad/Gestor de contabilidad** (`account.group_account_manager`); cualquier otro usuario recibe un error.
- No se puede cambiar en absoluto una vez el lote tiene facturación **en firme** posteada (línea marcada `mercas_is_firm_line` en una factura/abono ya posteado) — el paso de liquidación por venta a firme sigue permitido en todo momento anterior (ver más abajo), pero una vez facturado en firme, el lote queda fijado a ese régimen para siempre.
- Registra cualquier cambio en el chatter del lote (`tracking=True`).
- Su valor inicial se propaga desde la línea de pedido de compra de origen (**Facturación firme**, que a su vez toma por defecto el valor del proveedor).

El campo booleano **Facturado** (`invoiced`) sustituye al antiguo M2O a una única factura — el detalle de facturas y abonos de proveedor asociados al lote está en la pestaña **F.Proveedor**. Es editable manualmente: si el usuario lo cambia a mano, el sistema deja de recalcularlo automáticamente para ese lote (para reabrirlo al cálculo automático, hay que editarlo de nuevo tras la próxima factura/abono real). Comportamiento automático, en ambos casos recalculado **al postear** una factura o abono de proveedor con líneas de este lote (nunca al crearla en borrador):

- **Facturación firme**: se recalcula `Kg facturados (neto)` = Σ cantidad de líneas marcadas `mercas_is_firm_line` en facturas posteadas − lo mismo en abonos posteados, y `invoiced` pasa a `True` en cuanto `Kg facturados (neto) ≥ Kg recibidos` (puede requerir varias facturas parciales).
- **Liquidación por venta**: se recalcula `Importe facturado (neto)` de la misma forma (en importe, no en kg, y sobre todas las líneas, no solo las de suministro firme), y `invoiced` pasa a `True` solo cuando, además, el lote está `completed` (sin stock) y ese neto cubre el importe bruto de liquidación final. Un anticipo con stock pendiente nunca marca `invoiced = True` por sí solo.
- En ambos regímenes, un abono que reduzca el neto por debajo del objetivo puede volver a poner `invoiced` en `False`.

#### Anticipos en liquidación por venta

Un lote en liquidación por venta con stock disponible puede facturarse antes de agotarse (`invoiceable = True` aunque `completed = False`), usando una estimación. El importe es siempre el de lo realmente vendido neto de margen — el desecho no se paga nunca, con o sin anticipo. Cómo se reparte ese importe fijo entre cantidad/precio de línea depende del ajuste de empresa **Modo de liquidación** (`liquidation_mode`, pestaña Mercas > Contabilidad):

- **Precio medio (una línea)**, por defecto: la cantidad de la línea (vendido + desechado) reparte el importe fijo en un precio/kg menor, sin que el desecho aparezca por separado — igual que hace la liquidación final con `purchase_kg`.
  ```
  importe_bruto  = Importe vendido × (1 - Margen%)            (fijo, no depende del desecho)
  resuelto_kg    = Kg vendidos + Kg desechados                (solo para mostrar cantidad/precio en la línea)
  precio_kg      = importe_bruto / resuelto_kg
  ```
- **Precio medio + desecho aparte**: el importe fijo se reparte solo entre lo vendido (`Kg vendidos`, sin diluir por el desecho), y si hay algo desechado se añade una **segunda línea a precio 0** con esa cantidad — deja explícito en la propia factura que el desecho no se paga, en vez de solo bajar el precio/kg de forma no evidente.

Si está `completed`, se usa en su lugar el importe final (`supplier_amount`); la cantidad de la línea principal es `purchase_kg` en modo "Precio medio" o `Kg vendidos` en modo "desecho aparte" (con su línea a 0 igual que en el anticipo).

Al generar la factura (parcial o la liquidación final), la línea principal (más la de desecho, si aplica) usa ese importe bruto y, si el lote ya tiene facturas o abonos anteriores posteados, se añade **una línea de descuento por cada uno** ("(-) Anticipo ya facturado: FACT/... del DD/MM/YYYY"), igual que hace el estándar de Odoo con los anticipos de venta — así el importe neto de la nueva factura es siempre el bruto actual menos lo ya facturado, y el histórico completo de anticipos queda visible en el propio documento.

**Precio/kg proveedor editable**: además de fijar el margen (que recalcula el precio/kg), también se puede editar directamente el **Precio/kg proveedor** (en el lote y en el asistente de liquidación) — recalcula el margen equivalente (`mercas_margin` sigue siendo el único campo realmente persistido). Si el lote todavía no tiene nada vendido (`Importe vendido = 0`), no hay base sobre la que calcular un margen a partir de un precio: el cambio se ignora en silencio y el campo vuelve a mostrar su valor calculado (0).

Editar **cualquiera** de los dos campos (Margen o Precio/kg) recalcula los otros dos (margen, precio/kg e importe proveedor) al momento, en pantalla, sin esperar a guardar — en el lote, vía el `compute`/`onchange` del propio campo; en el asistente de liquidación, la línea (`stock.lot.invoice.wizard.line`) recalcula explícitamente los tres valores en sí misma en vez de depender del `related` a `stock.lot` y de vuelta, para que el importe también se actualice en el acto.

**Detalle de ventas en factura** (ajuste de empresa, desactivado por defecto): si está activo, la línea principal de venta de la factura incluye además, en su descripción, un desglose **acumulado** (todas las ventas del lote hasta la fecha, no solo las nuevas desde la última factura) con una línea de texto por cada movimiento de venta validado: `DD/MM/YYYY => Pedido => Cantidad UdM => Precio unitario símbolo_moneda` (p. ej. `05/08/2026 => S00012 => 100.00 kg => 3.50 €`; si la venta tiene calidad o calibre, se añaden al final: `… => 3.50 € => Extra · 03`, ver *Ventas — Calidad y calibre*; precio de venta al cliente de ese pedido, neto de descuento — no el precio/proveedor liquidado; UdM y moneda son las propias de la línea de venta, no las de la empresa). Es solo texto informativo: no crea líneas contables nuevas ni afecta al importe o cantidad facturados, así que no hace falta ningún control de "esta venta ya apareció en una factura anterior". No aplica a lotes en facturación firme (ahí no hay margen sobre ventas que desglosar).

Con el mismo ajuste activo, la línea de desecho del modo "Precio medio + desecho aparte" (ver arriba) también incluye su propio desglose acumulado, uno por cada regularización de desecho del lote (mismo criterio que `Kg desechados`: desechos formales y ajustes de inventario negativos en positivo, ajustes positivos en negativo): `DD/MM/YYYY => Cantidad UdM` (p. ej. `06/08/2026 => 10.00 kg`).

#### Paso de liquidación por venta a facturación firme

Un lote que ya tiene anticipos o liquidaciones por venta facturados puede pasar a facturación firme (lo cambia un Gestor de contabilidad en el campo del lote). La **primera** factura en firme de ese lote:

1. Incluye la línea de suministro habitual (`Kg recibidos - Kg facturados en firme` × precio de compra, sin tocar el precio unitario).
2. Si queda algún importe de liquidación por venta sin reconciliar (`Importe facturado (neto)` de líneas que no son de suministro firme), añade una única línea de descuento "(-) Anticipos pendientes de descontar" por ese importe.

Como esa línea de descuento también cuenta como "no es de suministro firme", el importe pendiente de reconciliar queda a cero justo después de postear esa factura — las siguientes facturas en firme de ese lote (si hace falta más de una, por recepciones parciales) ya no vuelven a comprobar ni añadir esa línea. El camino inverso (de facturación firme a liquidación por venta) no está permitido en cuanto hay facturación en firme posteada, así que nunca hace falta la reconciliación simétrica.

#### El asistente de liquidación: tres botones

- **Liquidar**: acción masiva, sin selección. Incluye lotes en facturación firme con saldo pendiente y lotes en liquidación por venta ya `completed`. Dejan fuera los anticipos.
- **Facturar adelanto**: solo sobre lotes **seleccionados** en liquidación por venta (completados o no). Rechaza con error si hay algún lote seleccionado en facturación firme.
- **Factura firme**: solo sobre lotes **seleccionados** con facturación firme activada. Rechaza con error si hay algún lote seleccionado que no la tenga activada.

Los anticipos y las facturas firme son siempre una selección explícita del usuario — nunca se generan por descuido desde "Liquidar".

La columna **Seleccionado** de la lista solo es editable en los lotes `invoiceable`: en liquidación por venta, cuando se ha vendido o desechado parte del material (hay importe bruto pendiente de facturar); en facturación firme, cuando el lote tiene kg recibidos pendientes de facturar. En el resto de lotes queda de solo lectura.

#### Pestaña General — Cantidades y Liquidación

| Campo | Descripción |
|---|---|
| **Kg comprados** | Suma de kg de las líneas de compra confirmadas (cantidad documentada/pedida). |
| **Kg recibidos** | *(solo facturación firme)* Kg recibidos físicamente (`stock.move.line` validados desde ubicación de proveedor a interna). |
| **Kg vendidos** | Suma de kg entregados en albaranes de venta (`stock.move.line` completados). |
| **Kg desechados** | Desechos formales más ajustes de inventario negativos, menos ajustes positivos (neto). |
| **Kg en almacén** | Campo estándar `product_qty` de Odoo (stock disponible). |
| **Importe vendido** | *(solo liquidación por venta)* Calculado desde los movimientos de salida: `qty × precio_unitario × (1 - descuento%)`. |
| **Margen (%)** | *(solo liquidación por venta)* Margen aplicable al lote: del partner si está informado, o el general de la empresa. Se asigna al crear el lote y puede modificarse manualmente (requiere grupo Gestor de Ventas). |
| **Importe proveedor** | *(solo liquidación por venta)* `Importe vendido × (1 - Margen%)` |
| **Precio/kg proveedor** | *(solo liquidación por venta)* `Importe proveedor / Kg comprados`. Editable: cambiarlo a mano recalcula el Margen (%) equivalente — ver *Anticipos en liquidación por venta*. |
| **Margen importe** | *(solo liquidación por venta)* `Importe vendido - Importe proveedor` |
| **Importe facturado (neto)** | *(solo liquidación por venta)* Facturas de proveedor posteadas menos abonos posteados que referencian este lote. |
| **Kg facturados (neto)** | *(solo facturación firme)* Kg de líneas marcadas `mercas_is_firm_line` en facturas de proveedor posteadas menos en abonos posteados. |
| **Facturado** | Ver arriba. Editable manualmente. |
| **Facturación firme** | Ver *Dos regímenes de facturación a proveedor*. Editable solo por Gestor de contabilidad y solo antes de tener facturación en firme. |

#### Campo Completado y Facturable

El campo booleano **Completado** (`completed`, almacenado) se activa automáticamente cuando `product_qty ≤ 0`.

El campo booleano **Facturable** (`invoiceable`, almacenado) unifica el criterio de entrada a la facturación de proveedor para ambos regímenes: `False` si ya está `invoiced`; si no, hay importe bruto de liquidación pendiente sobre lo vendido/desechado en liquidación por venta (con o sin stock — ver *Anticipos*), o `Kg recibidos > Kg facturados` en facturación firme.

#### Pestañas de trazabilidad

El formulario incluye pestañas con las líneas de compra, venta, facturas de proveedor, facturas de cliente y desechos asociados al lote, cada una con cantidad y subtotal totalizados al pie de la lista.

La pestaña **Ventas** muestra además, si alguna venta tiene calidad o calibre, la tabla **Ventas por calidad y calibre**: cantidad, importe y precio medio de lo entregado de cada combinación, con los mismos movimientos e importes que *Kg vendidos* e *Importe vendido*. Su lista tiene las columnas opcionales **Calidad** y **Calibre**.

#### Facturación de lotes a proveedor

El asistente (**Mercas > Liquidaciones**, ver *El asistente de liquidación: tres botones*) y el botón **Facturar lote** en el formulario individual llaman a `action_create_supplier_invoices`, que trata ambos regímenes en una misma pasada según el `mercas_firm_negotiation` de cada lote. No hay acción de facturación masiva desde la vista lista de lotes.

1. Filtra los lotes: `invoiceable = True` y con proveedor asignado.
2. Agrupa por proveedor y crea **una factura por proveedor** (puede mezclar lotes de ambos regímenes en el mismo documento). Por cada lote:
   - **Facturación firme**: una línea con cantidad = saldo pendiente (`Kg recibidos - Kg facturados en firme`) y precio = el de la línea de compra de origen (marcada `mercas_is_firm_line`), más, si es la primera factura en firme del lote y queda algo de liquidación por venta sin reconciliar, una línea de descuento (ver *Paso de liquidación por venta a facturación firme*).
   - **Liquidación por venta**: una línea con el importe bruto de liquidación (final si `completed`, estimado por anticipo si no — ver *Anticipos*), más una línea a precio 0 por el desecho si el **Modo de liquidación** de la empresa es "Precio medio + desecho aparte" y el lote tiene algo desechado, más, si hay facturas/abonos previos posteados de este lote, una línea de descuento por cada uno.
   - **Cajas:** la primera factura del lote (firme, adelanto o liquidación) incluye también las líneas de cajas de su compra pendientes de facturar (`_mercas_pending_box_invoice_lines`), enlazadas a su línea de pedido como en la factura estándar, así que se facturan una sola vez por cualquiera de los dos caminos.
   - Todas las líneas de un lote llevan descripción compuesta por el nombre del producto y, en segunda línea, `DD/MM/YYYY | Ref.pedido | Ref.proveedor | Núm.lote` (las de descuento llevan su propia referencia).
3. Actualiza el coste (`purchase_price`) en las líneas de venta relacionadas de los lotes de liquidación por venta ya **completados** (no en anticipos, para no propagar un coste todavía estimado), si el módulo `sale_margin` está instalado.
4. Confirma la factura automáticamente si **Confirmar factura proveedor automáticamente** está activo en la empresa — en cuyo caso `invoiced` se recalcula de inmediato (ver arriba); si no, se recalculará cuando alguien la postee manualmente.

El asistente de liquidación (**Mercas > Liquidaciones**) muestra, además de las columnas de venta/margen, la facturación firme, kg recibidos/facturados y el importe a facturar de cada lote (calculado según su régimen), y permite marcar **Mostrar todos** para ver también lotes aún no facturables.

#### Factura estándar del pedido de compra y facturación por lote

Una línea de compra con lote se factura **por el lote** (`purchase.order.line._mercas_is_invoiced_from_lot`) cuando el lote está en liquidación por venta, o cuando está en facturación firme pero ya tiene facturas hechas desde el lote (un adelanto antes de pasar a firme, o una factura firme del asistente): así se descuenta lo ya facturado y no se factura dos veces. El resto de líneas se facturan con la **factura estándar** del pedido:

- **Lotes en facturación firme** sin facturas desde el lote: la factura estándar (cantidad recibida × precio de compra) es la factura firme. Su línea lleva `mercas_is_firm_line`, así que cuenta en *Kg facturados (neto)* y el lote se marca como facturado al confirmarla.
- **Líneas sin lote**: cajas (si no se facturaron ya con el lote), productos sin trazabilidad y servicios.

*Crear factura* del pedido (`action_create_invoice`) y el autocompletado de la factura de proveedor desde el pedido (`_add_purchase_order_lines`) dejan fuera las líneas que se facturan por el lote, y las secciones que quedan vacías sin ellas (`_mercas_without_lot_lines`). Si en el pedido solo quedan esas líneas, *Crear factura* avisa de que se facturan desde los lotes.

#### Vista lista y búsqueda de lotes

- Columnas adicionales: **Proveedor**, **Tipo de compra** (informativo, oculta por defecto), **Facturación firme**, **Completado**, **Facturable** y **Facturado** (todas opcionales salvo las tres últimas).
- Filtros: **No facturados**, **Facturables** (cubre ambos regímenes), **Completado**, **Facturación firme**.
- Agrupación por **Proveedor**.
- Búsqueda por **Proveedor** como primera opción en la barra de búsqueda.

#### Corregir lote de una línea de venta, servida o pendiente

Si al vender se asigna por error el lote equivocado, el botón **Corregir lote** (icono junto al campo *Lote* en las líneas de pedido de venta, y también en la pestaña **Ventas** del formulario del lote) abre un asistente (`stock.lot.change.wizard`) que corrige, de una vez. Funciona **tanto si el albarán ya está validado como si todavía está pendiente de servir** (basta con que la línea de albarán ya tenga un lote asignado en la reserva, algo que ocurre automáticamente al confirmar el pedido gracias a `sale_order_lot_selection`): el icono aparece en cuanto hay un lote que corregir, no hace falta esperar a la entrega. Corregir antes de servir reasigna también la reserva de existencias (Odoo libera la cantidad reservada del lote antiguo y reserva la del nuevo automáticamente).

1. El lote de cada línea de albarán ligada a esa línea de venta (`stock.move.line.lot_id`), validada o pendiente — es lo que realmente recalcula `Kg vendidos`/`Importe vendido` (y por tanto la liquidación) de los dos lotes implicados una vez servida. Una línea de venta puede tener varias entregas (parciales/backorders); el asistente las lista todas y cada una se corrige por separado.
2. El campo **Lote** de la propia línea de venta.
3. El lote en la línea de la factura de cliente correspondiente, **solo si sigue en borrador** (no afecta importes, así que no hay problema en tocarla; si ya está contabilizada, no se toca).
4. `stock.move.restrict_lot_id` del movimiento de cada línea de albarán corregida, **solo si el módulo OCA `stock_restrict_lot` está instalado** (comprobación por `_fields`, sin dependencia dura).

El asistente no necesita tocar `stock.quant` a mano: escribir `lot_id` sobre una línea de albarán ya es suficiente en los dos casos, porque es comportamiento **nativo** de `stock.move.line.write()` (no código de `mercas_base`).

- Si la línea **ya está validada** (`done`), Odoo deshace el efecto físico del lote antiguo en origen y destino y aplica el del nuevo automáticamente — así que las existencias físicas por lote quedan también corregidas.
- Si la línea **todavía está pendiente de servir**, Odoo resincroniza la cantidad *reservada* del lote antiguo al nuevo (libera la reserva del uno, reserva el otro): no hay stock físico que mover todavía.

Deja constancia del cambio en el chatter de los dos lotes implicados (origen y destino).

**No permitido si la liquidación por venta ya está facturada por completo**: si el lote de origen o el de destino están en régimen de liquidación por venta (`mercas_firm_negotiation = False`) y tienen `invoiced = True`, el asistente rechaza el cambio — corregir a estas alturas descuadraría una liquidación ya cerrada; hace falta una corrección contable manual aparte. Un anticipo facturado (`net_invoiced_amount`/`net_invoiced_kg` > 0 sin `invoiced = True`) **no bloquea**, porque la liquidación final todavía no está fijada. Los lotes en **facturación firme** tampoco bloquean aunque estén `invoiced = True`, porque ese importe es responsabilidad nuestra frente al proveedor y no depende de a qué venta se atribuya el lote.

Solo visible/ejecutable para el grupo **Mercas: Corregir lotes** (`mercas_base.group_correct_lots`); es un grupo aparte del de Contabilidad, pensado para quien gestione la trazabilidad (p. ej. un responsable de almacén), no necesariamente con acceso a Ventas o Contabilidad — la escritura del lote de la línea de venta y de la factura de cliente en borrador se hace internamente con permisos elevados para no obligar a dar esos accesos aparte.

### Contactos — Resumen de cajas

Cuando un contacto ya tiene ubicación de stock propia como cliente y/o como proveedor (ver *Ventas — Ubicación por cliente* y *Compras — Ubicación por proveedor*), su ficha muestra un smart button **Cajas** con la cantidad total de envases presentes en esas ubicaciones. Solo se tienen en cuenta:

- Las ubicaciones dedicadas del contacto (`property_stock_customer` / `property_stock_supplier`); si alguna de ellas todavía es la ubicación genérica configurada en la empresa (es decir, el contacto nunca ha comprado o vendido nada), se ignora.
- Los productos marcados como caja/envase (`product.is_box`).

El botón permanece oculto solo si el contacto no tiene ubicación dedicada o no hay ningún producto marcado como caja/envase (`mercas_has_box_location`); se muestra igualmente aunque las existencias actuales sean cero. Al pulsarlo se abre un listado de `stock.quant` agrupado por producto y ubicación.

Junto a él hay siempre dos botones más, sin depender de que el contacto tenga ya ubicación propia:

- **Entregar cajas** (`action_mercas_open_box_delivery`): abre un pedido de venta nuevo con este contacto como cliente — mismo destino final que el botón **Entrega cajas** de un pedido de compra, pero sin partir de una compra concreta.
- **Devolver cajas** (`action_mercas_open_box_return`): abre un pedido de compra nuevo con este contacto como proveedor — mismo destino final que el botón **Devolución cajas** de un pedido de venta, pero sin partir de una venta concreta.

Ambos exigen que exista al menos un producto marcado como caja/envase (mismo guard que los botones de compra/venta); el pedido se crea vacío y el usuario añade las líneas de caja a mano.

## Parametrización (Empresa > pestaña Mercas)

### Almacén
| Campo | Descripción |
|---|---|
| **Almacén clientes** | Ubicación padre bajo la que se crean las sub-ubicaciones por cliente. Por defecto: `stock.stock_location_customers`. |
| **Almacén proveedores** | Ubicación padre bajo la que se crean las sub-ubicaciones por proveedor. Por defecto: `stock.stock_location_suppliers`. |

### Compras
| Campo | Descripción |
|---|---|
| **Purchase lot auto** | Activa la creación automática de lotes al confirmar pedidos de compra. |
| **Columna país origen** | Muestra la columna de país de origen en las líneas de pedido de compra. |
| **Columna provincia origen** | Muestra la columna de provincia de origen en las líneas de pedido de compra. |
| **Filtro origen** | Restringe la selección de país a los marcados como Origen Mercas, con todas sus provincias. |

### Contabilidad
| Campo | Descripción |
|---|---|
| **Diario de compensación** | Diario de tipo "Operaciones varias" para los asientos de compensación. |
| **Diario de autofacturas** | Diario de compras con autofacturación de las facturas de los proveedores con autofacturación. Se crea y selecciona al instalar el módulo. |
| **Margen Mercas (%)** | Margen general aplicado a los lotes cuando el partner no tiene margen propio. |
| **Confirmar factura proveedor automáticamente** | Si está activo, las facturas de liquidación de lotes se confirman al generarse. |
| **Modo de liquidación** | "Precio medio (una línea)" o "Precio medio + desecho aparte". Solo afecta a lotes en liquidación por venta (no a facturación firme) — ver *Anticipos en liquidación por venta*. |
| **Detalle de ventas en factura** | Si está activo, añade a la descripción de la línea de venta un desglose acumulado (fecha, pedido, cantidad, precio y, si los tiene, calidad y calibre) de cada venta del lote, y a la línea de desecho (modo "desecho aparte") un desglose acumulado (fecha, cantidad) de cada regularización. Solo texto informativo — ver *Anticipos en liquidación por venta*. |

## Menú Mercas

El módulo crea un menú raíz **Mercas** con accesos directos a las pantallas estándar más usadas y a las específicas del módulo, en este orden: **Ventas · Compras · Contactos · Productos · Lotes · Facturas · Liquidaciones**.

| Menú | Contenido |
|---|---|
| **Ventas** / **Compras** | Pedidos de venta / de compra (acciones estándar de Odoo). |
| **Contactos** | Contactos (acción estándar). |
| **Productos** | Plantillas de producto (acción estándar). Incluye el filtro **Cajas** en la vista de búsqueda (`is_box = True`) para localizar los productos marcados como caja/envase. |
| **Lotes** | Lista de lotes de stock, filtrada por defecto a los no facturados. |
| **Facturas** | **Facturas de cliente**, **Facturas rectificativas**, **Facturas de proveedor** y **Reembolsos** — mismas etiquetas que usa el estándar de Odoo para estas acciones. |
| **Liquidaciones** | Asistente de facturación de lotes a proveedor. Visible solo para el grupo **Contabilidad/Gestor de contabilidad** (`account.group_account_manager`). |

Las cifras de **Dirección** (ventas y compras en importe y kg, mermas, deuda y cobros, comparados con otros periodos) no están en este menú sino en la aplicación **Tableros**, en el grupo **Mercas** (*Tableros › Tableros › Mercas*), del módulo `mercas_dashboard`. Las ven los usuarios del grupo **Mercas: Dirección** (`group_mercas_management`).

El **resumen de Dirección por correo** (`mercas.management.dashboard`) sigue en este módulo: se envía cada tarde a los usuarios con *Resumen de Dirección por correo* y, en el momento, con **Enviar el resumen ahora** en la pestaña *Mercas* de la compañía. Como los tableros, cuenta solo los productos de familias *Mercancía de mercado* (o sin familia) y las **cajas aparte** (cajas e importe vendidas o entregadas, y compradas o devueltas); los productos de otras familias no entran. Lo dice en su cabecera.

## Instalación

El `post_init_hook` activa automáticamente, como si un usuario marcase las casillas en *Inventario > Configuración > Ajustes*, las opciones: ubicaciones de almacenamiento, números de serie y lote, variantes de producto, unidades de medida y embalajes, firma en las órdenes de entrega y paquetes. Las **fechas de caducidad** (*Inventario > Configuración > Ajustes*) quedan activadas porque el módulo depende de `product_expiry`, que es lo que instala esa opción; cada producto decide si las usa con su casilla *Fechas de caducidad*. No requiere configuración manual adicional tras instalar el módulo, salvo, para imprimir en PDF (albarán, factura, packing list), que el parámetro del sistema `report.url` apunte al propio servidor tal como lo ve wkhtmltopdf (en local, `http://127.0.0.1:8069`): sin él se usa `web.base.url`, y si no es accesible desde el servidor los PDF salen sin estilos o no se generan. Al instalar o actualizar, además, cada compañía con plan contable recibe su diario de autofacturas, seleccionado en la empresa (ver *Contabilidad — Autofacturación de proveedores*).

## Notas técnicas

- **Secciones y cajas en ventas y compras:** la lógica común (secciones PRODUCTOS/Envases, una línea de caja por línea de producto y la renumeración) está en el mixin abstracto `mercas.box.order.mixin` (`models/mercas_box_order_mixin.py`). `sale.order` y `purchase.order` solo indican el campo que enlaza la caja con su línea (`_mercas_box_link_field`), el de cantidad (`_mercas_box_qty_field`) y los valores extra de las secciones (`_mercas_section_vals`).
- **Cálculos del lote:** `_mercas_posted_net` (suma con signo de las líneas de facturas y abonos de proveedor publicados), `_mercas_sale_move_lines`, `_mercas_scrap_move_lines` y `_mercas_confirmed_purchase_lines` reúnen los criterios que comparten los campos calculados, las facturas y el asistente. El precio neto de una línea de venta es `sale.order.line._mercas_net_price`.
- **Tests:** `tests/` cubre liquidación y anticipos, factura estándar sin líneas de lote, aviso de líneas vacías, autofacturación (`test_self_billing.py`), cajas, clasificación, etiquetas, cambio de lote, autocompletar de la factura, palets y packing list (`test_mercas_pallets.py`) y pesos bruto, tara y neto en pedidos, factura y albarán (`test_mercas_weights.py`). Se pasan con `--test-tags /mercas_base` sobre una base con el módulo instalado (por ejemplo `test_mercas_touch19`).

## Dependencias

### Odoo
- `purchase`
- `stock`
- `account`
- `sale_stock`
- `sale_management` — aplicación Ventas (menús, plantillas de presupuesto y productos opcionales)
- `purchase_stock` — recepciones de los pedidos de compra en el autocompletar de la factura de proveedor
- `contacts`
- `bus` — aviso en tiempo real de edición concurrente en pedidos de venta
- `product` — asistente de impresión de etiquetas (reutiliza `product.label.layout`)
- `product_expiry` — fechas de caducidad de los lotes

### OCA
- `purchase_lot` — campo `lot_id` en líneas de pedido de compra
- `sale_order_lot_selection` — selección de lote en líneas de venta
- `stock_picking_report_valued` — albarán valorado, con las cajas y los pesos de cada línea

### OCA opcionales
- `sale_financial_risk` — control de riesgo financiero en ventas
- `account_financial_risk` — cálculo de riesgo financiero por partner
- `stock_restrict_lot` — si está instalado, el asistente de corrección de lote también actualiza `stock.move.restrict_lot_id` al corregir

### Odoo opcionales
- `sale_margin` — actualización del precio de coste en líneas de venta al generar facturas de lote

## Compatibilidad

Odoo **20.0 Community**
