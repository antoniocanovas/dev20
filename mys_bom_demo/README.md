# mys_bom_demo — Datos de ejemplo de mys_bom

Al instalar crea (en español, con xmlid `mys_bom_demo.*`, se borra al desinstalar):

- **13 materias primas** (referencias `MP-*`): perfiles de marco (25 mm blanco y negro, slim 15 mm), guías
  plásticas (paso 20 y 40 mm), lamas (20 mm blanca y negra, ancha 40 mm), en **m**; ángulo, pestillo (general y
  negro), clip y tornillo con taco, en **unidades**.
- **5 rejillas** (referencias `REJ-*`), con los atributos de Ajustes > Fabricación > Rejillas (valores que falten
  se crean; si no hay atributo de color o fijación, se busca "Color"/"Fijación" o se crea y se asigna).

| Rejilla | Variantes | Componentes | Fijación | LdM |
|---|---|---|---|---|
| Estándar doble deflexión (`REJ-STD`) | 15: largo 300–800 × ancho 100–200 | lamas H y V, paso 20 | pestillo escalonada | 15 |
| Estándar slim (`REJ-SLIM`) | 15 | lamas H, paso 20 | clip escalonada | 15 |
| Lama ancha (`REJ-LAN`) | 15 | lamas H anchas, paso 40 | tornillo fija (4) | 15 |
| Estándar en colores (`REJ-COL`) | 24: largo 300/500/800 × ancho 100/200 × Blanco/Negro × Pestillo/Tornillo | ver abajo | según variante | 24 |
| Compuerta de regulación (`REJ-CMP`) | 15 | — | — | ninguna (para probar desde cero) |

**Rejilla en colores** (ejemplo de las reglas de color y fijación):
- Perfil (tipo «Perfil», el mismo en H y V): `MP-PER25` sin color (vale para el blanco y cualquier otro) + `MP-PER25N` solo Negro.
- Guía `MP-GUI20` sin color: la misma para todas.
- Lamas: `MP-LAM20` Blanco y `MP-LAM20N` Negro, sin comodín.
- Ángulo sin color: el mismo para todas.
- Fijaciones: `MP-PEST` para Pestillo, `MP-PESTN` para Pestillo + Negro (sustituye al general en las negras),
  `MP-TORN` fija para Tornillo.

Las rutas Comprar/Fabricar solo se asignan si el almacén permite elegirlas en el producto.

Test: `odoo-bin -d <db> -i mys_bom_demo --test-enable --test-tags /mys_bom_demo --stop-after-init`.
