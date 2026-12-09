# mys_bom_demo — Datos de ejemplo de mys_bom

Al instalar crea (en español, con xmlid `mys_bom_demo.*`, se borra al desinstalar):

- **10 materias primas** (referencias `MP-*`): perfiles de marco (25 mm y slim 15 mm), guías plásticas
  (paso 20 y 40 mm), lamas (20 mm y ancha 40 mm), en **m**; ángulo de fijación, pestillo, clip y
  tornillo con taco, en **unidades**.
- **4 rejillas** (referencias `REJ-*`), con 15 variantes: largo 300/400/500/600/800 × ancho 100/150/200,
  usando los atributos de Ajustes > Fabricación > Rejillas (valores que falten se crean).

| Rejilla | Tipo | Lamas | Fijación | LdM |
|---|---|---|---|---|
| Estándar doble deflexión | Estándar | horizontales y verticales, paso 20 | Pestillo, escalonada | 15 generadas |
| Estándar slim simple deflexión | Estándar slim | horizontales, paso 20 | Click, escalonada | 15 generadas |
| Lama ancha | Lama ancha | horizontales anchas, paso 40 | Taladro, tornillos fija (4) | 15 generadas |
| Compuerta de regulación | Compuertas | — | — | ninguna (para probar la pestaña desde cero) |

Las rutas Comprar/Fabricar solo se asignan si el almacén permite elegirlas en el producto.

Test: `odoo-bin -d <db> -i mys_bom_demo --test-enable --test-tags /mys_bom_demo --stop-after-init`.
