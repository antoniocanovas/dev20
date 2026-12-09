# Support Touch Demo (`support_touch_demo`)

Datos de demostración de `support_touch` (portal táctil de autoformación), para validar a mano la funcionalidad. Basta con instalar este módulo (arrastra `support_touch`).

- **Solicitado por:** Inforges - Verticales (I+D)
- **Creado:** 2026-11-19
- **Última modificación:** 2026-11-22
- **Versión:** 20.0.1.0.0 (Odoo 20 Community)
- **Depende de:** `support_touch`

Los datos se cargan como **datos normales** (`'data'` en el manifiesto, con `noupdate="1"`), no como `demo`. Así se cargan aunque la base no tenga datos de demostración, al instalar el módulo desde *Aplicaciones*, y una actualización (`-u`) no pisa los cambios hechos en la prueba. Desinstalar el módulo los borra.

## Qué crea

Sigue el diseño de `support_touch`: **una instancia central**, con los clientes como contactos de empresa y sus empleados como usuarios de portal. **No crea compañías.**

**Clientes** (contactos de empresa, con la pestaña *Soporte* rellena)

| Cliente | `support_auto_validate` | Contenido |
|---|---|---|
| Frutas Levante (demo soporte) | Sí | Publicado |
| Talleres Segura (demo soporte) | No | En **borrador**, para probar la publicación |

**Usuarios** (contraseña de todos: **`soporte`**)

| Login | Nombre | Tipo | Cliente |
|---|---|---|---|
| `cliente_a` | Lucía Martínez | Portal | Frutas Levante |
| `cliente_b` | Javier Ruiz | Portal | Talleres Segura |
| `consultor` | Marta Gómez (consultora) | Interno, grupo Consultor | Ninguno: ve todos |

**Temas:** usa los temas de partida de `support_touch` (Ventas, Compras, Inventario y Contabilidad); no crea temas propios. En la pantalla, el filtro solo enseña los temas con contenido.

**Contenido común** (sin cliente, publicado): la tarjeta «¿Cómo se busca un documento?».

**Por cliente**: 3 o 4 tarjetas de autoevaluación, un examen de 5 preguntas (una con varias correctas), 2 vídeos, 1 podcast, 2 entradas de glosario, 1 conversación con mensajes del cliente y 2 tickets en estados distintos (Frutas Levante: nuevo y en curso; Talleres Segura: nuevo y cerrado). Un ticket de cada cliente está asignado a la consultora.

**Idioma:** el `post_init_hook` (`hooks.py`) activa el español (Odoo carga entonces las traducciones de los módulos instalados) y se lo pone a los tres usuarios y a `admin`.

## Prueba manual sugerida

1. `cliente_a` → entra en el portal (`/my`), tarjeta **Autoformación** (`/my/soporte`). Ve el contenido de Frutas Levante y el común. Abrir una tarjeta y *Ver solución*, hacer el examen y repetirlo, escribir en el chat, abrir el ticket *en curso* y contestar, crear un ticket; comprobar *Recientes* en el inicio y el filtro por tema.
2. `cliente_b`: solo ve la tarjeta común (lo suyo está en borrador); sí su chat y sus tickets.
3. `consultor` → backend, *Soporte*: ve el contenido de los dos clientes, con su nombre. Publica en la pantalla (o en *Soporte > Contenidos*) una tarjeta de Talleres Segura y contesta el ticket de Frutas Levante desde su chatter.
4. `cliente_b` de nuevo: ya ve lo publicado. `cliente_a` ve la respuesta en su ticket.

## Instalación y tests

```
cd /Users/acanovas/pycharmprojects/20odoo
/Users/acanovas/pycharmprojects/venv312/bin/python odoo-bin -c /Users/acanovas/pycharmprojects/conf/odoo20com.conf \
    -d <bd_prueba> -i support_touch_demo \
    --test-tags /support_touch,/support_touch_demo --stop-after-init --http-port 8079 --gevent-port 8084
```

`tests/test_support_touch_demo.py`: la demo se carga como se describe (estados por cliente, cantidades, 5 preguntas) y lo que ve cada usuario, incluido el contenido común y la publicación por la consultora. 2026-11-19: 2 tests, 0 fallos.

## Limitaciones

- Los vídeos enlazan a búsquedas de YouTube y los podcasts a URLs de `example.com` que no existen: sustituirlos por contenido real.
- 2026-11-19: al principio los datos iban en `'demo'` y con compañías por cliente. En una base sin demo, el hook fallaba con *External ID not found: support_touch_demo.user_client_a*. Ahora van en `'data'`, con clientes como contactos, y el hook tolera que falten los usuarios.
- El hook de idioma solo corre al instalar. Activa el español en toda la base y crea dos clientes y tres usuarios, así que conviene usar el módulo solo en bases de prueba.
- Hasta el 2026-11-19 la demo creaba sus propios cuatro temas. En una base que tenga instalada esa versión, al actualizar desaparecen y el contenido de la demo queda sin tema (sus datos son `noupdate`): mejor desinstalar y volver a instalar la demo.
- Este módulo no tiene `i18n/es.po`: no tiene cadenas de interfaz, solo datos ya en español.
