# España - Contribución de envases (RAP envases) · `l10n_es_envases`

Módulo para Odoo 20 Community que registra **el envase de cada producto** mediante tipos de envase reutilizables (material, clase y kg), añade la
**contribución al SCRAP de envases** como líneas diferenciadas en pedidos de venta y facturas, imprime el número del
**Registro de Productores de Producto** y saca los datos de la **declaración anual** de envases.

Es independiente de `l10n_es_ecotasa` (RAEE y pilas) y sigue su misma filosofía. Los dos se pueden instalar juntos.

> El contenido normativo de este documento es **informativo**. Valídalo con tu SCRAP o con un asesor antes de aplicarlo.

## 1. La responsabilidad ampliada del productor de envases

- **RAP** es la Responsabilidad Ampliada del Productor: quien pone un producto en el mercado paga la gestión de sus
  residuos (Ley 7/2022). Para los envases la desarrolla el **RD 1055/2022**, de envases y residuos de envases.
- **El importador es productor de producto.** Lo es quien envasa y también quien se dedica a la importación o a la
  adquisición en otros Estados de la UE de productos envasados para ponerlos en el mercado español (art. 2.t). Si
  importas luminarias en su caja, eres productor de los envases de esas luminarias.
- **Clases de envase.** Domésticos (acaban en los hogares), comerciales (en comercios, oficinas, servicios…) e
  industriales (en fábricas y almacenes). Los productores que antes no tenían obligación (los de envases comerciales e
  industriales) debían constituir o adherirse a su sistema antes del 31 de diciembre de 2024 (disposición transitoria
  tercera). Cada tipo se gestiona por su SCRAP: Ecoembes para los domésticos, y Cartón Circular u otros para los
  comerciales e industriales.
- **Obligaciones del productor:**
  - inscribirse en el **Registro de Productores de Producto, sección envases**, que le asigna un número (formato
    `ENV/año/número`);
  - adherirse a un SCRAP (o montar un sistema individual) y pagarle la contribución;
  - **declarar cada año, antes del 31 de marzo**, los envases del año anterior (art. 16): kg por material y unidades,
    por categoría de envase y sistema, distinguiendo los de un solo uso de los reutilizables (anexo IV). Por debajo de
    15 toneladas al año la declaración es simplificada. Los SCRAP suelen pedir su propia declaración antes (28 de
    febrero).
- **Nº de registro en las facturas (art. 15.3).** El número debe figurar en las facturas y en la documentación de las
  transacciones de productos envasados, desde la puesta en el mercado hasta el punto de venta o el usuario final.
- **Contribución diferenciada (art. 23.5).** En las facturas de productos puestos en el mercado a través de un SCRAP,
  la contribución de envases debe figurar **claramente diferenciada** del resto de conceptos y **no puede incluirse en
  el precio unitario**. Si no consta, se presume que no se ha pagado. A petición del cliente se puede dar el detalle
  producto a producto. Hay que conservar la información de la contribución anual por tipo de envase cinco años.
- **IVA.** La contribución repercutida forma parte de la contraprestación (art. 78 LIVA) y lleva el IVA del producto al
  que acompaña.
- **Impuesto especial sobre envases de plástico no reutilizables (Ley 7/2022, arts. 67 a 83).** Es otro tributo, de
  0,45 €/kg de plástico no reciclado. En la importación lo liquida la aduana en el DUA; el modelo 592 es para
  fabricantes y adquirentes intracomunitarios. Este módulo no lo calcula ni lo factura, pero da los **kg de plástico no
  reciclado** vendidos para cuadrarlos con lo pagado en aduana.
- **Reglamento (UE) 2025/40 de envases (PPWR).** Se aplica con carácter general desde agosto de 2026 y España lo está
  adaptando. Cambiará el etiquetado, el contenido reciclado y la armonización de la RAP, pero el dato de partida (kg de
  cada material del envase de cada producto) sigue siendo el mismo.

## 2. Diseño

- **Categorías de envase** (Facturación > Configuración > Envases > Categorías de envases): cada línea de tarifa del
  SCRAP, con código, material, clase de envase (doméstico, comercial o industrial), reutilizable, SCRAP, cálculo **por
  kg** o **por unidad** y tarifas con fecha de inicio.
- **Tipos de envase** (Facturación > Configuración > Envases > Tipos de envase), con la misma filosofía que los tipos de
  ecotasa: el envase se define **una vez** y lo comparten todos los productos que lo usan (por ejemplo, «Caja downlight
  pequeño»). Cada tipo tiene una línea por elemento (caja, bolsa, relleno, palé…), con su categoría, **kg por unidad de
  producto**, **unidades de envase por unidad de producto** y **% de plástico reciclado**. Un cambio en el tipo afecta a
  todos sus productos (en documentos que aún se recalculan), y el botón **Productos** muestra cuáles lo usan.
  - Un envase compartido se reparte: una caja exterior de 10 unidades de 2 kg son 0,2 kg y 0,1 unidades por producto.
  - **% de plástico reciclado** (solo en elementos de plástico): sirve para el impuesto especial sobre envases de
    plástico no reutilizables (Ley 7/2022), que grava solo el plástico no reciclado. Con él la declaración calcula los
    **kg de plástico no reciclado** vendidos. **No cambia la contribución al SCRAP**, que va por los kg totales. Como
    importador ese impuesto lo pagas en aduana con el DUA, según lo que declara el proveedor: el dato sirve para
    cuadrar lo pagado en aduana con lo vendido o para justificar el reciclado. Si no haces ese cuadre, déjalo en 0.
- **En el producto** solo se elige el **Tipo de envase**, junto a los tipos de ecotasa (solo en productos de tipo
  bienes). El filtro «Bienes sin tipo de envase» de la lista de productos ayuda a completarlos.
  - **Variantes:** cada variante puede tener su **Tipo de envase de la variante**, que manda sobre el del producto. Así
    cada tamaño puede llevar su caja.
  - Los servicios y los combos nunca llevan envases.
- **Producto «Contribución envases»** (`ENVASES`): servicio global (sin compañía) que se crea al instalar el módulo y se
  elige en Facturación > Ajustes > Envases (RAP). Es un **ajuste de instancia**, común a todas las compañías.
- **Nº RPP envases**: por compañía, en el mismo bloque de ajustes. Se imprime en presupuestos y facturas, y **sin él no
  se puede validar** una factura de cliente con productos envasados en España.
- **Líneas automáticas.** Al guardar un pedido o una factura de cliente se añaden al final líneas del producto
  «Contribución envases», una por **categoría y conjunto de impuestos**: la cantidad son los kg (o las unidades) de
  envase y el precio la tarifa vigente. Llevan los impuestos de las líneas de producto a las que acompañan. Siempre van
  como línea aparte, porque el art. 23.5 no permite incluir la contribución en el precio.
- **Cuándo aplica:** compañía española, entrega en España (dirección de entrega o, si no hay, la del cliente) y, en
  facturas, solo facturas y rectificativas de cliente. Fuera de España no se ponen en el mercado español y no hay
  contribución.
- **Detalle en la línea:** cada línea de producto muestra en el PDF la contribución de envases por unidad («Envases:
  0,07 € / ud.»), lo que cubre el detalle producto a producto que puede pedir el cliente.

## 3. Uso

1. Crea las categorías con las tarifas de tu SCRAP (por ejemplo, «Papel y cartón comercial», por kg).
2. Crea los **tipos de envase** que usan tus productos, con sus elementos. Lo más rápido es sacarlos de la ficha técnica
   o del packing list del proveedor.
3. Elige el tipo en cada producto (o en la variante, si su envase es distinto).
4. Indica el **Nº RPP envases** en los ajustes de cada compañía.
5. Trabaja como siempre. Las líneas de envases se recalculan al guardar:
   - **Presupuestos y pedidos confirmados no bloqueados:** las líneas se actualizan en el sitio, sin borrarlas, para
     no romper el enlace con las facturas. Si una ya facturada sobra, se deja con cantidad 0. Botón **Recalcular
     envases** para forzarlo.
   - **Facturas en borrador:** se recalculan al guardar y siempre al validar.
   - **Facturación de pedidos:** la factura calcula sus envases a partir de sus propias líneas de producto (facturación
     parcial o por entregas incluida) y los enlaza con las líneas de envases del pedido.
   - **Rectificativas:** usan la tarifa de la factura original y restan en la declaración.
6. **Declaración** (Facturación > Informes > Declaración de envases): kg, unidades, kg de plástico no reciclado y
   contribución de las facturas validadas, por clase de envase, material y año (también se puede agrupar por tipo de
   envase). Por defecto filtra el mercado español;
   los envases enviados a la UE o exportados se ven aparte. Se genera al validar la factura y se borra al pasarla a
   borrador. Si completas la composición de productos ya facturados, el método
   `action_l10n_es_envases_update_declaration` de las facturas la regenera.

## 4. Convivencia con `l10n_es_ecotasa`

- Las líneas de ecotasa van primero y las de envases después, con secuencias estables al volver a guardar.
- Mientras un módulo escribe sus líneas, el otro no recalcula: las líneas automáticas de uno no cambian las del otro.
- El peso neto de la ecotasa (sin embalaje) y el envase de este módulo son datos distintos y no se mezclan.

## 5. Qué no hace

- No calcula ni factura el impuesto sobre envases de plástico, ni genera el modelo 592.
- No exporta en el formato de ningún SCRAP ni del MITECO: el informe da los totales para rellenarlo.
- No gestiona envases reutilizables con depósito o retorno, ni envases de servicio.
- No tiene en cuenta compras ni existencias: declara lo facturado, que es lo puesto en el mercado si vendes lo que
  importas.

## 6. Pruebas

```bash
odoo-bin -c odoo.conf -d test_db -i l10n_es,l10n_es_envases --test-enable --test-tags /l10n_es_envases --stop-after-init
```

13 pruebas: producto y parámetro, líneas por kg y por unidad, servicios, entregas fuera de España, facturación parcial,
rectificativa y declaración, Nº RPP, tipos compartidos y variantes, restricciones, tarifa sin vigencia, formulario y pedido confirmado,
ajustes de instancia y convivencia con la ecotasa (se omite si no está instalada).
