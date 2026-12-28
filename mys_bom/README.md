# mys_bom — Listas de materiales de rejillas (Mysair)

Crea y actualiza la LdM de cada variante de una rejilla a partir de sus medidas, su tipo de rejilla y los
componentes de la pestaña **Rejilla** del producto. Versión 20.0.1.0.0.

## Configuración (Ajustes > Fabricación > Rejillas)
Todos son campos de `res.company`.

| Ajuste | Campo | Al instalar |
|---|---|---|
| Largo, Ancho | `mys_largo_attribute_id`, `mys_ancho_attribute_id` | busca «Largo» y «Ancho» (si no, «Alto»); si no existen, los crea |
| Color, Fijación | `mys_color_attribute_id`, `mys_fijacion_attribute_id` | asigna «Color» y «Fijación» si existen |
| Sobremedida (mm) | `mys_sobremedida_perfil` | 31; cada producto la copia al crearse y se puede cambiar en él |
| Difusión: Vías | `mys_vias_attribute_id` | «Vías de difusión» o «Vías» si existe |
| Difusión: Regulación | `mys_regulacion_attribute_id` | «Regulación difusión» o «Regulación de difusión» si existe (aún no la usa ninguna fórmula) |
| Difusión: Altura vía lineal / oculto (mm) | `mys_altura_difusor_lineal`, `mys_altura_difusor_oculto` | 50 / 100 |
| Compuerta: Regulación | `mys_regulacion_compuerta_attribute_id` | «Regulación compuerta» o «Regulación» si existe |

Los atributos que faltan no se crean (salvo largo y ancho).

En el producto (almacenable): campo **Tipo de rejilla**. Con tipo y variantes aparece la pestaña **Rejilla**.
En la búsqueda de productos y de variantes: filtro **Rejillas** (con tipo de rejilla) y agrupación **Tipo de rejilla**.

## Tipos de rejilla (`tipo_rejilla`)
| Grupo | Tipos | Orientación de las lamas |
|---|---|---|
| Estándar | horizontal, vertical, doble; horizontal Q, vertical Q, doble Q, doble Q mitad | H, V o doble (las dos) |
| Lineales con marco | horizontal, vertical; horizontal Q, vertical Q, verticales Q mitad | H o V |
| Lineal sin marco | horizontal, vertical | H o V |
| Difusión lineal | con marco, oculto | siempre H |
| Compuerta regulación | — | siempre H (no se muestra) |

La orientación (`mys_orientacion`) sale del tipo. La pestaña Rejilla solo muestra los campos que usa cada tipo:
- **Espaciado H / V:** según la orientación.
- **Espacio tubos:** solo en las lineales.
- **Altura vía:** solo en difusión.
- **Sobremedida:** no aparece en sin marco, difusión oculto ni compuerta.

## Tipos de componente (`mys.bom.tipo.componente`, datos del módulo)
Perfil, Perfil lateral, Perfil lineal intermedio, Lama, Lama de ajuste, Guía, Guía de ajuste, Tubo rejilla lineal,
Puente de montaje, Compuerta, Regulación, Rueda inicio compuerta, Rueda compuerta lama grande, Tope lama grande
compuerta, Final media rueda compuerta derecha / izquierda, Tope final lama fina compuerta, Otros; y Fijación,
que tiene su lista aparte.

**El desplegable solo ofrece los que admite el tipo de rejilla** (`_mys_tipos_componente()`). Si queda una línea
de un tipo no admitido, Actualizar LdM da error.
- **Lineales:** Tubo en vez de Guía y Guía de ajuste.
- **Sin marco:** además, sin Perfil.
- **Difusión:** Perfil intermedio y Puente. El Perfil lateral solo en la oculta y en la compuerta.
- **Q y Q mitad:** además, Compuerta.
- **Compuerta regulación:** solo Perfil, Perfil lateral, Lama, Lama de ajuste, Regulación, las ruedas y topes,
  y Otros.

**Cantidad:**
- **Calculada** en casi todos los tipos; la columna Cantidad está oculta.
- **Otros:** cantidad fija de la línea. Puede haber varias líneas: sin color van en todas las variantes; con color,
  solo en las de ese color.
- **Regulación:** cantidad de la línea, por defecto 1.
- **Sin fórmula:** Lama de ajuste fuera de la compuerta y Guía de ajuste. Se pueden poner, pero no suman en la LdM
  (el mensaje lo avisa).

## Cálculo
L = largo, A = alto, en mm, leídos del número del valor del atributo; S = sobremedida.

**Cantidades:**
- **En longitud:** si el componente se mide en longitud (m, mm…), la cantidad es la longitud total.
- **Por unidades:** si va por unidades, es el número de piezas.
- **Mismo producto en varios papeles:** se suma en una sola línea.

### Estándar y lineales
| Componente | Piezas | Cada una mide |
|---|---|---|
| Perfil (no en sin marco) | 2 + 2 | L + S y A + S |
| Guía, horizontal (laterales) | 2 | A |
| Guía, vertical (arriba y abajo) | 2 | L |
| Lama, horizontal | A ÷ espaciado H − 1 | L |
| Lama, vertical | L ÷ espaciado V − 1 | A |
| Doble | guía y lama horizontal + vertical, con el mismo producto | |
| Tubo (lineales, en vez de guía) | máx(2, largo de lama ÷ espacio tubos); con 400: 1000 → 2, 1200 → 3 | como la guía |
| Compuerta (solo Q y Q mitad) | 1 | ver «Compuerta integrada» |

### Difusión lineal (con marco y oculto)
- **Vías:** salen del atributo de vías («3 vías» → 3).
- **Alto:** no hay atributo de alto. Alto = **Altura vía × vías**; la Altura vía se toma de Ajustes y se puede
  cambiar en el producto.

| Componente | Cantidad |
|---|---|
| Perfil, con marco | 2 × (L + S) + 2 × (alto + S) |
| Perfil, oculto | 2 × L sin sobremedida, y **Perfil lateral** 2 × alto |
| Perfil lineal intermedio | vías − 1 piezas de L |
| Puente de montaje (piezas) | máx(2, L ÷ 500 + 1): 999 → 2, 1000 → 3, 1500 → 4 |
| Lamas | 2 por vía (1 en la oculta), cada una de L |
| Guías (piezas) | lamas × (tramos de 500 + 1): 500 → 1 tramo, 1000 → 2, 1200 → 3 |

**Puente:**
- **Columna Vía:** una línea de puente por cada número de vías de la rejilla, con el puente de esas vías.
- **Comprobación:** si falta alguna, Actualizar LdM lo dice antes de generar.

### Compuerta regulación (suelta)
Lamas horizontales con el Espaciado H, sin sobremedida. **Inicio rueda (mm)** (solo en este tipo, 30 por defecto): alto que ocupa la rueda de inicio, se descuenta antes de repartir las lamas.

| Componente | Cantidad |
|---|---|
| Perfil | 2 × L |
| Perfil lateral | 2 × A |
| Lama | (A − inicio rueda) ÷ espaciado H lamas de L: con decimales, la parte entera; exacto, uno menos (la última es la lama de ajuste). Con inicio 30 y espaciado 20: 200 → 8,5 → 8; 150 → 6 → 5 |
| Lama de ajuste | 1 de L |
| Regulación | la línea de la regulación de la variante (columna **Regulación**), con su cantidad |
| Rueda inicio compuerta | 1 |
| Rueda compuerta lama grande | 1 por cada 500 mm de L empezados (400 → 1, 1000 → 2, 1200 → 3) |
| Tope lama grande compuerta | A ÷ 50 − 1 (100 → 1, 150 → 2, 200 → 3) |
| Final media rueda derecha / izquierda | 1, según la medida horizontal (L, la única parametrizada): izquierda si L ÷ 50 es impar (150), derecha si es par (200) |
| Tope final lama fina compuerta | 1 |

**Regulación:**
- **Con el atributo** Regulación (de Ajustes > Compuerta): hace falta una línea por cada valor.
- **Sin el atributo:** no lleva regulación, y no puede haber líneas de Regulación.

### Compuerta integrada (Q y Q mitad)
- **Línea Compuerta:** obligatoria; se elige cualquier variante de la compuerta.
- **Medida:** al calcular se busca en su plantilla la variante de L × A de la rejilla; en la **Q mitad**, de L ÷ 2 × A.
- **Otros atributos** (regulación, color…): se toma la variante con el mismo valor que la rejilla; si la rejilla no
  tiene ese atributo, la primera.
- **Medida que no existe:** error.
- **Cantidad:** va 1; su propia LdM se aplica al fabricarla.

### Otros y fijaciones
| | Cantidad |
|---|---|
| Otros | la de la línea |
| Fijación en Estándar H, V y doble | L < 1000 o A < 200: 2; si no: A ≥ 800: 8; A ≥ 600: 6; resto 4 |
| Ídem, variante con fijación «clip» (valor cuyo nombre lo contiene) | 2 más en todas sus fijaciones, también las de tipo vacío: 4 / 6 / 8 / 10 |
| Fijación «escalonada» (resto de tipos) | 4 hasta L 500; +2 por cada 200 mm empezados |
| Fijación «fija» (resto de tipos) | 4 |

## Obligatorios (`REQUERIDOS`)
Actualizar LdM da error si falta alguno para el color de la variante.

| Tipo | Componentes | Atributos |
|---|---|---|
| Estándar H / V / doble | Perfil, Lama, Guía | Largo, Alto |
| Lineales con marco H / V | Perfil, Lama, Tubo | Largo, Alto |
| Q y Q mitad | los de su tipo base + Compuerta | Largo, Alto |
| Lineal sin marco H / V | Lama, Tubo | Largo, Alto |
| Difusión lineal | Perfil, Lama, Guía, Puente por vía; Perfil intermedio si hay más de una vía | Largo, Vías |
| Difusión lineal oculto | lo mismo + Perfil lateral | Largo, Vías |
| Compuerta regulación | Perfil, Perfil lateral, Lama, Lama de ajuste, ruedas, topes, el final de media rueda de cada variante; Regulación por valor si tiene el atributo | Largo, Alto (Regulación) |

**Atributos que sobran:** Actualizar LdM avisa en amarillo, sin bloquear, si la rejilla tiene un atributo de Ajustes
que su tipo no usa:
- **Alto** en difusión.
- **Vías** y **Regulación difusión** fuera de difusión.
- **Regulación compuerta** fuera de compuerta.

## Componentes (modelo `mys.bom.componente`)
Todas las líneas son del mismo modelo:
- **Campos comunes:** tipo, producto, color y cantidad.
- **Puente:** además, **Vía**.
- **Regulación:** además, **Regulación**.
- **Fijaciones:** además, **tipo de fijación** y **distribución**.

Las columnas Vía y Regulación solo se ven en difusión y en compuerta.

Para cada variante y tipo:
- **Componentes:** vale la línea de su color o, si no hay, la línea sin color. Tiene que haber una.
- **Repetidos:** no se puede repetir tipo + color (+ vía / regulación), salvo en «Otros».
- **Fijaciones sin tipo de fijación:** van en **todas** las variantes.
- **Fijaciones con tipo:** solo en las variantes de ese tipo.
- **Color en las fijaciones:** se aplica dentro de cada grupo (el pestillo negro sustituye al pestillo general en las
  negras).

## Actualizar LdM
- **Todas las variantes, siempre:** crea las LdM que faltan; en las que ya existen, reescribe sus líneas (la misma
  LdM) solo si han cambiado. El mensaje dice cuántas se han creado, actualizado y cuántas no tenían cambios.
- **Comprobaciones antes de generar nada:** tipos no admitidos, puentes por vía y regulación por valor. Si algo falla,
  no se genera ninguna LdM.
- **Rendimiento** (560 variantes en mys): crear 1,6 s; actualizar 0,6 s; sin cambios 0,1 s.
- **Solo las generadas:** toca únicamente las LdM marcadas **Generada por rejilla** (`mys_auto`), una por variante.
  Las manuales no se modifican.
- **Variantes borradas:** al borrar una variante (p. ej. al añadir un atributo) se borran sus LdM generadas, y
  Actualizar LdM quita las que se hayan quedado sin variante. Si una orden de fabricación las usa, solo se archivan.
- **Formulario de la LdM:** muestra, en solo lectura, el tipo de rejilla, la sobremedida, los espaciados, la altura
  vía y el espacio tubos que usa su tipo.

## Pendiente
- **Sin fórmula:** Guía de ajuste y Lama de ajuste fuera de la compuerta.
- **Regulación de difusión:** aún no la usa ninguna fórmula.

## Tests
`odoo-bin -d <db> -i mys_bom --test-enable --test-tags /mys_bom --stop-after-init` — 27 tests.
