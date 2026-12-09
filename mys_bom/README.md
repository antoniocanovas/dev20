# mys_bom — Listas de materiales de rejillas (Mysair)

Crea y actualiza las LdM de cada variante de una rejilla a partir de sus medidas.

## Configuración
- **Ajustes > Fabricación > Rejillas**: atributo de **largo** y de **ancho** (m2o a `product.attribute` en `res.company`).
  Al instalar se buscan "Largo" y "Ancho" (si no hay "Ancho", se usa "Alto"); si no existen, se crean.
- En el producto (almacenable): campo **Tipo de rejilla**. Con tipo y variantes aparece la pestaña **Rejilla**.

## Cálculo (L = largo, A = ancho, en mm, leídos del nombre del valor del atributo)
| Componente | Piezas | Cada una mide |
|---|---|---|
| Perfil marco horizontal | 2 | L |
| Perfil marco vertical | 2 | A |
| Guía lamas horizontales (laterales, pegada al marco interior) | 2 | A |
| Guía lamas verticales (arriba y abajo) | 2 | L |
| Lamas horizontales | A // espaciado horizontales − 1 | L |
| Lamas verticales | L // espaciado verticales − 1 | A |
| Ángulos de fijación | 4 | — |
| Fijación "escalonada" | 4 si L ≤ 500; +2 por cada 200 mm (o fracción) más | — |
| Fijación "fija" | 4 | — |

- Si el componente se mide en longitud (m, mm…), la cantidad es la longitud total; si va por unidades, el nº de piezas.
- Un mismo producto en varios papeles se suma en una sola línea.
- Cada producto lleva fijaciones de un solo tipo (pestillo/click/taladro): todas sus líneas de fijaciones son de ese tipo.

## Pendiente
- Condiciones por **tipo de rejilla** (cambiarán las fórmulas; p. ej. el "− 1" de las lamas depende del tipo).

## Actualizar LdM
- Rango opcional desde/hasta largo y ancho (vacío = todas): permite generarlas en varias tandas.
- Solo toca LdM marcadas **Generada por rejilla** (`mys_auto`), una por variante; las manuales no se modifican.
- Prueba en `mys` con "Rejilla motorizada ejemplo1": 648 variantes en ~11 s.

## Tests
`odoo-bin -d <db> -i mys_bom --test-enable --test-tags /mys_bom --stop-after-init` — 3 tests.
