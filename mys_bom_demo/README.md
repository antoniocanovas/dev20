# mys_bom_demo — Datos de ejemplo de mys_bom

Al instalar crea, con xmlid `mys_bom_demo.*` (se borra al desinstalar), en español si está instalado:
- **Materias primas.**
- **Una rejilla de ejemplo por cada tipo de rejilla**, con todas sus LdM generadas.

Versión 20.0.1.0.0.

**Atributos:** se usan los de Ajustes > Fabricación > Rejillas.
- **Valores que falten:** se crean.
- **Color, Fijación, Vías o Regulación de compuerta sin configurar:** se busca el atributo por nombre o se crea, y se
  asigna en Ajustes.

## Materias primas (28, referencias `MP-*`)
| Uso | Materias primas |
|---|---|
| Marco | perfil 25 mm blanco y negro, slim 15 mm, perfil lateral `MP-PLAT`, perfil lineal intermedio `MP-PINT` (m) |
| Guías y lamas | guías paso 20 y 40 mm, lamas 20 mm blanca y negra, lama ancha 40 mm, tubo rejilla lineal (m); guía difusión por piezas `MP-GUID` (ud) |
| Difusión | puente de montaje con variantes 1/2/3 vías: `MP-PUEN-1`, `-2`, `-3` (ud) |
| Compuerta | lama de ajuste `MP-LAJU` (m); regulación palanca `MP-RPAL` y tornillo `MP-RTOR`; rueda inicio `MP-RINI`; rueda lama grande `MP-RLAM`; tope lama grande `MP-TLAM`; final media rueda derecha `MP-FMRD` e izquierda `MP-FMRI`; tope final lama fina `MP-TLFI` (ud) |
| Varios y fijaciones | ángulo `MP-ANG`, pestillo general y negro, clip, tornillo con taco `MP-TORN`, garra (ud) |

## Rejillas (20, referencias `REJ-*`)
Los nombres siguen el estilo de mys («_STD <tipo> ...»); la referencia REJ-* los distingue de los productos propios.
Si no se indica otra cosa, los altos son 100/150/200 y el espaciado 20.

| Rejilla | Tipo | Variantes | Componentes | Fijación |
|---|---|---|---|---|
| `REJ-SLIM` _STD Estándar H perfil slim | Estándar H | 15: largo 300–800 × alto | perfil slim, guía, lama | clip escalonada |
| `REJ-COL` _STD Estándar H en colores | Estándar H | 24: × Blanco/Negro × Pestillo/Tornillo | ver abajo | según variante |
| `REJ-STV` _STD Estándar V | Estándar V | 9: largo 400/600/1000 × alto 200/600/800 | guía y lama V, paso 25 | tornillo (por medida) |
| `REJ-STD` _STD Estándar doble | Estándar doble | 15 | guía y lama H y V | pestillo (por medida) |
| `REJ-DBL` _STD Estándar doble con garras | Estándar doble | 6: largo 500/1000 × alto 200/600/800 | H paso 20, V paso 25 | garras (por medida) |
| `REJ-STHQ` _STD Estándar H Q | Estándar H Q | 6: largo 400/600 | estándar + compuerta `REJ-COMP` de su medida | pestillo escalonada |
| `REJ-STVQ` _STD Estándar V Q | Estándar V Q | 6 | ídem | pestillo escalonada |
| `REJ-SDQ` _STD Estándar doble Q | Estándar doble Q | 6 | ídem | pestillo escalonada |
| `REJ-SDQM` _STD Estándar doble Q mitad | Estándar doble Q mitad | 6 | estándar + compuerta de la mitad del largo | pestillo escalonada |
| `REJ-LINH` _STD Lineal H con marco | Lineales H | 9: largo 400/800/1200 | perfil, lama, tubos (1200 → 3) | clip escalonada |
| `REJ-LAN` _STD Lineal V con marco lama ancha | Lineales V | 15 | lama ancha paso 40, tubos | tornillo fija |
| `REJ-LINHQ` _STD Lineal H Q con marco | Lineales H Q | 6: largo 400/600 | lineal + compuerta de su medida | clip escalonada |
| `REJ-LINVQ` _STD Lineal V Q con marco | Lineales V Q | 6 | ídem | clip escalonada |
| `REJ-LVQM` _STD Lineal V Q mitad con marco | Lineales V Q mitad | 6 | lineal + compuerta de la mitad del largo | clip escalonada |
| `REJ-LSMH` _STD Lineal H sin marco | Lineal sin marco H | 9: largo 400/800/1200 | sin perfil; lama, tubos | clip escalonada |
| `REJ-LSMV` _STD Lineal V sin marco | Lineal sin marco V | 6: largo 400/800 × alto 400/800/1200 | sin perfil; lama, tubos | clip escalonada |
| `REJ-DIFL` _STD Difusión Lineal con marco | Difusión lineal | 12: largo 400/600/1000/1200 × 1/2/3 vías, sin alto | perfil, intermedio, guía en piezas, lama, un puente por vía | tornillo fija |
| `REJ-DIFO` _STD Difusión Lineal oculto | Difusión oculto | 12 | lo mismo + perfil lateral | tornillo fija |
| `REJ-COMP` _STD Compuerta regulación | Compuerta | 24: largo 200/300/400/600 × alto × Palanca/Tornillo | perfil, perfil lateral, lama ancha + ajuste, regulación por valor, ruedas, topes, finales, 8 tornillos (Otros) | — |
| `REJ-DIF` _STD Compuerta regulación (sin componentes) | Compuerta | 15 | ninguno (para probar la pestaña desde cero); sin LdM | — |

**Componentes comunes:**
- **Perfil:** `MP-PER25`.
- **Ángulo** `MP-ANG`: va como «Otros» con cantidad 4 en todas, salvo en la compuerta (8 tornillos) y en las sin
  marco (nada).
- **Compuerta de las Q:** `REJ-COMP` cubre las medidas de todas las Q: 400/600 enteras y 200/300 en las Q mitad.

**Rejilla en colores** (reglas de color y fijación):
- **Perfil:** `MP-PER25` sin color, para el blanco y cualquier otro color, y `MP-PER25N` solo para el Negro.
- **Guía** `MP-GUI20`: sin color, la misma para todas.
- **Lamas:** `MP-LAM20` para el Blanco y `MP-LAM20N` para el Negro, sin línea sin color.
- **Fijaciones:**
  - `MP-PEST` para Pestillo;
  - `MP-PESTN` para Pestillo + Negro, que sustituye al general en las negras;
  - `MP-TORN` para Tornillo.

## Notas técnicas
- **Se crean por código** (`hooks.py`, `cargar()`), no por XML, para usar los atributos de cada base.
- **Rutas:** Comprar y Fabricar solo se asignan si el almacén permite elegirlas en el producto.

## Tests
`odoo-bin -d <db> -i mys_bom_demo --test-enable --test-tags /mys_bom,/mys_bom_demo --stop-after-init` — 10 tests
de la demo, entre ellos uno que comprueba que hay ejemplo de todos los tipos de rejilla. En una base con las rejillas
de la demo modificadas o archivadas, sus tests fallan; es lo esperado.
