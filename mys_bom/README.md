# mys_bom — Listas de materiales de rejillas (Mysair)

Crea y actualiza las LdM de cada variante de una rejilla a partir de sus medidas.

## Configuración
- **Ajustes > Fabricación > Rejillas**: atributo de **largo** y de **ancho** (m2o a `product.attribute` en `res.company`).
  Al instalar se buscan "Largo" y "Ancho" (si no hay "Ancho", se usa "Alto"); si no existen, se crean.
- En el mismo bloque, atributo de **color** y de **fijación** (también m2o en `res.company`). Al instalar se asignan
  "Color" y "Fijación" si existen; no se crean.
- En el mismo bloque, **Sobremedida (mm)** (`mys_sobremedida_perfil`, entero en `res.company`):
  milímetros que se suman al largo y al ancho al cortar el perfil (inglete y margen de error). Al instalar (o al
  actualizar a 20.0.1.1.0) las compañías quedan con **31**; después no se vuelve a escribir.
  Cada producto la copia de la empresa al crearse (campo del mismo nombre en la pestaña Rejilla) y se puede cambiar;
  cambiarla en la empresa no modifica los productos existentes.
- En el producto (almacenable): campo **Tipo de rejilla**. Con tipo y variantes aparece la pestaña **Rejilla**.

## Cálculo (L = largo, A = ancho, en mm, leídos del nombre del valor del atributo; S = sobremedida del perfil)
| Componente | Piezas | Cada una mide |
|---|---|---|
| Perfil (mismo en H y V) | 2 + 2 | L + S y A + S |
| Perfil marco horizontal | 2 | L + S |
| Perfil marco vertical | 2 | A + S |
| Guía lamas horizontales (laterales, pegada al marco interior) | 2 | A |
| Guía lamas verticales (arriba y abajo) | 2 | L |
| Lamas horizontales | A // espaciado horizontales − 1 | L |
| Lamas verticales | L // espaciado verticales − 1 | A |
| Ángulos de fijación | 4 | — |
| Fijación "escalonada" | 4 si L ≤ 500; +2 por cada 200 mm (o fracción) más | — |
| Fijación "fija" | 4 | — |

- Si el componente se mide en longitud (m, mm…), la cantidad es la longitud total; si va por unidades, el nº de piezas.
- Un mismo producto en varios papeles se suma en una sola línea.

## Tipos de componente según el tipo de rejilla
Los tipos de componente son registros (`mys.bom.tipo.componente`, datos del módulo) y la columna Tipo de la
lista Componentes (`tipo_id`) se filtra con el dominio `mys_tipo_componente_ids`, que calcula
`product.template._mys_tipos_componente()`: **ahí van los filtros por tipo de rejilla**.
- Estándar, Estándar slim, Curvas, Lama ancha, Lineales y Lineales slim: un solo **Perfil** (2 × (L + S) + 2 × (A + S));
  no se ofrecen Perfil horizontal ni vertical.
- El resto (incluida **Lineal sin marco**): Perfil horizontal y Perfil vertical; no se ofrece Perfil.
- Si una rejilla tiene líneas de un tipo que no admite (p. ej. tras cambiar el tipo de rejilla), Actualizar LdM
  da error con los tipos a cambiar.
- El tipo de rejilla también está en la pestaña Rejilla, junto a los espaciados (Espaciado H / V).

## Componentes (modelo `mys.bom.componente`)
Todos los componentes son líneas del mismo modelo con un **tipo** (perfil H/V, guía H/V, lama H/V, ángulo,
fijación), **producto** y **color**; las fijaciones llevan además **tipo de fijación** y **distribución**
(color y tipo de fijación son valores de los atributos de Ajustes). En la pestaña Rejilla se ven en dos listas:
**Componentes** (todo menos fijaciones; su columna Tipo es `tipo_componente`, sin la opción «Fijación», que
escribe en `tipo`) y **Fijaciones**. Los espaciados de las guías siguen en la plantilla.

Para cada variante y tipo:
- Componentes (perfiles, guías, lamas, ángulo): dependen **solo del color**. Vale la línea de su color o, si no
  hay, la línea sin color (para los colores sin línea propia). Tiene que haber una; si no, error. No se puede
  repetir tipo + color (se avisa al guardar).
- Fijaciones: vale una línea si su color y su tipo de fijación coinciden con los de la variante **o están
  vacíos**; ganan las **más concretas** (color y fijación > uno de los dos > ninguno) y pueden ser **varias**.
  Si hay alguna para la fijación de la variante pero ninguna para su color: error. Si no hay ninguna para su
  fijación, esa variante no lleva fijaciones.

## Pendiente
- Condiciones por **tipo de rejilla** (cambiarán las fórmulas; p. ej. el "− 1" de las lamas depende del tipo).

## Actualizar LdM
- Rango opcional desde/hasta largo y ancho (vacío = todas): permite generarlas en varias tandas.
- Solo toca LdM marcadas **Generada por rejilla** (`mys_auto`), una por variante; las manuales no se modifican.
- Prueba en `mys` con "Rejilla motorizada ejemplo1": 648 variantes en ~11 s.

## Tests
`odoo-bin -d <db> -i mys_bom --test-enable --test-tags /mys_bom --stop-after-init` — 8 tests.
