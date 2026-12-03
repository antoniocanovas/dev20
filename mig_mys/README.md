# mig_mys — Datos de migración de contactos y productos (Mysair)

Añade a `res.partner` los campos `mig_*` con los datos del ERP anterior que no tienen sitio en Odoo.
Se ven en la pestaña **Migración** del contacto, que solo aparece en los contactos importados. También añade
los filtros «Bloqueado (migración)» y «Migrado», y la búsqueda por Id de cliente, proveedor o contacto.

## Origen de los datos
`~/Documents/Proyectos/mysair/contactos/`: Clientes.xlsx (4.075), Proveedores Listado de proveedores.xlsx (1.338)
y Contactos_Generales*.xlsx (6.548).

- `preparar_importacion_contactos.py` genera `importar/1_contactos_principales.csv`,
  `importar/2_contactos_direcciones.csv` e `importar/informe.txt` (incidencias). Las reglas están en su docstring.
- `cargar_csv_odoo_shell.py` carga los dos CSV con `res.partner.load`, igual que el importador de Odoo.
  Si hay algún error, no guarda nada.

## Reglas (decididas el 30/11/2026)
- **Contactos_Generales** es la tabla maestra: el cliente enlaza por la columna `Contacto` y el proveedor por NIF o nombre.
- **Cliente y proveedor con el mismo NIF**: un único contacto (`mig_origen = cliente_proveedor`).
- **Bloqueados**: `mig_bloqueado` y archivados. Si el contacto es cliente y proveedor, solo se archiva si está
  bloqueado en los dos; si no, queda activo con el motivo «Bloqueado solo como cliente/proveedor».
- **Contacto general sin cliente ni proveedor**: si coincide con el NIF de uno (o, sin NIF, con su nombre exacto),
  se importa como dirección hija de tipo «otra»; si no, como contacto suelto. Los códigos ficticios
  (`C0000…`, `0000…`, `1234567X`) no sirven para enlazar.
- **NIF**: solo se rellena si es válido (con la letra de control correcta); en España lleva ES delante.
  Si no es válido, queda vacío y el original se guarda en `mig_nif_original`.
- **País y provincia**: se usan los ids externos de Odoo (`base.es`, `base.state_es_mu`…), así que no se crea
  ninguno. En España, la provincia sale del código postal, y si falta, del nombre. Excepciones de Odoo:
  Melilla es `base.state_es_ml` y Reino Unido es `base.uk`.
- **Plazos de pago**: el plazo de cliente (`property_payment_term_id`) y el de proveedor
  (`property_supplier_payment_term_id`) salen de los días de la forma de pago: «RECIBOS A 60 DIAS»,
  «PAGARE A 60 DIAS» y «CONFIRMING TRANSF. 60 DIAS» → 60 días; «RBOS A 30,60,90 DIAS» → 30-60-90 días (33,33 %
  cada vencimiento). Las formas sin días (Contado, Caja, Transferencia anticipada, PayPal, TPV, Tarjeta,
  Recibos vista, Contrareembolso, Cheque) → Pago inmediato. «REPOSICION» (6) queda sin plazo.
  Se usan los plazos de account (inmediato, 15, 30 y 45 días); los demás los crea este módulo
  (`data/account_payment_term_data.xml`, `mig_mys.pt_60`, `pt_30_60_90`…; noupdate).
  El medio de pago (transferencia, recibo, pagaré, confirming) no es un plazo: queda junto con el texto original
  en `mig_cli_forma_pago` / `mig_prov_forma_pago`, y los días fijos de pago en `mig_cli_dias_pago` / `mig_prov_dia_pago`.
- **Empresa**: todos los clientes y proveedores migrados son empresa (`is_company`). En Odoo 20 es un campo
  calculado (empresa si tiene NIF; `l10n_es` marca como persona física los NIF de autónomos), así que el
  módulo sobrescribe `_compute_is_company` para `mig_origen` cliente, proveedor y cliente_proveedor. Depende de
  `l10n_es` para que su cálculo vaya después del de la localización. Los contactos sueltos y las direcciones
  siguen la regla normal de Odoo.
- **Móvil**: Odoo 20 no tiene el campo `mobile`. Si no hay teléfono, el móvil va a `phone`; además se guarda en `mig_movil`.
- Los ids externos `mysair_import.cli_<id>`, `prov_<id>`, `con_<id>` y `dir_<id>` no pertenecen a ningún módulo
  (actualizar `mig_mys` no los borra), y volver a importar actualiza los mismos registros.

## Prueba en la base mys (30/11/2026)
Copia previa: `~/pycharmprojects/backups/mys_antes_mig_mys_20261130.dump`.
Resultado: 5.900 principales (3.935 clientes, 1.197 proveedores, 140 clientes que también son proveedores,
628 contactos sueltos) y 657 direcciones. 1.886 quedan archivados y 5.115 tienen NIF, sin errores.
Todos los NIF pasan la validación de Odoo, y no se ha creado ningún país ni provincia.

## Pasos para producción
1. Hacer una copia de la base e instalar `mig_mys` (depende de `account` y `l10n_es`; crea los plazos de pago que faltan).
2. En Contactos > Importar, cargar `importar/1_contactos_principales.csv` (las columnas se mapean solas
   por su nombre técnico) y, después, `importar/2_contactos_direcciones.csv`. Si el importador pide
   el separador, es la coma, y la codificación, UTF-8.
3. Antes de importar, comprobar:
   - si la base ya tiene clientes o proveedores (si es así, habrá duplicados: no se buscan los existentes);
   - si la empresa tiene activada la comprobación en VIES (hace la importación lenta).

## Pendiente o por decidir
- Pasar a campos de Odoo: tarifa, moneda del proveedor (Dólares)
  y ámbito o IVA (Nacional/Comunitario/Extranjero) → posición fiscal.
- Hay 409 contactos generales sin NIF que parecen almacenes o delegaciones (p. ej. «CSI ALMACEN LOGISTICO»).
  Sin un dato que los enlace, quedan como contactos sueltos.
- Revisar `importar/informe.txt`: 385 NIF no válidos y 11 provincias que no coinciden con el código postal.

## Productos (02/12/2026)
Añade a `product.product` los campos `mig_*` de la hoja de productos de venta que no tienen sitio en Odoo.
`product.template` los repite con el mismo nombre (relacionados, solo lectura), así la pestaña **Migración**
sale en el formulario de producto y en el de variante. Filtro «Migrado» y búsqueda por código de etiqueta y medida de rejilla.

Origen: `~/Documents/Proyectos/mysair/productos/2026.12 Mysair PRODUCTOS de venta.xlsx`, hoja DIFUSION (31.673 filas).

- `preparar_importacion_productos.py` genera `importar/1_categorias.csv` (25), `importar/2_productos.csv` (31.673)
  e `importar/informe.txt`. Las reglas están en su docstring.
- `cargar_productos_odoo_shell.py` carga los dos CSV con `load`. Con `PRUEBA=1` lo deshace al final.
  Antes enlaza los productos que ya existen con la misma referencia (236 B0xxx de la tarifa de seguridad en mys),
  para actualizarlos en vez de duplicarlos.

| Columna de la hoja | Campo |
|---|---|
| Modelo | `name` (como en la tarifa de seguridad) |
| IdArticulo | `default_code` (los numéricos, sin `.0`) |
| Descripcion | `description_sale` |
| Familia / SUBFamilia | `categ_id`: familia raíz y subfamilia hija, por nombre |
| id Familia / id SubFamilia | `mig_id_familia` / `mig_id_subfamilia` (no son fiables: el 116 sale en cuatro familias) |
| Precio_Compra | `standard_price` («NULL» = sin coste: 29.314, casi toda Ventilación) |
| PVP | `list_price` («Consultar» = 0 y el texto en `mig_notas_precio`) |
| Comision Venta, Precio NETO para tarifa especial, Codigo etiqueta, Fijaccion, Color, Garantia, Unidades Garantía, Ariticulo web, Medida rejilla, peso plastico embalaje | `mig_comision_venta`, `mig_precio_neto_especial`, `mig_codigo_etiqueta`, `mig_fijacion`, `mig_color`, `mig_garantia`, `mig_garantia_unidad`, `mig_articulo_web`, `mig_medida_rejilla`, `mig_peso_plastico_embalaje` |
| _NO_USAR, _no_usar_Fabricacion(solo rejillas) | no se usan |

Todos: bien almacenable, se vende y se compra. Ids externos `mysair_import.prod_<IdArticulo>` y `mysair_import.cat_<familia>_<subfamilia>`.

Pendiente o por decidir (productos):
- Fijación y Color ya son listas (02/12): Color B Blanco, A Anodizado, G Gris, N Negro; Fijación C Clip,
  P Pestillo, T Tornillos, G Garras. En el CSV van con la letra. ¿Pasarlos a atributos de variante?
- Comisión de venta (letras A–I): ¿a qué corresponde en Odoo?
- 26 productos con PVP 0 y 8 «Consultar» (ver `importar/informe.txt`).
- En mys ya hay categorías «Aire acondicionado», «Difusión», «Motorización» y «Seguridad y electrónica»
  (esta con los 346 de la tarifa); los productos que coinciden pasan a las categorías nuevas.

## PVP de la variante (02/12/2026)
`product.product.pvp_variante`: si tiene valor, es el precio de venta de la variante (`lst_price`) y lo usan
presupuestos, listas de precios y tienda (`_price_compute` parte de `lst_price`). Hace falta porque la tarifa de
rejillas tiene un precio por cada largo × alto, que Odoo no puede expresar con recargos por valor de atributo.
Cambiar el «Precio de venta» de una variante de un producto con variantes guarda su PVP sin tocar la plantilla.

## Rejillas de la Tarifa MYSAIR 2026 (02/12/2026)
`~/Documents/Proyectos/mysair/productos/`: `preparar_tarifa_mysair.py` lee la hoja 9.Difusion de
`_Tarifa MYSAIR 2026_erp.xlsx`, la cruza con `importar/2_productos.csv` y deja `importar/tarifa/`
(`tarifa_rejillas.json`, `img/`, `informe_tarifa.txt`); `cargar_tarifa_odoo_shell.py` lo crea en Odoo
(`MODELOS=MA01,MA01E` para probar con pocos, `PRUEBA=1` para deshacer). Reglas en sus docstrings.

- Un producto por modelo (MA01, MA01E, MA01Q, MA01EQ, MA01X…) con variantes Largo × Alto × Color × Fijación
  (atributos de mys_bom). Largo y Alto: los de la tabla de la tarifa. Activa = celda con precio y artículo en
  2_productos (referencia, coste, PVP y campos mig_*); el resto, archivadas.
- Precios de 2_productos, que cuadran con la tarifa y sus notas: X = Q − 1,55 €; pestillo o tornillo + 2,10 €;
  MA16/MA17 de 1000 con clip, − 2,10 €.
- Fotos: cada marco la suya (MA01 y MA01E); si hay una, se repite. Las demás del bloque (regulación, tabla
  ARTÍCULO / LxH / FIJACIÓN / ACABADO) son medios adicionales del comercio electrónico. En Odoo 20 la imagen
  principal es la primera de la galería (website_sale la copia), así que la foto de la rejilla va la primera.
- En mys (02/12): 63 productos, 31.476 variantes (19.788 activas), copia previa
  `~/pycharmprojects/backups/mys_antes_tarifa_mysair_20261202.dump`.
- Descripción de la tienda (03/12, 20.0.1.9.0): `preparar_tarifa_mysair.py` deja en `description_ecommerce` el texto
  del bloque y sus notas, y `cargar_producto` la escribe si website_sale está instalado.
- `cargar_productos_odoo_shell.py` ya no carga los artículos de 2_productos que son variante (19.791).
- La carga está en el módulo: modelo `mig_mys.tarifa` (`cargar_categorias`, `cargar_producto` por RPC, `verificar`),
  solo para administradores. La usan `cargar_tarifa_odoo_shell.py` y, desde Chrome,
  `importar_tarifa_mysair_navegador.js` con los JSON de `preparar_tarifa_navegador.py`.
- **Otras bases desde Claude en Chrome**: guía y prompt en `~/Documents/Proyectos/mysair/IMPORTAR_TARIFA_MYSAIR_CHROME.md`
  (probado el 02/12 sobre una copia de mys anterior a la tarifa: 63 productos en ~2 min, relanzable).

Estado para pasar a producción (03/12): `~/Documents/Proyectos/mysair/ESTADO_PRODUCTOS_PRODUCCION.md`.

Pendiente (tarifa):
- Medidas especiales de 2_productos fuera de la tabla (MA01: 140, MA16: 231…): ¿productos sueltos o valores nuevos?
- MA17Q, MA17X y MA17EX: 112 celdas con pestillo sin artículo en 2_productos, archivadas.
- Fotos del Excel pequeñas (≈330×180): preguntado al cliente (PREGUNTAS_CLIENTE_fotos_pequenas.csv).
- Precio de coste vacío en casi toda Ventilación. (El color «Anonizado» se renombró a «Anodizado» el 02/12.)
- Productos sin publicar en la web.

## Tarifas de artículos: Soportes aire (02/12/2026)
`preparar_tarifa_articulos.py "<excel>"` (una fila = un producto; columnas por cabecera) deja `importar/<corto>/`
(`articulos.json`, `img/` a 1920 px, `informe.txt`); se carga con `DIR=<corto> cargar_tarifa_odoo_shell.py`
(`mig_mys.tarifa.cargar_articulo`) o desde Chrome. Reglas en su docstring:
Modelo No. → nombre; Código → referencia; Descripción → `description`; Especificaciones → `description_ecommerce`
sin la letra final (comisión → `mig_comision_venta`); Peso y € Fábrica de una unidad; empaquetados del texto
(«260 juegos palet» → unidad «Palet de 260» = 260 Unidades en `uom_ids`); foto que cubre la fila (o su celda
combinada), compartida si abarca varias; resto de 2_productos. Filas ocultas fuera (24), como en la tarifa de seguridad.
- En mys (02/12): 61 soportes, 21 con empaquetado; sin foto C-184 y C-185 (en el Excel pone «foto soporte con
  garrafa»). Copia previa `backups/mys_antes_soportes_aire_20261202.dump`.
- Los empaquetados solo se ven con Ajustes > «Unidades de medida y embalajes» (en mys está desactivado).
- `cargar_productos_odoo_shell.py` no carga los artículos de 2_productos ya cargados desde cualquier tarifa.

## Amortiguadores y accesorios (02/12/2026)
- **Amortiguadores** (111, 13 filas ocultas fuera): «Peso Max.» → description «Peso máximo soportado: N kg»;
  «Unidades Caja» → unidad propia «Caja de 50 (PACK A-35C)» (id externo `uom_caja_<producto>`) con tipo de
  paquete «Caja PACK A-35C» (`ptype_caja_<producto>`, Inventario): largo/ancho/alto de «Medida Caja embalaje»
  (mm) y «Peso Total Grm. Caja carton»/1000 en `max_weight` (peso de la caja llena; `base_weight` es el de la caja
  vacía y Odoo le suma el contenido). Sin peso unitario en la tarifa: no se toca `weight`. SA-60 sin peso de caja.
- **Accesorios** (413, 169 filas ocultas fuera), `--cajas-por-producto`: «caja de 24 unidades», «pack de 10
  unidades», «Paquete con 10pcs», «Caja con 24 rollos», «caja completa 15unidades» → unidad propia «Caja de 24
  (C-188)» / «Pack de 10 (T)» con tipo de paquete vacío (13 productos). No cuentan «Pack 5pcs» (cuchillas),
  «Rollo 25mtrs» ni «50mtrs por caja» (T-40/T-50).
- `cargar_articulo`: busca también por referencia interna (los B0xxx de la tarifa de seguridad, sin id externo);
  si la tarifa no trae foto o descripción de venta, deja las que tenga; medidas/peso de la caja solo si vienen.
- Copias: `backups/mys_antes_amortiguadores_20261202.dump`, `backups/mys_antes_accesorios_20261202.dump`.

## Tarifas A1–A4 (03/12/2026)
Mismo formato que soportes («Especificaciones» → description_ecommerce), sin variantes ni cajas en el texto.
- A1 Iluminación (2021): 1285 (701 filas ocultas fuera; desde el 03/12 también las filas con código y sin modelo, J0002…); `--pvp-productos`: PVP de 2_productos (2026).
- A2 Soportes LED (2026): 43; el precio está en la columna sin cabecera a la derecha de «Especificaciones … €
  Fabrica»; el nombre es la primera línea de «Modelo No.» («P-14N\n(negro)» → «P-14N»).
- A3 Soportes TV y altavoz (2020): 11; «Código» = nombre y referencia, «Modelo» = texto, «Color» → description;
  C-390 negro y plata (mismo código) → un producto. C-352, C-366, C-390 y C-500 no están en 2_productos.
- A4 Alarmas y electrónica (2020) = la antigua «tarifa de seguridad» (26/11): recargada sobre los mismos 226
  productos con `--pvp-productos`; pasan a las categorías de 2_productos, Especificaciones a description_ecommerce
  y la descripción corta de 2_productos a la de venta. Los sin código se enlazan por nombre.
- Copia previa: `backups/mys_antes_A1_A4_20261203.dump`. La importación definitiva será sobre una base vacía.

## Hojas 1 a 8 de la Tarifa MYSAIR (03/12/2026)
`preparar_tarifa_hojas.py` → `importar/hojas_1_8/` (`variantes.json`, `articulos.json`); carga con
`DIR=hojas_1_8 cargar_tarifa_odoo_shell.py` o desde Chrome. Decisiones del usuario:
- Rejillas motorizadas (hojas 4 y 8) como la hoja 9: un producto por modelo (MR01, MR01E, MZ01…) con variantes
  Largo × Alto × Color × Fijación, + Comunicación (Cable / Inalámbrica (IR)) en MZ; Diámetro (MR05, MR12, MZ05) o
  Tamaño (difusores MR06–MR09, MZ06, MZ08; color PT = Plata). `mig_mys.tarifa.cargar_producto_variantes`
  admite atributos cualesquiera (Largo/Alto = los de mys_bom).
- AIRKIT: «AIRKIT CB» y «AIRKIT RF» con variantes Marca × Nº salidas × Diámetro × WiFi (≈800 cada uno).
- CTOTAL (70 de la hoja) y CTOTAL EASYLINK (17, uno por marca): un producto cada uno, foto del bloque.
- La lista de artículos, PVP, coste y categoría salen de 2_productos; fotos y textos, del bloque de la hoja.
  Solo lo que aparece en las hojas (no MRG32, MZ IR5M ni los CTOTAL VRF). MZ04XD600X100CBC no encaja: fuera.
- Copia previa: `backups/mys_antes_hojas_1_8_20261203.dump`.

## Resto de la hoja 9 (03/12/2026)
`preparar_tarifa_hoja9_resto.py` → `importar/hoja9_resto/`; carga con `DIR=hoja9_resto`. Los 50 bloques de la
hoja 9 que no son rejilla H/L × color: un producto por modelo con variantes según la nomenclatura de la hoja
(imágenes de la columna A): Toma (T Trasera, L Lateral, A Superior), Aislamiento (N Sin aislar, A Aislado),
Montaje (P Con puente, S Sin puente), Filtro, Marco, Regulación (Q Palanca, X Tornillo), Vías, Ranuras,
Nº bocas, Líneas, Diámetro, Tamaño. Acabado A = Anodizado, salvo MA60/MA60C (Plata) y MA35O (Gris).
Solo las medidas de la hoja (cuadrícula o lista); las especiales de 2_productos quedan fuera (informe.txt).
Accesorios (PU, MA24C, MA43, MA46 PALANCA/INSTALADA, MA40 perfiles/tapas, MA51G0-G5), sin variantes.
Copia previa: `backups/mys_antes_hoja9_resto_20261203.dump`.

## Tests
`odoo-bin -d <db> -i mig_mys --test-enable --test-tags /mig_mys --stop-after-init` — 11 tests.
