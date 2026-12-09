# España - Ecotasa (RAEE y pilas) · `l10n_es_ecotasa`

Módulo para Odoo 20 Community que añade la **ecotasa RAEE y de pilas y baterías** (contribución al SCRAP) a los pedidos de venta y a las
facturas como líneas de un producto ECOTASA, la desglosa en el PDF y saca los datos de la declaración periódica al SCRAP.

> El contenido normativo de este documento es **informativo**. Valídalo con tu SCRAP o con un asesor antes de aplicarlo.

## 1. Qué es la ecotasa en España

- **No es un impuesto.** Es la contribución que el productor paga a su sistema colectivo (SCRAP: Ambilamp, Ecolum…)
  por la responsabilidad ampliada del productor de aparatos eléctricos y electrónicos (RD 110/2015, de RAEE). La tarifa
  la fija cada SCRAP, por unidad o por kg, y cambia cada año.
- **El importador es productor.** Quien pone en el mercado español un aparato fabricado fuera de España es productor
  (RD 110/2015, art. 3 h). Por eso tiene que:
  - inscribirse en el **RII-AEE** (Registro Integrado Industrial, sección de productores de AEE) antes de vender;
  - adherirse a un SCRAP;
  - declarar las unidades y los kg puestos en el mercado español, por categoría y por canal (doméstico o profesional).
- **Nº RII-AEE en las facturas (art. 9).** El productor debe incluir su número de identificación del RII-AEE en todas
  las facturas o documentos de sus ventas de AEE a distribuidores, en un formato compatible con Facturae. En la venta a
  distancia debe figurar también en la web y en la factura al usuario. Además, debe constar de forma visible en la
  documentación de importación (art. 57.1.b). El número es de cada empresa (persona jurídica).
- **Categorías del anexo III** (ámbito abierto desde el 15/08/2018):
  - **3:** lámparas.
  - **4:** grandes aparatos (alguna dimensión exterior de más de 50 cm).
  - **5:** pequeños aparatos (ninguna dimensión exterior de más de 50 cm).
  - Las luminarias van a la 4 o a la 5 según su tamaño. Las lámparas reemplazables que se suministran con la luminaria
    se declaran aparte, en la 3.
  - El canal doméstico y el profesional tienen tarifas distintas.
- **IVA.** Si la ecotasa se repercute al cliente, forma parte de la contraprestación (art. 78 LIVA) y lleva el IVA del
  producto al que acompaña.
- **Desglose y consumidores finales (art. 7.4).** El productor puede informar a los **compradores finales** del coste de
  gestión de los RAEE, pero esa información **no puede formar parte de la factura o del ticket**: solo por la web,
  carteles, folletos… Para compradores profesionales (distribuidores, instaladores, empresas) el RD no pone ese límite y
  es práctica habitual repercutirla en línea aparte. La Directiva 2012/19/UE (art. 14) permite mostrar el coste, pero no
  obliga a hacerlo.
- **Peso declarado (art. 3 s).** Es el peso del aparato **sin embalaje**, sin instrucciones ni manuales, sin accesorios
  que no hagan falta para usarlo y **sin pilas o baterías extraíbles** (que se declaran en su propio flujo).
- **Declaración trimestral (art. 8.4 y anexo VI).** Cada trimestre se comunica al RII (normalmente a través del SCRAP)
  lo puesto en el mercado por categoría o subcategoría, tipo de aparato, uso doméstico o profesional y origen (importado,
  exportado…), en unidades y peso. Los datos solo se corrigen con declaraciones complementarias dentro del mismo año
  (art. 8.6).
- **Comercialización gratuita.** El RD define la comercialización como el suministro «remunerado o gratuito»: las
  **muestras** y las **reposiciones en garantía** que salen al mercado español también cuentan.
- **Solo ventas en España.** En exportaciones y entregas intracomunitarias no hay ecotasa española: el producto se pone en
  el mercado de otro país, con sus propias obligaciones.
- **Pilas y baterías.** Quien pone en el mercado aparatos que las incorporan (luminarias de emergencia y solares, mandos,
  alarmas…) también es productor de pilas: se inscribe en la sección de productores de pilas del registro, se adhiere
  a un sistema colectivo de pilas y le paga su contribución. El mecanismo es el mismo que en RAEE: tarifa por unidad o
  por kg, declarada por categoría.
  - Sigue vigente el **RD 106/2008**, en lo compatible con el **Reglamento (UE) 2023/1542**, que clasifica las baterías en
    portátiles, de medios de transporte ligeros (LMT), de arranque, iluminación y encendido (SLI), industriales y de
    vehículo eléctrico. Las luminarias suelen llevar baterías portátiles.
  - Está en tramitación un **nuevo real decreto de pilas y baterías** que adapta el reglamento y deroga el RD 106/2008
    (información pública terminada el 3/9/2026). Revisa este apartado cuando se apruebe.
- **Código LER.** Identifica el residuo en la Lista Europea de Residuos. En RAEE se usa el código LER-RAEE del anexo VIII
  del RD 110/2015 (p. ej. 20 01 36-52, pequeños aparatos domésticos); en pilas, p. ej. 20 01 34 (pilas portátiles sin
  plomo, níquel-cadmio ni mercurio). Al productor no le hace falta para facturar; en el módulo es informativo.

## 2. Qué hace el módulo

1. Registra qué productos están sujetos a ecotasa, en qué categoría y por qué importe (tarifas por fecha), en dos
   flujos: **RAEE** y **pilas y baterías**. Un producto puede llevar los dos, con su peso neto RAEE y el número y peso
   de sus baterías.
2. Según el cliente, la ecotasa va **en línea aparte** o **incluida en el precio**:
   - **En línea aparte** (por defecto, clientes con NIF): añade al **pedido de venta** y a la **factura** las líneas del
     producto ECOTASA, al final del documento y con el IVA de las líneas a las que acompañan, y el PDF muestra debajo de
     cada línea de producto su ecotasa por unidad: «Ecotasa: X € / ud» (la suma de los dos flujos). Se pone «Ecotasa» y
     no «Incluye ecotasa» porque el importe no está dentro del precio de esa línea, sino en las líneas del final.
   - **Incluida en el precio** (por defecto, clientes sin NIF, es decir, compradores finales, por el art. 7.4): no se
     añaden líneas ni se imprime nada; el precio del producto ya debe incluirla.
3. Imprime el **nº RII-AEE de la compañía** en presupuestos y facturas, y no deja validar una factura con aparatos
   entregados en España si la compañía no lo tiene (art. 9).
4. Da los datos de la **declaración trimestral**: unidades y kg por destino (mercado español, UE o exportación), flujo,
   categoría y trimestre, sacados de las líneas de producto facturadas, con las rectificativas restando. Así cubre
   también a los clientes con la ecotasa incluida y las ventas fuera de España.

**Ejemplo.** Tarifas: categoría 5 doméstica a 0,50 €/ud y categoría 3 a 0,20 €/ud. La luminaria tiene como *Tipo de
ecotasa* la categoría 5 y la lámpara, la 3. Un pedido de 10 luminarias y 20 lámparas con IVA del 21 % queda así:

| Línea | Cantidad | Precio | Importe | IVA |
|---|---:|---:|---:|---|
| Luminaria | 10 | 100,00 | 1.000,00 | 21 % |
| Lámpara | 20 | 5,00 | 100,00 | 21 % |
| Ecotasa RAEE – Cat. 3 Doméstico (unidades) | 20 | 0,20 | 4,00 | 21 % |
| Ecotasa RAEE – Cat. 5 Doméstico (unidades) | 10 | 0,50 | 5,00 | 21 % |

Base imponible 1.109,00 €, IVA (21 %) 232,89 €, total 1.341,89 €. Debajo de la luminaria, el PDF dice «Ecotasa: 0,50 €
/ ud», y debajo de la lámpara, «Ecotasa: 0,20 € / ud».

Si la luminaria fuera de emergencia, con batería de la categoría «P1 Pilas portátiles» a 0,05 €/ud, saldría además la
línea «Ecotasa pilas – Cat. P1 Doméstico (unidades)» de 10 × 0,05 = 0,50 €, y el PDF diría «Ecotasa: 0,55 € / ud».

Al mismo pedido para un particular sin NIF no se le añaden las dos líneas de ecotasa: el precio de la luminaria y de la
lámpara ya debe incluirla. En la declaración cuentan igual: 10 unidades de la categoría 5 y 20 de la 3.

Las líneas se agrupan por **categoría y conjunto de impuestos**: si dos luminarias llevan IVA distinto, salen líneas de
ecotasa separadas, cada una con su IVA. En una categoría **por kg**, la cantidad de la línea son los kg totales y el
precio, los €/kg.

## 3. Configuración, paso a paso

1. **Producto ECOTASA.** Se crea al instalar («Ecotasa RAEE», referencia ECOTASA, servicio, sin compañía y sin
   impuestos). Configura en él, para cada compañía, la **cuenta de ingresos**: se recomienda una cuenta 70x específica
   (por ejemplo, 705 «Prestaciones de servicios – ecotasa») para cuadrar la contabilidad con la declaración. No le pongas
   impuestos: las líneas de ecotasa usan los de la línea a la que acompañan.
2. **Ajustes.** En *Facturación → Configuración → Ajustes*, bloque **Ecotasa (RAEE)**:
   - **Producto ecotasa:** se puede cambiar por otro producto (de servicio). Las líneas nuevas usarán el nuevo. Es un
     ajuste **de instancia** (parámetro `l10n_es_ecotasa.product_id`), igual para todas las compañías.
   - **Nº RII-AEE:** el número de productor **de la compañía** activa, que se imprime al pie de presupuestos y facturas.
     Es obligatorio para validar facturas con aparatos entregados en España.
3. **Categorías y tarifas.** En *Facturación → Configuración → Ecotasa → Categorías de ecotasa* (solo administradores de
   contabilidad), crea una categoría por cada combinación del SCRAP (p. ej. «5.1 Pequeños aparatos – doméstico» o «P1
   Pilas portátiles»), con su **flujo** (RAEE o pilas y baterías), el **tipo de batería** (en pilas), el **código LER**
   (informativo), el canal, el tipo de cálculo (por unidad o por kg), el SCRAP y sus tarifas con la fecha desde la que
   valen. Cada año se
   añade la tarifa nueva con su fecha; las anteriores se conservan para los documentos antiguos y las rectificativas.
4. **Clientes.** En la ficha del cliente, pestaña *Ventas y compras*, el campo **Ecotasa en documentos**:
   - **Automático** (por defecto): en línea aparte si el cliente tiene NIF; incluida en el precio si no lo tiene.
   - **Línea aparte** o **Incluida en el precio**: para forzarlo, p. ej. un profesional sin NIF registrado.
   - Se toma de la empresa del contacto (campo comercial).
5. **Tipo de ecotasa de cada producto.** En la ficha del producto, debajo de los impuestos de venta, hay dos
   desplegables, cada uno limitado a las categorías de su flujo (vacíos si no lleva ecotasa):
   - **Tipo de ecotasa RAEE**: el aparato.
   - **Tipo de ecotasa pilas**: las pilas o baterías que incorpora.
   - **Peso neto RAEE:** el peso declarable del aparato (sin embalaje ni baterías extraíbles, art. 3 s). Si se deja
     vacío se usa el **peso** del producto.
   - **Baterías por unidad** y **peso por batería:** para el flujo de pilas. Vacíos: 1 batería y el **peso** del
     producto.
   - Cada unidad vendida es una unidad declarable de RAEE y tantas unidades de pilas como baterías lleve.
   - Solo los productos de tipo **Bienes** llevan ecotasa: en servicios y combos estos campos no se ven y, si un
     producto conserva un tipo de cuando era un bien, se ignora.
   - En las categorías **por kg** hace falta un peso (el neto o, si no, el del producto).
   - **Variantes:** en la ficha de la variante están además **Tipo de ecotasa RAEE de la variante** y **Tipo de ecotasa
     pilas de la variante**. En cada flujo, si la variante tiene valor manda el suyo; si está vacío, se usa el del
     producto. Así un modelo puede ir a la 4 o a la 5 según el tamaño, o llevar batería solo en una versión.

## 4. Uso

### Pedido y factura

- Al guardar un presupuesto o una factura de cliente en borrador, el módulo borra las líneas de ecotasa y las vuelve a
  crear a partir de las líneas de producto. Se recalcula al cambiar líneas, cliente, dirección de entrega, fecha, moneda,
  compañía o posición fiscal, y con el botón **Recalcular ecotasa** de la cabecera.
- Solo se aplica si la compañía es española y la dirección de entrega (o, si no hay, el cliente) es de España. En
  facturas, solo en facturas y rectificativas de cliente. Si deja de cumplirse, las líneas de ecotasa desaparecen.
- La tarifa es la vigente en la fecha del pedido o en la fecha de la factura (hoy, si no tiene). Si una categoría no tiene
  tarifa para esa fecha, Odoo avisa y no deja guardar.
- Las líneas de ecotasa no se pueden editar (producto, cantidad, precio e impuestos en solo lectura). **Si se borra una,
  vuelve a aparecer al guardar.**
- Antes de validar una factura se recalcula siempre su ecotasa, para no validar nunca una factura con la ecotasa
  desactualizada. Tampoco se valida sin el nº RII-AEE de la compañía si lleva aparatos entregados en España.
- En **pedidos confirmados** (no bloqueados) la ecotasa se sigue recalculando, p. ej. al añadir una línea: las líneas de
  ecotasa se actualizan en el sitio, sin cambiar el precio de lo ya facturado, para no perder su enlace con las facturas.
  En pedidos bloqueados y en facturas validadas no se recalcula nada.
- Si la moneda del documento no es el euro, la tarifa se convierte con el cambio de la fecha de la tarifa.
- La columna opcional **Ecotasa / ud** de las líneas y el campo **Ecotasa incluida** (pestaña *Otra información*) son
  informativos.

### Entregas y facturas parciales

Las líneas de ecotasa del pedido **no pasan a la factura tal cual**: la factura calcula su propia ecotasa a partir de sus
líneas de producto, así que cuadra con lo que se factura en cada entrega. Cada línea de ecotasa de la factura queda
enlazada a la línea de ecotasa del pedido de la misma categoría, y así el pedido ve su ecotasa facturada y no se queda
«a facturar». Con varios pedidos en una factura, cada pedido tiene sus propias líneas de ecotasa. Una factura sin pedido
lleva sus líneas de ecotasa sin enlace.

### Rectificativas

Una rectificativa usa la tarifa de la factura que rectifica (su fecha de factura). En la declaración, sus unidades, kg e
importe restan.

### Informe de declaración

*Facturación → Informes → Declaración ecotasa*: al validar una factura o rectificativa de cliente se guardan, por cada
línea de producto y categoría, sus unidades y kg declarables (se borran si la factura vuelve a borrador). En tabla
dinámica y lista, agrupadas por **destino**, flujo, categoría y trimestre de la fecha de factura:

- **Destino:** *Mercado español* (con ecotasa, en línea aparte o incluida), *Entrega a la UE* y *Exportación* (sin
  ecotasa, se declaran como exportados) o *Sin país* (revísalas).
- **Medidas:** unidades declaradas, kg declarados e importe de ecotasa en EUR a la tarifa de la factura (solo en el
  mercado español), en negativo en las rectificativas.
- **Filtros:** destino, flujo, canal, facturas o rectificativas; campo *Línea de ecotasa aparte* para separar lo
  repercutido en línea de lo incluido en el precio.
- Se sacan de las líneas de producto, no de las líneas de ecotasa: cuentan aunque la ecotasa vaya incluida en el
  precio. Los kg se calculan también en las categorías por unidad, si el producto tiene peso.
- Las rectificativas con productos con ecotasa **restan unidades**: usa otro producto, sin tipo de ecotasa, para los
  rappels y descuentos que no son devoluciones de mercancía.

## 5. Por qué una línea de producto y no un impuesto

- **VeriFactu y SII.** Un `account.tax` «ecotasa» no es un impuesto real y descuadraría los registros de facturación y
  los libros de IVA. Como línea de producto, es parte de la base imponible y lleva el IVA de forma natural (art. 78 LIVA).
- **Claridad.** El cliente ve en la factura cuánto paga de ecotasa por categoría, y la contabilidad la recoge en su propia
  cuenta de ingresos.
- **No se escribe en la descripción.** La ecotasa por unidad se guarda en un campo de la línea y el PDF la imprime
  debajo; así la descripción del producto queda limpia y el importe no se queda desactualizado si cambia la tarifa.
- No depende de los módulos OCA `account_ecotax*`: no existen para la versión 20.0 y su enfoque es distinto.

## 6. Limitaciones y fuera de alcance

- **Precios con IVA incluido:** las líneas de ecotasa usan los impuestos de la línea a la que acompañan; si estos son
  «IVA incluido», la tarifa se tomará como importe con IVA. Pensado para impuestos sin IVA incluido.
- **Un único producto ECOTASA por instancia**, para todas las compañías (el nº RII-AEE sí es de cada compañía).
- **Muestras y reposiciones en garantía:** cuentan como puestas en el mercado aunque sean gratuitas, pero el módulo
  solo declara lo facturado. Si salen sin factura, súmalas a mano a la declaración (o factúralas a precio 0 al cliente,
  que también genera su ecotasa).
- **Rappels y descuentos por rectificativa:** hazlos con otro producto sin tipo de ecotasa; si no, restarían unidades
  de la declaración.
- **Tarifas cargadas a mano:** hay que dar de alta cada año las tarifas de cada SCRAP.
- **Una categoría por flujo y producto:** las lámparas que acompañan a una luminaria se declaran vendiéndolas como producto
  aparte con su propio tipo (categoría 3); un pack que cuente como varias unidades declarables no está contemplado.
- **Sin descuentos:** las líneas de ecotasa van sin descuento aunque la línea de producto lo tenga.
- **Fuera de alcance de esta versión** (otras obligaciones del importador):
  - Envases (RD 1055/2022, responsabilidad ampliada del productor de envases).
  - Impuesto especial sobre los envases de plástico no reutilizables (Ley 7/2022, 0,45 €/kg, que en importación se
    liquida en el DUA).
  - Los envases irán en un módulo aparte e independiente: se declaran por kg de material y tipo de envase, normalmente
    no se repercuten en factura y no encajan en el mecanismo de líneas de venta de este módulo. Por eso el campo *Flujo*
    de la categoría solo admite RAEE y pilas y baterías.
  - Nº de registro de productor de pilas en el PDF: solo se imprime el RII-AEE.

## 7. Fuentes

- [Real Decreto 110/2015, de 20 de febrero, sobre residuos de aparatos eléctricos y electrónicos (BOE)](https://www.boe.es/buscar/act.php?id=BOE-A-2015-1762)
- [Registro Integrado Industrial – Productores de aparatos eléctricos y electrónicos (Ministerio de Industria)](https://industria.gob.es/registros-industriales/RII/Paginas/Index.aspx)
- [Residuos de aparatos eléctricos y electrónicos (MITECO)](https://www.miteco.gob.es/es/calidad-y-evaluacion-ambiental/temas/prevencion-y-gestion-residuos/flujos/aparatos-electr.html)
- [Directiva 2012/19/UE sobre residuos de aparatos eléctricos y electrónicos (EUR-Lex)](https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:32012L0019)
- Real Decreto 106/2008 sobre pilas y acumuladores. Reglamento (UE) 2023/1542 relativo a las pilas y baterías. Decisión
  2014/955/UE (Lista Europea de Residuos).
- [Proyecto de real decreto de pilas y baterías (MITECO, información pública 2026)](https://www.miteco.gob.es/en/calidad-y-evaluacion-ambiental/participacion-publica/pp-2026-informacion-publica-proyecto-real-decreto-sobre-pilas-y-baterias-y-gestion-residuos.html)
- Ley 37/1992 del IVA, art. 78 (base imponible). Ley 7/2022 de residuos y suelos contaminados. RD 1055/2022 de envases.

## Detalle técnico

- Modelos: `l10n_es_ecotasa.category` y `l10n_es_ecotasa.rate`; en el producto, `ecotasa_category_id` y
  `ecotasa_battery_category_id` (plantilla) y `ecotasa_variant_category_id` y `ecotasa_variant_battery_category_id`
  (variante, con prioridad en su flujo); la categoría lleva `flow` y `ler_code`, y la línea de factura `ecotasa_flow`
  (almacenado, para la declaración); mixins abstractos
  `l10n_es_ecotasa.mixin` (documento) y `l10n_es_ecotasa.line.mixin` (línea), que heredan `sale.order`/`account.move` y
  sus líneas. Los pesos y baterías (`ecotasa_net_weight`, `ecotasa_battery_qty`, `ecotasa_battery_weight`) están en
  la variante y se editan en la plantilla, como el peso.
- El recálculo se dispara al final de `create`/`write` (con la clave de contexto `l10n_es_ecotasa_skip` para no
  repetirse), con el botón y antes de `_post`. `sale.order._get_invoiceable_lines` excluye las líneas de ecotasa y
  `_get_update_prices_lines` no les cambia el precio.
- Declaración: modelo `l10n_es_ecotasa.declaration.line`, generado en `account.move._post` desde las líneas de producto
  y borrado en `button_draft`. El modo por cliente es `res.partner.l10n_es_ecotasa_invoice_mode` (campo comercial) y
  el nº RII-AEE, `res.company.l10n_es_ecotasa_rii_aee`.
- En pedidos, las líneas de ecotasa se actualizan en el sitio (por producto, categoría e impuestos); en facturas se
  borran y se crean de nuevo.
- Migración 1.0 → 1.1: copia el antiguo parámetro `l10n_es_ecotasa.rii_aee` a las compañías españolas y genera la
  declaración de las facturas ya validadas.
- Tests: `tests/test_ecotasa.py` (27 casos).

```bash
cd /Users/acanovas/pycharmprojects/20odoo && ../venv312/bin/python odoo-bin -c /Users/acanovas/pycharmprojects/conf/odoo20com.conf \
  -d test_ecotasa -i l10n_es,l10n_es_ecotasa --test-enable --test-tags /l10n_es_ecotasa --stop-after-init
```
