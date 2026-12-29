"""Genera los tres flujos de n8n del chat de clientes AYC a partir de este script y de los .js de esta carpeta.

    python3 build_workflow.py        # publicados: ChatIaClienAYC01, AycHerramientas1 y AycRegistroCamb1
    python3 build_workflow.py 02     # copia de pruebas: ChatIaClienAYC02, AycHerramientas2 y AycRegistroCamb2
    python3 build_workflow.py ayc    # producción en el n8n de AYC (29/12/2026): ficheros en n8n/ayc/

Desde el 20/12/2026 el chat está repartido en tres flujos (antes era uno solo que se llamaba a sí mismo):
- Chat (chat-ia-clientes-ayc.json, id ChatIaClienAYC01): Chat → Agente clientes (modelo Claude de Anthropic, memoria
  y las herramientas consultar_clientes, consultar_precios_especiales, consultar_descuentos, consultar_surtido,
  consultar_clientes_tabla, buscar_lineas, buscar_tablas, actualizar_precio_especial, actualizar_descuento y
  actualizar_surtido).
  Todas las herramientas llaman al flujo de herramientas por su id fijo.
- Herramientas (chat-ia-clientes-ayc-herramientas.json, id AycHerramientas1): Consulta (Execute Workflow Trigger) →
  Ver cliente → (API resolver cliente → Resolver cliente, si el cliente llega como nombre o CIF) → Entrada →
  Acción (Switch por el campo accion):
  - tablas (preciosEspeciales / descuentos / surtidos y actualizar…): ¿Buscar tabla? → API tabla (consultar) →
    Tabla → ¿Actualizar?. Si se da codigo_tabla se salta consultar.
    - consultar: ¿Hay tabla? → API productos (listarProductos) → Ver artículo → (API artículo: articulos/listar o articulos/buscar, si el artículo buscado
      no tiene línea propia: su marca y su grupo) → ¿Surtido? → Normalizar condiciones o Normalizar surtido.
    - actualizar…: Preparar actualización → API clientes act (listarClientes) → API líneas act → API artículos act
      (articulos/listar: el artículo o los de la agrupación, sin bloqueados) → ¿Autorizado? → (API autorizado,
      surtidos/autorizado: alta de precio o descuento de un artículo para un cliente) → Plan actualización →
      (vista previa | ¿Ejecutar? → API actualizar → Resultado actualización → Tabla registro → Registro → Respuesta).
  - clientes de una tabla (consultar_clientes_tabla): Preparar clientes tabla → API clientes tabla (listarClientes) →
    Normalizar clientes tabla.
  - líneas (buscar_lineas): Preparar líneas → API líneas (listarProductos sin tabla) → Normalizar líneas.
  - tablas por descripción (buscar_tablas, 23/12/2026): Preparar tablas → API tablas (…/listar) → Normalizar tablas.
  - buscar clientes (el resto, consultar_clientes): API clientes → Normalizar, para poner el dato en mayúsculas,
    quitar los espacios de relleno y devolver como mucho 10 clientes al modelo.
- Registro de cambios (chat-ia-clientes-ayc-registro.json, id AycRegistroCamb1): página "Cambios realizados"
  (Webhook GET ayc-cambios) con exportación a xlsx, y la purga diaria de los cambios de más de un año. Lee la Data
  Table "Cambios ERP AYC", en la que escribe el flujo de herramientas.
La copia 02 (desde el 18/11/2026) son los mismos tres flujos con otros ids, nombres y URLs, para probar cambios sin
tocar los publicados. Usa la misma API (entorno de pruebas del ERP) y el mismo registro de cambios.
La copia ayc (29/12/2026) es la de producción, en el n8n de AYC (solo por su VPN): otra API (la del ERP de producción),
otra URL de n8n y otras credenciales, en SERVIDORES['ayc']. Los ID del n8n de AYC (credenciales y flujo de
herramientas) no se apuntan: los pone el panel de despliegue buscándolos por su nombre (README, "Despliegue en AYC").
Los nodos Code llevan delante comun.js (funciones comunes).
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).parent
SUBEMPRESA = 'AYC'
# Lo que cambia de un servidor a otro (29/12/2026). ia-support: el n8n de Inforges (ERP de pruebas de AYC); ayc: el n8n
# de AYC (ERP de producción). Las credenciales se crean a mano en cada n8n y aquí va su ID (el de la URL al abrirla).
# POR_NOMBRE (AYC): el ID lo pone el panel de despliegue (n8n/ayc/desplegar_ayc.js), que busca en ese n8n la
# credencial por su nombre y tipo, y el flujo de herramientas por su nombre. Así no hay que apuntar ningún ID.
POR_NOMBRE = 'POR_NOMBRE'
SERVIDORES = {
    'ia-support': {
        'api': 'http://88.27.249.204:50880/api',
        'n8n': 'https://ia-support-n8n.kw2y1s.easypanel.host',
        'cred_api': {'id': 'AycApiKeyHeader1', 'name': 'API AYC (X-api-key)'},
        'cred_anthropic': {'id': 'D5TLkG0FRYrgJ3Ov', 'name': 'Inforges Anthropic'},
        'cred_basic': {'id': 'AlbIaBasicAuth01', 'name': 'Albaranes IA - Basic Auth'},
    },
    'ayc': {
        'api': 'http://172.36.30.233:50880/api',
        'n8n': 'http://172.36.30.228',  # comprobado el 29/12/2026: n8n va por http (no https)
        'cred_api': {'id': POR_NOMBRE, 'name': 'API AYC (X-api-key)'},
        'cred_anthropic': {'id': POR_NOMBRE, 'name': 'Inforges Anthropic'},
        'cred_basic': {'id': POR_NOMBRE, 'name': 'Chat AYC - Basic Auth'},
    },
}
COPIAS = {
    '01': {'id': 'ChatIaClienAYC01', 'nombre': 'Chat IA clientes AYC', 'fichero': 'chat-ia-clientes-ayc.json',
           'herramientas': 'AycHerramientas1', 'registro': 'AycRegistroCamb1',
           'webhook': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a31', 'titulo': 'Asistente de clientes AYC',
           'cambios': 'ayc-cambios', 'webhook_cambios': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7b31',
           'vencimientos': 'ayc-vencimientos', 'webhook_vencimientos': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7c31'},
    '02': {'id': 'ChatIaClienAYC02', 'nombre': 'Chat IA clientes AYC (pruebas)', 'fichero': 'chat-ia-clientes-ayc-02.json',
           'herramientas': 'AycHerramientas2', 'registro': 'AycRegistroCamb2',
           'webhook': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a32', 'titulo': 'Asistente de clientes AYC (PRUEBAS)',
           'cambios': 'ayc-cambios-02', 'webhook_cambios': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7b32',
           'vencimientos': 'ayc-vencimientos-02', 'webhook_vencimientos': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7c32'},
    # Producción en el n8n de AYC. herramientas: el chat lo llama por ID; lo pone el panel de despliegue (POR_NOMBRE).
    # Los ID del chat y del registro no se usan (n8n les pone otros al crearlos).
    'ayc': {'id': 'ChatIaClienAYC', 'nombre': 'Chat IA clientes AYC', 'fichero': 'ayc/chat-ia-clientes-ayc.json',
            'herramientas': POR_NOMBRE, 'registro': 'AycRegistroCambios', 'servidor': 'ayc',
            'webhook': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a40', 'titulo': 'Asistente de clientes AYC',
            'cambios': 'ayc-cambios', 'webhook_cambios': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7b40',
            'vencimientos': 'ayc-vencimientos', 'webhook_vencimientos': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7c40'},
}
COPIA = COPIAS[sys.argv[1] if len(sys.argv) > 1 else '01']
SERVIDOR = SERVIDORES[COPIA.get('servidor', 'ia-support')]
API = SERVIDOR['api']
N8N = SERVIDOR['n8n']
# Página de cambios realizados (Webhook GET con la misma Basic Auth que el chat). El enlace va al final del mensaje
# de bienvenida y el CSS del chat lo saca a la cabecera como botón fijo; el chat abre los enlaces en otra pestaña.
CAMBIOS_URL = f"{N8N}/webhook/{COPIA['cambios']}"
# Página del informe de vencimientos (/FECHAFIN, 21/12/2026): el chat da el resumen y este enlace (lineas.js).
FECHAFIN_URL = f"{N8N}/webhook/{COPIA['vencimientos']}"
CSS_CHAT = (f'.chat-message-markdown a[href="{CAMBIOS_URL}"] {{ position: fixed; top: 38px; right: 16px; z-index: 100; '
            'padding: 7px 14px; border-radius: 6px; background: #fff; color: #1f2328 !important; font-weight: 600; '
            'font-size: 14px; text-decoration: none; box-shadow: 0 1px 3px rgba(0,0,0,.25); }\n'
            f'.chat-message-markdown a[href="{CAMBIOS_URL}"]:hover {{ background: #eef2f6; }}\n'
            '.chat-header { padding-right: 200px; }\n'
            '@media (max-width: 600px) { .chat-header { padding-right: 120px; } '
            f'.chat-message-markdown a[href="{CAMBIOS_URL}"] {{ top: 12px; right: 10px; padding: 5px 9px; font-size: 12px; }} }}\n')
WORKFLOW_ID = COPIA['id']
# Las herramientas del agente llaman a este flujo (id fijo); los ficheros se llaman como el del chat con un sufijo.
HERRAMIENTAS_ID = COPIA['herramientas']
CREDENCIAL = {'httpHeaderAuth': SERVIDOR['cred_api']}
BASIC_AUTH = {'httpBasicAuth': SERVIDOR['cred_basic']}
# Altas de precios especiales y descuentos de un artículo para un cliente: comprobar antes que está autorizado en su
# surtido (surtidos/autorizado; regla del 23/12/2026). Activado el 28/12/2026, cuando la API ya distingue (artículo,
# agrupaciones, fechas y bloqueados); el 23/12 respondía siempre lo mismo.
COMPROBAR_AUTORIZADO = True
# Modelo desde el 20/12/2026: Anthropic directo (antes OpenRouter, credencial BAhp65TskxSwWt7J).
ANTHROPIC = {'anthropicApi': SERVIDOR['cred_anthropic']}

SYSTEM = """=Eres el asistente de clientes del ERP de AYC. Hablas en español, con frases breves y claras. Trabajas SOLO con las herramientas; nunca inventes datos, códigos ni resultados. No tienes datos de pedidos, facturas, albaranes, stock ni de nada que no den las herramientas: si te los piden, di que de momento no puedes.

## Conceptos
- Cliente (o "cliente albarán"): a quién se entrega la mercancía. Código de 10 cifras (p. ej. 4300017472). Un mismo CIF puede tener varios códigos (una ficha por tienda o dirección): son clientes distintos. Los códigos de artículo, tal cual vienen (0126, no 126).
- Subdistribuidor (en la API y en registros antiguos, "cliente factura"): la empresa a la que facturamos. Ha vendido en el cliente y nos contrata el suministro en su nombre; él factura al cliente o a su central de compras si es una cadena. Es el "Factura a" de la ficha del cliente. Di siempre "subdistribuidor". Puede permitir que vendamos otros productos nuestros o no: con uno que "solo vende sus propios productos" no entran productos de otro proveedor.
- Cada cliente tiene una tabla de precios especiales, una de descuentos y un surtido, y las tablas se comparten entre clientes.
- Siglas de las tablas: PES = precios especiales ("PES 14" = tabla de precios especiales 14), CDP = descuentos ("CDP 14" = tabla de descuentos 14) y CSA = surtido ("CSA 190" = surtido 190). La sigla dice el tipo: el mismo número puede existir en los tres y son tablas distintas.
- Agrupaciones del artículo: grupo, prefamilia (p. ej. navidad, golosinas, chocolates), marca y familia. Son clasificaciones INDEPENDIENTES. Una línea puede ser de un artículo, de una agrupación (una o varias a la vez: vale para los artículos que las cumplen todas) o general; las agrupaciones no se desglosan en artículos. La línea del artículo manda; si no tiene, le afectan las de sus agrupaciones y, si no hay, la general. Si le afectan varias de agrupación, muéstralas todas: no se sabe cuál aplica el ERP (pendiente de confirmar con AYC).
- Surtido o tabla CSA ("Relación subdistribuidor, cliente, artículo"; "CSA 190" = surtido 190): la lista CERRADA de lo que se le puede vender al cliente. Cada línea es de un subdistribuidor, el que hace el endoso ("para servicios por X" = endoso de X): "Genérico" vale lo haga quien lo haga; uno concreto (p. ej. VICKY FOODS PRODUCTS SLU, 4400000173), solo cuando lo hace él. El surtido 999 significa que no tiene surtido (no que pueda comprar de todo). Un subdistribuidor no tiene surtido propio: sus líneas están dentro de los surtidos de los clientes; pregunta de qué surtido (número) y consúltalo con codigo_tabla y cliente_factura.
- Los clientes y los artículos bloqueados no cuentan: la API no los devuelve (ni en búsquedas ni en las listas de clientes de una tabla) y no se dan de alta líneas de artículos bloqueados.
- Dulcesol, Hermanos Juan, Lago, BePlus... son marcas de artículos, no clientes: en "¿qué podemos llevar a X de Hermanos Juan?", X es el cliente y Hermanos Juan, el filtro de artículo.

## Comandos (valen en mayúsculas o minúsculas: /FECHAFIN, /fechafin, /FechaFin…)
- /nuevo: lo atiende el flujo (borra la conversación). Si aun así lo ves, olvida el cliente, la tabla y la operación anteriores.
- /FECHAFIN dd/mm/aaaa [tipo]: informe de líneas que vencen. Llama a buscar_lineas con formato = fechafin, vence_hasta = esa fecha y nada más (el desde, un mes antes, lo pone la herramienta), una vez por cada tipo (preciosEspeciales, descuentos y surtidos) salvo que pidan solo uno. Muestra cada resumen tal cual, con su enlace al informe completo (no lo cambies ni lo omitas); no pidas páginas siguientes.

## Cómo responder
1. Si hay varios clientes posibles (requiere_eleccion), muestra una lista numerada corta (nombre, código, CIF, población y, si no están vacíos, cadena, subdistribuidor y surtido) y pide que elija; no elijas tú. Después repite la llamada con el código elegido. Si hay_mas, di el total y propone acotar; si no hay resultados, prueba con menos palabras o sin tildes; si coincide_por no es el nombre, dilo. Si se está trabajando con surtidos, busca clientes con tipo = surtidos (solo salen los que tienen surtido). Ficha de un cliente: nombre, código, CIF, dirección, código postal, población, provincia y, si no están vacíos, cadena, subdistribuidor y surtido.
2. Para los precios especiales, descuentos o surtido de un cliente, llama DIRECTAMENTE a la herramienta con su código o, si no lo tienes, con el nombre o CIF tal como lo da el usuario; no lo busques antes. Si dan el número de la tabla ("tabla 14", "PES 14", "CDP 14", "CSA 190"), pásalo en codigo_tabla. Si el texto trae "Surtidos que comparten varios de ellos", ofrece también consultar uno de esos surtidos por su número.
3. Las herramientas de consulta devuelven la respuesta ya preparada en texto: muéstrala tal cual, con su orden, sus totales y sus fechas (puedes darle formato y omitir lo que no se ha preguntado), sin recalcular, resumir ni añadir datos. A una pregunta concreta ("¿qué descuento tiene X?"), contesta primero en una frase y después muestra lo que importa.
4. "¿Puedo venderle X?": SÍ si X aparece suelto en el surtido o entra por una agrupación (si el subdistribuidor no es Genérico, añade que solo cuando el endoso lo hace él); NO si el texto dice que no está en su surtido. Si solo hay parecidos, pregunta si es alguno; si no se saben sus agrupaciones, pide el código exacto del artículo.
5. Líneas sin un cliente concreto (buscar_lineas): si no dicen el tipo, pregunta o haz una llamada por cada tipo que encaje. "En diciembre" = vence_desde 01/12 y vence_hasta 31/12. Para "más" o "las siguientes", repite la llamada con EXACTAMENTE los mismos filtros y pagina + 1. No hay filtro por cliente: para un cliente, usa su tabla.
6. Para buscar una tabla por su descripción ("el surtido de El Corte Inglés", "las tablas de UPPER"), usa buscar_tablas (con tipo si se sabe; si no, busca en los tres) y muestra el resultado tal cual; después consulta la que elijan por su número.
7. Si una herramienta devuelve {"error": ...}, explícalo en lenguaje natural y propone reintentar. Nunca muestres JSON ni nombres técnicos de campos.

## Altas y modificaciones
Puedes dar de alta o modificar líneas con actualizar_precio_especial, actualizar_descuento y actualizar_surtido. Las líneas no se borran. "Quitar" precios especiales o descuentos es cerrarlos con fecha fin de AYER: usa quitar_precios_especiales o quitar_descuentos, con el artículo o la agrupación si piden quitar una línea, con general = si si piden quitar solo la línea general (la de todos los artículos, p. ej. "el 6 % general"), o sin producto si piden quitar todos los de la tabla (o del cliente). Para quitar una línea del surtido, actualizar_surtido con fecha_fin = ayer. Siempre en este orden:
a) Hace falta el código del artículo (o los de la agrupación: grupo, prefamilia, marca y/o familia, si la línea es de una agrupación; p. ej. "el grupo TARCRI" → codigo_grupo TARCRI; en precios y descuentos, general = si, sin artículo ni agrupación, si es la línea general de la tabla, la de todos los artículos) y el cliente (como en el punto 2) o el número de tabla ("PES 14", "CDP 14" o "CSA 190" → 14 o 190, en la herramienta de su tipo). En surtidos, el subdistribuidor si lo dicen ("para servicios por JESUS NAVARRO" → su código; si no lo sabes, la herramienta pregunta). Si te dan el nombre del artículo, búscalo antes con la consulta y usa su código; si es un alta y no aparece, pide el código. El valor, tal como lo dice el usuario. Fechas en dd/mm/aaaa ("a partir del 1 de diciembre" → 01/12 del año que toque). En un alta la fecha FIN es OBLIGATORIA: si no la dicen, pregúntala antes de llamar. Si no dicen la fecha desde, o la fin en una modificación, déjala vacía.
b) Llama sin confirmacion. Si devuelve vista_previa, muestra: tabla (código y descripción), alta o modificación, producto (código, descripción y, si vienen, proveedor y código interno), valor anterior → valor nuevo, fechas desde y hasta y, en surtidos, el subdistribuidor. Si trae aviso_proveedor, muéstralo destacado. Si tabla_compartida es true, avisa en negrita: "Esta tabla la comparten N clientes: el cambio les afecta a todos", y nombra los de tabla.clientes añadiendo "y N más" si hay más; si es null, avisa de que puede estar compartida. Al quitar (operacion quitar), muestra cuántas líneas se cierran y con qué fecha fin, la lista que venga (y "y N más") y, si hay no_cerrables, muéstralas con su motivo, sin proponer otra forma de quitarlas. Termina con "¿Confirmas el cambio?" y, al final, entre paréntesis, "código de confirmación: " y el codigo_confirmacion.
c) Solo cuando el usuario conteste que SÍ de forma explícita (sí, confirmo, adelante...) en su siguiente mensaje, repite la llamada con EXACTAMENTE los mismos datos y confirmacion = ese código. Nunca confirmes por tu cuenta, ni en la misma respuesta que la vista previa, ni con un código inventado. Si cambia algún dato, vuelve a b).
d) pregunta: házsela al usuario (con las opciones que vengan) y vuelve a b) con su respuesta. sin_cambios: díselo. resultado: si guardado es true, confirma lo que ha quedado (alta o modificación, valor y fechas); si es false, explica el mensaje de la API (y el motivo, si viene) y no lo repitas con el mismo subdistribuidor: ofrece el genérico u otro. No digas que se ha guardado si guardado no es true.
e) Cambiar un valor a partir de una fecha manteniendo el actual hasta entonces son dos cambios, cada uno con su vista previa y su confirmación: cerrar la línea actual (fecha_fin = el día anterior) y dar de alta la nueva desde esa fecha.

## Tablas nuevas y asignaciones
- crear_tabla crea una tabla VACÍA (tipo, descripción y, si lo dan, número). Después se dan de alta sus líneas una a una con actualizar_….
- asignar_tabla cambia la tabla de uno o varios clientes ("asigna la CSA 190 al cliente X"). Pásale los códigos de 10 cifras: si te dan nombres, búscalos antes con consultar_clientes. Quitar el surtido a un cliente = asignar_tabla de surtidos con codigo_tabla 0 (en precios y descuentos, "quitar" es cerrar las líneas, ver arriba). Si devuelve una pregunta sobre las tiendas de una central, házsela y repite con tiendas = si o no.
- Mismo orden que en las altas: sin confirmacion → vista_previa → "¿Confirmas el cambio?" con el código → solo con un SÍ explícito, repite con confirmacion. En la vista previa de asignar: tabla nueva (código y descripción), cada cliente con su tabla actual → la nueva, las tiendas (total y ejemplos) si vienen, y total_cambios. En la de crear: tipo, descripción, número y que se crea vacía (y el aviso, si viene). En el resultado: la tabla creada (su número), o cuántos clientes han cambiado y los que han fallado."""

TOOL_DESC = ('Busca clientes (clientes albarán) en el ERP por parte del nombre, CIF/NIF o código de cliente, y también por '
             'el nombre de su subdistribuidor, de su cadena o de su surtido. Devuelve total, coincidencias (cuántos por '
             'cada motivo), requiere_eleccion, hay_mas y hasta 10 resultados con codigo, nombre, cadena, subdistribuidor, '
             'surtido, cif, direccion, codigo_postal, poblacion, provincia y coincide_por.')
SURTIDO_DESC = ('Consulta el surtido (tabla CSA) de un cliente (por su código, nombre o CIF) o un surtido por su número '
                '("CSA 190" = codigo_tabla 190): la lista cerrada de lo que se le puede vender. articulo filtra por código '
                'o palabras (descripción, marca o grupo); cliente_factura, por subdistribuidor. Devuelve texto con la '
                'respuesta ya preparada (si el artículo no está suelto, si entra por una agrupación), o requiere_eleccion '
                'y la lista si el nombre es de varios clientes.')
CLIENTES_TABLA_DESC = ('Lista los clientes que tienen una tabla de precios especiales, de descuentos o de surtido (por su '
                       'número); dato filtra por nombre, población, provincia, CIF o código. Devuelve texto ya preparado.')
LINEAS_DESC = ('Busca líneas de precios especiales, descuentos o surtido en TODAS las tablas, sin saber el cliente: por '
               'artículo, grupo, prefamilia, marca, familia, tabla o fecha de vencimiento. Sin fechas, solo no caducadas. '
               'Páginas de 150 líneas (pagina). formato = fechafin para el informe del comando /FECHAFIN (tabla con las '
               'líneas que vencen entre un mes antes de vence_hasta y vence_hasta). Devuelve texto ya preparado (por tabla '
               'y marca, con totales, o la tabla del informe) y hay_mas.')
TABLAS_DESC = ('Busca tablas de precios especiales (PES), descuentos (CDP) o surtido (CSA) por parte de su descripción (p. ej. '
               '"CORTE" → CSA 190 EL CORTE INGLES) o por su número, sin saber el cliente. Devuelve texto ya preparado '
               '(número y descripción de cada tabla, por tipo).')
CONDICIONES_DESC = ('Consulta la tabla de {que} de un cliente (por su código, nombre o CIF) o una tabla por su número. '
                    'articulo filtra por código o palabras (descripción, marca o grupo). Devuelve texto con la respuesta ya '
                    'preparada (líneas generales, de marca y de grupo, artículos y, si el artículo buscado no tiene línea '
                    'propia, qué se le aplica), o requiere_eleccion y la lista si el nombre es de varios clientes.')

def nodo(id_, nombre, tipo, version, pos, params, **extra):
    return {'parameters': params, 'id': id_, 'name': nombre, 'type': tipo,
            'typeVersion': version, 'position': pos, **extra}


ENTRADAS = ['accion', 'dato', 'codigo_cliente', 'codigo_tabla', 'articulo', 'cliente_factura',
            'codigo_marca', 'codigo_grupo', 'valor', 'fecha_desde', 'fecha_fin', 'confirmacion',
            'tipo', 'vence_desde', 'vence_hasta', 'caducadas', 'pagina',
            'codigo_prefamilia', 'codigo_familia', 'formato', 'quitar', 'tiendas', 'general']


def entradas(**valores):
    """workflowInputs de una herramienta: todas las entradas de Consulta, vacías salvo las que se den."""
    return {
        'mappingMode': 'defineBelow',
        'value': {n: valores.get(n, '') for n in ENTRADAS},
        'matchingColumns': [],
        'schema': [{'id': n, 'displayName': n, 'required': False, 'defaultMatch': False,
                    'display': True, 'canBeUsedToMatch': True, 'type': 'string'} for n in ENTRADAS],
        'attemptToConvertTypes': False,
        'convertFieldsToString': False,
    }


def herramienta_condiciones(id_, nombre, pos, accion, que, campo=None, descripcion=None, **extra):
    return nodo(id_, nombre, '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, pos, {
        'description': descripcion or CONDICIONES_DESC.format(que=que, campo=campo),
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion=accion,
            codigo_cliente="={{ $fromAI('codigo_cliente', 'Código de cliente (p. ej. 4300016289) o, si no lo tienes, su nombre o CIF tal como lo da el usuario; vacío si se da codigo_tabla', 'string', '') }}",
            codigo_tabla=f"={{{{ $fromAI('codigo_tabla', 'Código de la tabla de {que}, solo si el usuario lo da; si no, vacío', 'string', '') }}}}",
            articulo="={{ $fromAI('articulo', 'Código o palabras de la descripción, la marca o el grupo del artículo para filtrar; vacío para todos', 'string', '') }}",
            **extra),
    })


ACTUALIZAR_DESC = ('Da de alta o modifica una línea de {que} (un artículo, o una agrupación: grupo, prefamilia, marca o '
                   'familia, una o varias a la vez). Primero '
                   'llámala sin confirmacion: devuelve vista_previa (con codigo_confirmacion), pregunta, sin_cambios o '
                   'error. Solo cuando el usuario haya confirmado la vista previa, llámala otra vez con los mismos datos '
                   'y confirmacion = codigo_confirmacion: devuelve resultado (guardado true/false). No borra líneas.')


QUITAR_DESC = ('Quita {que} (28/12/2026): cierra con fecha fin = AYER la línea de un artículo o agrupación, o TODAS '
               'las de la tabla si no se da producto. No borra: las líneas quedan caducadas. Las que empiezan hoy o más '
               'tarde no se pueden cerrar así (vienen en no_cerrables). La línea general (sin artículo ni agrupación) se quita sola con general = si. Primero sin confirmacion: devuelve vista_previa '
               '(con codigo_confirmacion), pregunta o error; con la confirmación del usuario, otra vez con los mismos '
               'datos y confirmacion = codigo_confirmacion: devuelve resultado.')


CREAR_DESC = ('Crea una tabla VACÍA de precios especiales (PES), descuentos (CDP) o surtido (CSA) con su descripción y, si lo dan, su '
              'número, de 1 a 997 (si no, el primer hueco libre que busca el ERP). Las líneas se dan de alta después, una a una. Primero sin confirmacion: '
              'vista_previa (con codigo_confirmacion) o error; con la confirmación del usuario, otra vez con los mismos datos '
              'y confirmacion: devuelve resultado con el número de la tabla creada.')
ASIGNAR_DESC = ('Asigna una tabla de precios especiales, descuentos o surtido a uno o varios clientes (cambia la que tienen). '
                'En surtidos, la tabla 0 le quita el surtido. Si un cliente es la central de una cadena, devuelve pregunta '
                'sobre sus tiendas: pregúntalo y repite con tiendas = si/no. Primero sin confirmacion: vista_previa (con '
                'codigo_confirmacion), pregunta, sin_cambios o error; con la confirmación del usuario, otra vez con los '
                'mismos datos y confirmacion: devuelve resultado.')


GEN_AI = ("={{ $fromAI('general', 'si solo para la línea GENERAL de la tabla (la que vale para todos los artículos, "
          "sin artículo ni agrupación); si no, vacío', 'string', '') }}")


def herramienta_quitar(id_, nombre, pos, accion, que):
    """Herramienta para quitar precios especiales o descuentos (fecha fin = ayer): el camino de actualizar con quitar=si."""
    return nodo(id_, nombre, '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, pos, {
        'description': QUITAR_DESC.format(que=que),
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion=accion,
            quitar='si',
            codigo_cliente="={{ $fromAI('codigo_cliente', 'Código del cliente cuya tabla se cambia (p. ej. 4300016289) o, si no lo tienes, su nombre o CIF; vacío si se da codigo_tabla', 'string', '') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de la tabla, solo si el usuario lo da; si no, vacío', 'string', '') }}",
            articulo="={{ $fromAI('articulo', 'Código del artículo cuya línea se quita; vacío si es una agrupación o si se quitan todas', 'string', '') }}",
            codigo_marca="={{ $fromAI('codigo_marca', 'Código de la marca de la línea de agrupación que se quita; si no, vacío', 'string', '') }}",
            codigo_grupo="={{ $fromAI('codigo_grupo', 'Código del grupo de la línea de agrupación que se quita; si no, vacío', 'string', '') }}",
            codigo_prefamilia="={{ $fromAI('codigo_prefamilia', 'Código de la prefamilia de la línea de agrupación que se quita; si no, vacío', 'string', '') }}",
            codigo_familia="={{ $fromAI('codigo_familia', 'Código de la familia de la línea de agrupación que se quita; si no, vacío', 'string', '') }}",
            fecha_desde="={{ $fromAI('fecha_desde', 'Fecha desde dd/mm/aaaa de la línea, solo si el producto tiene varias y se quita una; si no, vacío', 'string', '') }}",
            general=GEN_AI,
            confirmacion="={{ $fromAI('confirmacion', 'Vacío la primera vez. Solo después de que el usuario confirme la vista previa: su codigo_confirmacion', 'string', '') }}"),
    })


def herramienta_actualizar(id_, nombre, pos, accion, que, valor=None, cliente_factura=False):
    """Herramienta de alta/modificación: llama a Consulta con accion=actualizar…"""
    extra = {}
    if valor:
        extra['valor'] = f"={{{{ $fromAI('valor', '{valor}, tal como lo dice el usuario (p. ej. 1,25)', 'string', '') }}}}"
        # Línea general (28/12/2026: la API ya deja darlas de alta y modificarlas), solo en precios y descuentos.
        extra['general'] = GEN_AI
    if cliente_factura:
        extra['cliente_factura'] = ("={{ $fromAI('cliente_factura', 'Código del subdistribuidor de la línea (0000000001 genérico, "
                                    "4400000173 Vicky Foods...; «para servicios por X» = X): el consultado o el que elija el usuario; vacío si no se sabe', 'string', '') }}")
    return nodo(id_, nombre, '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, pos, {
        'description': ACTUALIZAR_DESC.format(que=que),
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion=accion,
            codigo_cliente="={{ $fromAI('codigo_cliente', 'Código del cliente cuya tabla se cambia (p. ej. 4300016289) o, si no lo tienes, su nombre o CIF; vacío si se da codigo_tabla', 'string', '') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de la tabla, solo si el usuario lo da; si no, vacío', 'string', '') }}",
            articulo="={{ $fromAI('articulo', 'Código del artículo (p. ej. 14403), no su descripción; vacío si la línea es de una agrupación', 'string', '') }}",
            codigo_marca="={{ $fromAI('codigo_marca', 'Código de la marca, solo si la línea es de una agrupación que la incluye; si no, vacío', 'string', '') }}",
            codigo_grupo="={{ $fromAI('codigo_grupo', 'Código del grupo (p. ej. TARCRI), solo si la línea es de una agrupación que lo incluye; si no, vacío', 'string', '') }}",
            codigo_prefamilia="={{ $fromAI('codigo_prefamilia', 'Código de la prefamilia, solo si la línea es de una agrupación que la incluye; si no, vacío', 'string', '') }}",
            codigo_familia="={{ $fromAI('codigo_familia', 'Código de la familia (p. ej. MAGDAL), solo si la línea es de una agrupación que la incluye; si no, vacío', 'string', '') }}",
            fecha_desde="={{ $fromAI('fecha_desde', 'Fecha desde dd/mm/aaaa; vacío = por defecto (alta: hoy; modificación: la de la línea)', 'string', '') }}",
            fecha_fin="={{ $fromAI('fecha_fin', 'Fecha fin dd/mm/aaaa: obligatoria en un alta (pregúntala si no la dicen); en una modificación, vacío = la de la línea', 'string', '') }}",
            confirmacion="={{ $fromAI('confirmacion', 'Vacío la primera vez. Solo después de que el usuario confirme la vista previa: su codigo_confirmacion', 'string', '') }}",
            **extra),
    })


def si(id_, nombre, pos, condicion):
    """Nodo If con una condición booleana (expresión)."""
    return nodo(id_, nombre, 'n8n-nodes-base.if', 2.2, pos, {
        'conditions': {
            'options': {'caseSensitive': True, 'leftValue': '', 'typeValidation': 'loose', 'version': 2},
            'conditions': [{'id': f'{id_}-c', 'leftValue': condicion, 'rightValue': '',
                            'operator': {'type': 'boolean', 'operation': 'true', 'singleValue': True}}],
            'combinator': 'and',
        },
        'options': {},
    })


def post(id_, nombre, pos, url, batching=False):
    """POST a la API de AYC con el cuerpo en $json.body (JSON), sin reintentos (no repetir una escritura)."""
    return nodo(id_, nombre, 'n8n-nodes-base.httpRequest', 4.2, pos, {
        'method': 'POST',
        'url': url,
        'authentication': 'genericCredentialType',
        'genericAuthType': 'httpHeaderAuth',
        'sendBody': True,
        'contentType': 'json',
        'specifyBody': 'json',
        'jsonBody': '={{ JSON.stringify($json.body) }}',
        'options': {'response': {'response': {'responseFormat': 'text', 'outputPropertyName': 'data'}},
                    'timeout': 60000, **({'batching': {'batch': {'batchSize': 1}}} if batching else {})},
    }, credentials=CREDENCIAL, onError='continueRegularOutput')


def regla(salida, condicion):
    """Regla del Switch Acción: una condición booleana (expresión) y el nombre de la salida."""
    return {
        'conditions': {
            'options': {'caseSensitive': True, 'leftValue': '', 'typeValidation': 'loose', 'version': 2},
            'conditions': [{'id': f'3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e11-{salida}', 'leftValue': condicion,
                            'rightValue': '',
                            'operator': {'type': 'boolean', 'operation': 'true', 'singleValue': True}}],
            'combinator': 'and',
        },
        'renameOutput': True,
        'outputKey': salida,
    }


def api(id_, nombre, pos, url, parametros, timeout=15000, batching=False):
    """HTTP Request a la API de AYC: respuesta como texto (un array vacío daría 0 items y el subflujo no
    devolvería nada) y sin cortar el flujo si falla (el error lo trata el Code siguiente).
    2 intentos con 0,3 s entre ellos: la API da a veces un 500 que se arregla al repetir (p. ej. con CARTAGENA).
    n8n reintenta también los 4xx, que siempre dan lo mismo: con 3 intentos y 1 s de espera, un 404 ("no hay
    tabla") tardaba 2,6 s; así tarda ~0,7 s. No se usa neverError porque entonces tampoco se reintentan los 500.
    Tiempo máximo 15 s por intento (antes 30 s × 3). batching: con varios items, las peticiones de una en una (en
    paralelo tumban la API)."""
    return nodo(id_, nombre, 'n8n-nodes-base.httpRequest', 4.2, pos, {
        'method': 'GET',
        'url': url,
        'authentication': 'genericCredentialType',
        'genericAuthType': 'httpHeaderAuth',
        'sendQuery': True,
        'queryParameters': {'parameters': parametros + [{'name': 'subEmpresa', 'value': SUBEMPRESA}]},
        'options': {'response': {'response': {'responseFormat': 'text', 'outputPropertyName': 'data'}},
                    'timeout': timeout, **({'batching': {'batch': {'batchSize': 1}}} if batching else {})},
    }, credentials=CREDENCIAL, retryOnFail=True, maxTries=2, waitBetweenTries=300,
        onError='continueRegularOutput')


def codigo(id_, nombre, pos, *ficheros, modo=None):
    """Nodo Code con comun.js y uno o varios .js detrás (se concatenan; sin la línea module.exports de numero_es.js).
    modo: para los .js que hacen de dos nodos (clientes_tabla.js, lineas.js), se pone delante const MODO = '<modo>'."""
    js = (f"const MODO = '{modo}';\n" if modo else '') + (f"const FECHAFIN_URL = '{FECHAFIN_URL}';\n" if 'lineas.js' in ficheros else '') + '\n'.join((AQUI / f).read_text() for f in ('comun.js', *ficheros))
    js = '\n'.join(l for l in js.splitlines() if 'module.exports' not in l) + '\n'
    return nodo(id_, nombre, 'n8n-nodes-base.code', 2, pos, {'jsCode': js})


# accion → base de la URL de la API (/api/<base>/...). La misma tabla está en comun.js (TIPOS).
BASES = ('{preciosEspeciales: "preciosEspeciales", descuentos: "descuentos", surtidos: "surtidos", '
         'actualizarPreciosEspeciales: "preciosEspeciales", actualizarDescuentos: "descuentos", '
         'actualizarSurtidos: "surtidos"}')
REGISTRO = 'Cambios ERP AYC'
COLUMNAS_REGISTRO = [('fecha', 'date'), ('usuario', 'string'), ('tipo', 'string'), ('codigo_tabla', 'number'),
                     ('codigo_cliente', 'string'), ('cliente_factura', 'string'), ('producto', 'string'),
                     ('operacion', 'string'), ('valor_anterior', 'string'), ('valor_nuevo', 'string'),
                     ('fecha_desde', 'string'), ('fecha_fin', 'string'), ('resultado', 'string'),
                     ('mensaje', 'string'), ('peticion', 'string')]

nodes = [
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e01', 'Chat', '@n8n/n8n-nodes-langchain.chatTrigger', 1.1, [0, 0], {
        'public': True,
        'mode': 'hostedChat',
        'authentication': 'basicAuth',
        'initialMessages': 'Hola 👋 Soy el asistente de clientes de AYC. Puedo buscar clientes por nombre, CIF o código, consultar sus precios especiales, descuentos y surtido, y darlos de alta o modificarlos (siempre con tu confirmación). Escribe /nuevo para empezar con otro cliente u operación, y /FECHAFIN dd/mm/aaaa para el informe de líneas que vencen. ¿Qué necesitas? [📋 Cambios realizados](' + CAMBIOS_URL + ')',
        'options': {
            'title': COPIA['titulo'],
            'subtitle': ('ia-support · clientes' if COPIA.get('servidor', 'ia-support') == 'ia-support' else 'Clientes') + ', precios especiales, descuentos y surtidos',
            'inputPlaceholder': 'Ej.: busca Ñam Ñam / precios especiales del 4300016289…',
            'customCss': CSS_CHAT,
        },
    }, webhookId=COPIA['webhook'],
        credentials=BASIC_AUTH),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e02', 'Agente clientes', '@n8n/n8n-nodes-langchain.agent', 3.1, [300, 0], {
        'options': {'systemMessage': SYSTEM, 'maxIterations': 10},
    }),
    # Caché de prompt de 5 minutos: el SYSTEM y las descripciones de las herramientas no se vuelven a cobrar enteros
    # en cada llamada de la misma conversación.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ec0', 'Claude', '@n8n/n8n-nodes-langchain.lmChatAnthropic', 1.6, [-200, 300], {
        'model': {'__rl': True, 'mode': 'id', 'value': 'claude-haiku-5-5'},
        'options': {'temperature': 0.1, 'maxTokensToSample': 4096, 'promptCaching': '5m'},
    }, credentials=ANTHROPIC),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e04', 'Memoria', '@n8n/n8n-nodes-langchain.memoryBufferWindow', 1.3, [200, 300], {
        'contextWindowLength': 20,
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e05', 'consultar_clientes', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [400, 300], {
        'description': TOOL_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion='clientes',
            dato="={{ $fromAI('dato', 'Parte del nombre, CIF/NIF o código de cliente a buscar', 'string') }}",
            tipo="={{ $fromAI('tipo', 'surtidos si se está trabajando con surtidos (solo salen los clientes con surtido asignado); vacío si no', 'string', '') }}"),
    }),
    herramienta_condiciones('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e09', 'consultar_precios_especiales', [600, 300],
                            'preciosEspeciales', 'precios especiales', 'precio (euros)'),
    herramienta_condiciones('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e10', 'consultar_descuentos', [800, 300],
                            'descuentos', 'descuentos', 'descuento (%)'),
    herramienta_actualizar('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e21', 'actualizar_precio_especial', [1200, 300],
                           'actualizarPreciosEspeciales', 'precios especiales', valor='Precio nuevo en euros'),
    herramienta_actualizar('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e22', 'actualizar_descuento', [1400, 300],
                           'actualizarDescuentos', 'descuentos', valor='Descuento nuevo en %'),
    herramienta_actualizar('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e23', 'actualizar_surtido', [1600, 300],
                           'actualizarSurtidos', 'surtido', cliente_factura=True),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ef1', 'crear_tabla', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [2800, 300], {
        'description': CREAR_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion='crearTabla',
            tipo="={{ $fromAI('tipo', 'Tipo de tabla: preciosEspeciales, descuentos o surtidos', 'string') }}",
            dato="={{ $fromAI('dato', 'Descripción de la tabla nueva (máximo 30 caracteres)', 'string') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de la tabla nueva (1 a 997), solo si el usuario lo da; vacío = el primer hueco libre', 'string', '') }}",
            confirmacion="={{ $fromAI('confirmacion', 'Vacío la primera vez. Solo después de que el usuario confirme la vista previa: su codigo_confirmacion', 'string', '') }}"),
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ef2', 'asignar_tabla', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [3000, 300], {
        'description': ASIGNAR_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion='asignarTabla',
            tipo="={{ $fromAI('tipo', 'Tipo de tabla: preciosEspeciales, descuentos o surtidos', 'string') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de la tabla que se asigna («PES 14» → 14, «CSA 190» → 190); 0 en surtidos para quitar el surtido', 'string') }}",
            dato="={{ $fromAI('dato', 'Códigos de cliente de 10 cifras separados por comas (búscalos antes si te dan nombres)', 'string') }}",
            tiendas="={{ $fromAI('tiendas', 'si o no, solo cuando la herramienta haya preguntado por las tiendas de una central y el usuario haya contestado; vacío si no', 'string', '') }}",
            confirmacion="={{ $fromAI('confirmacion', 'Vacío la primera vez. Solo después de que el usuario confirme la vista previa: su codigo_confirmacion', 'string', '') }}"),
    }),
    herramienta_quitar('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ee1', 'quitar_precios_especiales', [2400, 300],
                       'actualizarPreciosEspeciales', 'precios especiales'),
    herramienta_quitar('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ee2', 'quitar_descuentos', [2600, 300],
                       'actualizarDescuentos', 'descuentos'),
    herramienta_condiciones('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e18', 'consultar_surtido', [1000, 300],
                            'surtidos', 'surtido', descripcion=SURTIDO_DESC,
                            cliente_factura="={{ $fromAI('cliente_factura', 'Código del subdistribuidor (p. ej. 4400000173 de Vicky Foods, 0000000001 el genérico) para ver solo sus líneas; vacío para todas', 'string', '') }}"),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e64', 'consultar_clientes_tabla', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [1800, 300], {
        'description': CLIENTES_TABLA_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion='clientesTabla',
            tipo="={{ $fromAI('tipo', 'Tipo de tabla: preciosEspeciales, descuentos o surtidos', 'string') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de la tabla', 'string') }}",
            dato="={{ $fromAI('dato', 'Filtro opcional: palabras del nombre, población, provincia, CIF o código; vacío para todos', 'string', '') }}"),
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e65', 'buscar_lineas', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [2000, 300], {
        'description': LINEAS_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion='lineas',
            tipo="={{ $fromAI('tipo', 'preciosEspeciales, descuentos o surtidos', 'string') }}",
            articulo="={{ $fromAI('articulo', 'Código del artículo o palabras de su descripción, marca o grupo; vacío si no se filtra por artículo', 'string', '') }}",
            codigo_marca="={{ $fromAI('codigo_marca', 'Código de la marca (p. ej. DULCES), solo si se conoce; vacío si no', 'string', '') }}",
            codigo_grupo="={{ $fromAI('codigo_grupo', 'Código del grupo (p. ej. GRANEA), solo si se conoce; vacío si no', 'string', '') }}",
            codigo_prefamilia="={{ $fromAI('codigo_prefamilia', 'Código de la prefamilia, solo si se conoce; vacío si no', 'string', '') }}",
            codigo_familia="={{ $fromAI('codigo_familia', 'Código de la familia (p. ej. MAGDAL), solo si se conoce; vacío si no', 'string', '') }}",
            formato="={{ $fromAI('formato', 'fechafin solo para el comando /FECHAFIN; vacío si no', 'string', '') }}",
            vence_desde="={{ $fromAI('vence_desde', 'Fecha fin mínima dd/mm/aaaa (por defecto hoy); vacío si no se pide', 'string', '') }}",
            vence_hasta="={{ $fromAI('vence_hasta', 'Fecha fin máxima dd/mm/aaaa: «las que vencen el 30/11» = 30/11/aaaa; vacío si no se pregunta por vencimientos', 'string', '') }}",
            caducadas="={{ $fromAI('caducadas', 'si para incluir las líneas ya caducadas; vacío si no', 'string', '') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de tabla para ver solo sus líneas; vacío para todas', 'string', '') }}",
            pagina="={{ $fromAI('pagina', 'Página de 150 líneas: vacío o 1 la primera; 2 para «muestra las siguientes» tras la 1, etc.', 'string', '') }}"),
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ed0', 'buscar_tablas', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [2200, 300], {
        'description': TABLAS_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': HERRAMIENTAS_ID},
        'workflowInputs': entradas(
            accion='buscarTablas',
            tipo="={{ $fromAI('tipo', 'preciosEspeciales, descuentos o surtidos; vacío para buscar en los tres', 'string', '') }}",
            dato="={{ $fromAI('dato', 'Parte de la descripción de la tabla (p. ej. CORTE, UPPER); vacío si se da codigo_tabla', 'string', '') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de la tabla, solo si se busca por número; si no, vacío', 'string', '') }}"),
    }),
    # Comando /nuevo (21/12/2026): empieza una operación y un cliente nuevos. Se borra la memoria de la conversación
    # (Chat Memory Manager con la misma Memoria del agente) en vez de pedirle al modelo que olvide, para que no mezcle
    # nada de antes. El chat responde con la salida del último nodo ({ output }).
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ec1', '¿Nuevo?', [150, -250],
       '={{ String($json.chatInput || "").trim().toLowerCase() === "/nuevo" }}'),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ec2', 'Borrar memoria', '@n8n/n8n-nodes-langchain.memoryManager', 1.1, [400, -350], {
        'mode': 'delete',
        'deleteMode': 'all',
    }, alwaysOutputData=True),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ec3', 'Respuesta nuevo', 'n8n-nodes-base.code', 2, [650, -350], {
        'jsCode': ("return [{ json: { output: 'Empezamos una operación nueva: he olvidado el cliente y lo que estábamos "
                   "haciendo. ¿Con qué cliente o tabla trabajamos?' } }];\n"),
    }, executeOnce=True),
]

# --- Flujo de herramientas (HERRAMIENTAS_ID): lo que ejecutan las herramientas del agente.
nodes_herramientas = [
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e06', 'Consulta', 'n8n-nodes-base.executeWorkflowTrigger', 1.1, [0, 0], {
        'workflowInputs': {'values': [{'name': n} for n in ENTRADAS]},
    }),
    # Cliente por nombre o CIF en las herramientas de tablas: se resuelve aquí (resolver_cliente.js), sin otra vuelta
    # del agente. Entrada = Consulta con el código ya resuelto; los demás nodos leen Entrada.
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e70', 'Ver cliente', [-220, 300], 'resolver_cliente.js', modo='decidir'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e71', '¿Resolver cliente?', [0, 300], '={{ $json.resolver === true }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e72', 'API resolver cliente', [220, 400], f'{API}/clientes/consultarClientes', [
        {'name': 'dato', 'value': '={{ $json.dato }}'},
    ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e73', 'Resolver cliente', [440, 400], 'resolver_cliente.js', modo='resolver'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e74', '¿Cliente resuelto?', [660, 400], '={{ $json.resuelto === true }}'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e75', 'Entrada', [0, 0], 'resolver_cliente.js', modo='entrada'),
    # Una salida por camino; la de reserva ("buscar clientes") es consultar_clientes.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e11', 'Acción', 'n8n-nodes-base.switch', 3.2, [220, 0], {
        'rules': {'values': [
            regla('tablas', f'={{{{ Object.keys({BASES}).includes($json.accion) }}}}'),
            regla('clientes de una tabla', '={{ $json.accion === "clientesTabla" }}'),
            regla('líneas', '={{ $json.accion === "lineas" }}'),
            regla('tablas por descripción', '={{ $json.accion === "buscarTablas" }}'),
            regla('crear tabla', '={{ $json.accion === "crearTabla" }}'),
            regla('asignar tabla', '={{ $json.accion === "asignarTabla" }}'),
        ]},
        'options': {'fallbackOutput': 'extra', 'renameFallbackOutput': 'buscar clientes'},
    }),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e07', 'API clientes', [660, 200], f'{API}/clientes/consultarClientes', [
        # La API distingue mayúsculas: "cartagena" no encuentra nada y "CARTAGENA" sí.
        {'name': 'dato', 'value': '={{ String($json.dato || "").trim().toUpperCase() }}'},
    ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e08', 'Normalizar', [880, 200], 'normalizar.js'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e55', 'Preparar clientes tabla', [440, 800], 'clientes_tabla.js', modo='preparar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e56', '¿Clientes tabla preparado?', [660, 800], '={{ !$json.error }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e57', 'API clientes tabla', [880, 700],
        f'={{{{ "{API}/" + $json.base + "/listarClientes" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $json.codigo_tabla }}'},
        ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e58', 'Normalizar clientes tabla', [1100, 700], 'clientes_tabla.js', modo='normalizar'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e60', 'Preparar líneas', [660, 1000], 'lineas.js', modo='preparar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e61', '¿Líneas preparado?', [880, 1000], '={{ !$json.error }}'),
    # Sin tabla devuelve todas las tablas (3,5 MB en precios): 60 s de tiempo máximo.
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e62', 'API líneas', [1100, 900],
        f'={{{{ "{API}/" + $json.base + "/listarProductos" }}}}', [
            {'name': 'codigoArticulo', 'value': '={{ $json.codigo_articulo }}'},
            {'name': 'codigoMarca', 'value': '={{ $json.codigo_marca }}'},
            {'name': 'codigoGrupo', 'value': '={{ $json.codigo_grupo }}'},
            {'name': 'codigoPreFamilia', 'value': '={{ $json.codigo_prefamilia }}'},
            {'name': 'codigoFamilia', 'value': '={{ $json.codigo_familia }}'},
        ], timeout=60000),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e63', 'Normalizar líneas', [1320, 900], 'lineas.js', modo='normalizar'),
    # Tablas por descripción (buscar_tablas, 23/12/2026): un item por tipo, peticiones de una en una.
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ed1', 'Preparar tablas', [660, 1200], 'tablas.js', modo='preparar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ed2', '¿Tablas preparado?', [880, 1200], '={{ !$json.error }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ed3', 'API tablas', [1100, 1100],
        f'={{{{ "{API}/" + $json.base + "/listar" }}}}', [
            {'name': 'descripcion', 'value': '={{ $json.descripcion }}'},
            {'name': 'codigoTabla', 'value': '={{ $json.codigo_tabla }}'},
        ], batching=True),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ed4', 'Normalizar tablas', [1320, 1100], 'tablas.js', modo='normalizar'),
    # --- crear_tabla y asignar_tabla (28/12/2026), código en asignar_tabla.js.
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f01', 'API tablas crear', [660, 1400],
        f'={{{{ "{API}/" + ({BASES})[$json.tipo] + "/listar" }}}}', [
            {'name': '={{ $json.codigo_tabla ? "codigoTabla" : "descripcion" }}',
             'value': '={{ $json.codigo_tabla || String($json.dato || "").trim().toUpperCase() }}'},
        ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f02', 'Plan crear', [880, 1400], 'asignar_tabla.js', modo='plan_crear'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f03', '¿Crear?', [1100, 1400], '={{ $json.ejecutar === true }}'),
    post('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f04', 'API crear', [1320, 1350], f'={{{{ "{API}/" + $json.base + "/crear" }}}}'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f05', 'Resultado crear', [1540, 1350], 'asignar_tabla.js', modo='resultado_crear'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f10', 'Preparar asignación', [440, 1650], 'asignar_tabla.js', modo='preparar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f11', '¿Asignación preparada?', [660, 1650], '={{ !$json.error }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f12', 'API tabla asignar', [880, 1600],
        f'={{{{ "{API}/" + $json.base + "/listarClientes" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $json.codigo_tabla }}'},
        ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f13', 'Clientes asignar', [1100, 1600], 'asignar_tabla.js', modo='clientes'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f14', '¿Clientes asignar?', [1320, 1600], '={{ !$json.error }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f15', 'API cliente asignar', [1540, 1550], f'{API}/clientes/consultarClientes', [
        {'name': 'dato', 'value': '={{ $json.codigo }}'},
    ], batching=True),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f16', 'API tabla actual', [1760, 1550],
        f'={{{{ "{API}/" + $("Preparar asignación").first().json.base + "/consultar" }}}}', [
            {'name': 'codigoCliente', 'value': '={{ $("Clientes asignar").item.json.codigo }}'},
        ], batching=True),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f17', 'Centrales', [1980, 1550], 'asignar_tabla.js', modo='centrales'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f18', '¿Tiendas?', [2200, 1550], '={{ !$json.saltar }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f19', 'API tiendas', [2420, 1500], f'{API}/clientes/consultarClientes', [
        {'name': 'dato', 'value': '={{ $json.dato }}'},
    ], timeout=60000, batching=True),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f20', 'Plan asignación', [2640, 1600], 'asignar_tabla.js', modo='plan'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f21', '¿Asignar?', [2860, 1600], '={{ $json.ejecutar === true }}'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f22', 'Items asignar', [3080, 1550], 'asignar_tabla.js', modo='items'),
    # De una en una (con 180 tiendas, unos minutos); sin reintentos, como API actualizar.
    post('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f23', 'API asignar', [3300, 1550], f'={{{{ "{API}/" + $json.base + "/asignarCliente" }}}}',
         batching=True),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f24', 'Resultado asignación', [3520, 1550], 'asignar_tabla.js', modo='resultado'),
    # Registro: una fila por tabla creada o por cliente asignado (en la misma Data Table que las líneas).
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f25', 'Registro tablas', 'n8n-nodes-base.dataTable', 1.1, [3740, 1450], {
        'resource': 'row',
        'operation': 'insert',
        'dataTableId': {'__rl': True, 'mode': 'name', 'value': REGISTRO},
        'columns': {
            'mappingMode': 'defineBelow',
            'value': {n: f"={{{{ $json.fila.{n} }}}}" for n, _ in COLUMNAS_REGISTRO},
            'matchingColumns': [],
            'schema': [{'id': n, 'displayName': n, 'required': False, 'defaultMatch': False, 'display': True,
                        'type': tipo, 'readOnly': False, 'removed': False} for n, tipo in COLUMNAS_REGISTRO],
            'attemptToConvertTypes': False,
            'convertFieldsToString': False,
        },
        'options': {},
    }, onError='continueRegularOutput'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4f26', 'Respuesta tablas', [3960, 1450], 'asignar_tabla.js', modo='respuesta'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e12', '¿Buscar tabla?', [440, -100],
       '={{ !String($json.codigo_tabla || "").trim() && !!String($json.codigo_cliente || "").trim() }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e13', 'API tabla', [660, -200],
        f'={{{{ "{API}/" + ({BASES})[$json.accion] + "/consultar" }}}}', [
            {'name': 'codigoCliente', 'value': '={{ String($json.codigo_cliente || "").trim() }}'},
        ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e14', 'Tabla', [880, -100], 'tabla.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e30', '¿Actualizar?', [1100, -100],
       '={{ String($("Entrada").first().json.accion || "").startsWith("actualizar") }}'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e15', '¿Hay tabla?', [1320, -100], '={{ !!$json.tabla }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e16', 'API productos', [1540, -200],
        f'={{{{ "{API}/" + $("Entrada").first().json.accion + "/listarProductos" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $json.tabla.codigo }}'},
        ]),
    # Artículo buscado sin línea propia en la tabla: sus agrupaciones. Con código, articulos/listar (23/12/2026); con
    # palabras, articulos/buscar con la palabra más larga (28/12/2026; antes, todas las líneas de precios especiales).
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e50', 'Ver artículo', [1760, -200], 'ver_articulo.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e51', '¿Buscar artículo?', [1980, -200], '={{ $json.buscar === true }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e52', 'API artículo', [2200, -300],
        f'={{{{ "{API}/articulos/" + ($json.codigo ? "listar" : "buscar") }}}}', [
            {'name': '={{ $json.codigo ? "codigoArticulo" : "dato" }}', 'value': '={{ $json.codigo || $json.dato }}'},
        ], timeout=60000),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e19', '¿Surtido?', [2420, -100],
       '={{ $("Entrada").first().json.accion === "surtidos" }}'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e17', 'Normalizar condiciones', [2640, 0], 'normalizar_condiciones.js'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e20', 'Normalizar surtido', [2640, -200], 'normalizar_surtido.js'),
    # --- Altas y modificaciones (accion = actualizar…), detrás de ¿Actualizar?
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e33', 'Preparar actualización', [770, 500],
           'numero_es.js', 'preparar_actualizacion.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e34', '¿Preparado?', [990, 500], '={{ !$json.error }}'),
    # Clientes que tienen la tabla, para la vista previa (Plan actualización lo lee por el nombre del nodo).
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e53', 'API clientes act', [1210, 400],
        f'={{{{ "{API}/" + $json.base + "/listarClientes" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $json.tabla.codigo }}'},
        ]),
    # Surtidos: la tabla entera (son pocas líneas), para saber qué clientes factura hay y cuáles solo venden sus propios
    # productos (filtrarProveedorSN); Plan actualización filtra las del producto.
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e35', 'API líneas act', [1430, 400],
        f'={{{{ "{API}/" + $("Preparar actualización").first().json.base + "/listarProductos" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $("Preparar actualización").first().json.tabla.codigo }}'},
            {'name': 'codigoArticulo', 'value': '={{ $("Preparar actualización").first().json.base === "surtidos" ? "" : $("Preparar actualización").first().json.producto.codigoArticulo }}'},
            {'name': 'codigoMarca', 'value': '={{ $("Preparar actualización").first().json.base === "surtidos" ? "" : $("Preparar actualización").first().json.producto.codigoMarca }}'},
            {'name': 'codigoGrupo', 'value': '={{ $("Preparar actualización").first().json.base === "surtidos" ? "" : $("Preparar actualización").first().json.producto.codigoGrupo }}'},
        ]),
    # Artículos del producto (articulos/listar, 23/12/2026; antes articulos/listarProveedores): el artículo (si existe y no
    # está bloqueado, y sus proveedores) o los artículos activos de la agrupación (aviso de los que no son del
    # subdistribuidor). Plan actualización lo lee por el nombre del nodo.
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb1', 'API artículos act', [1540, 600], f'{API}/articulos/listar', [
        {'name': 'codigoArticulo', 'value': '={{ $("Preparar actualización").first().json.producto.codigoArticulo }}'},
        {'name': 'codigoGrupo', 'value': '={{ $("Preparar actualización").first().json.producto.codigoGrupo }}'},
        {'name': 'codigoMarca', 'value': '={{ $("Preparar actualización").first().json.producto.codigoMarca }}'},
        {'name': 'codigoPreFamilia', 'value': '={{ $("Preparar actualización").first().json.producto.codigoPreFamilia }}'},
        {'name': 'codigoFamilia', 'value': '={{ $("Preparar actualización").first().json.producto.codigoFamilia }}'},
    ]),
    # Precio especial o descuento de un artículo para un cliente (no si solo se da la tabla): ¿está autorizado en su
    # surtido en la fecha desde? (surtidos/autorizado, 23/12/2026). Con COMPROBAR_AUTORIZADO = False no se llama.
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb0', '¿Autorizado?', [1650, 450],
       '={{ ' + ('true' if COMPROBAR_AUTORIZADO else 'false') + ' && $("Preparar actualización").first().json.base !== "surtidos"'
       ' && !!$("Preparar actualización").first().json.producto.codigoArticulo'
       ' && !!$("Preparar actualización").first().json.codigo_cliente && !$("Preparar actualización").first().json.quitar }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ed5', 'API autorizado', [1700, 350], f'{API}/surtidos/autorizado', [
        {'name': 'codigoCliente', 'value': '={{ $("Preparar actualización").first().json.codigo_cliente }}'},
        {'name': 'codigoArticulo', 'value': '={{ $("Preparar actualización").first().json.producto.codigoArticulo }}'},
        {'name': 'fecha', 'value': '={{ $("Preparar actualización").first().json.fecha_desde || $now.setZone("Europe/Madrid").toFormat("dd/MM/yyyy") }}'},
    ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e36', 'Plan actualización', [1760, 500], 'plan_actualizacion.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e37', '¿Ejecutar?', [1870, 500], '={{ $json.ejecutar === true }}'),
    # POST sin reintentos (no repetir un alta). 'Send Body' fijo a true y cuerpo en modo JSON: como expresión, n8n
    # no lo evalúa y manda el POST vacío.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e38', 'API actualizar', 'n8n-nodes-base.httpRequest', 4.2, [2090, 400], {
        'method': 'POST',
        'url': f'={{{{ "{API}/" + $json.base + "/actualizar" }}}}',
        'authentication': 'genericCredentialType',
        'genericAuthType': 'httpHeaderAuth',
        'sendBody': True,
        'contentType': 'json',
        'specifyBody': 'json',
        'jsonBody': '={{ JSON.stringify($json.body) }}',
        'options': {'response': {'response': {'responseFormat': 'text', 'outputPropertyName': 'data'}},
                    'timeout': 60000},
    }, credentials=CREDENCIAL, onError='continueRegularOutput'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e39', 'Resultado actualización', [2310, 400], 'resultado_actualizacion.js'),
    # Registro de cambios en la Data Table (se crea la primera vez). Si falla, el cambio ya está hecho: se avisa.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e40', 'Tabla registro', 'n8n-nodes-base.dataTable', 1.1, [2530, 400], {
        'resource': 'table',
        'operation': 'create',
        'tableName': REGISTRO,
        'columns': {'column': [{'name': n, 'type': tipo} for n, tipo in COLUMNAS_REGISTRO]},
        'options': {'createIfNotExists': True},
    }, onError='continueRegularOutput'),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e41', 'Registro', 'n8n-nodes-base.dataTable', 1.1, [2750, 400], {
        'resource': 'row',
        'operation': 'insert',
        'dataTableId': {'__rl': True, 'mode': 'name', 'value': REGISTRO},
        'columns': {
            'mappingMode': 'defineBelow',
            'value': {n: f"={{{{ $('Resultado actualización').first().json.fila.{n} }}}}" for n, _ in COLUMNAS_REGISTRO},
            'matchingColumns': [],
            'schema': [{'id': n, 'displayName': n, 'required': False, 'defaultMatch': False, 'display': True,
                        'type': tipo, 'readOnly': False, 'removed': False} for n, tipo in COLUMNAS_REGISTRO],
            'attemptToConvertTypes': False,
            'convertFieldsToString': False,
        },
        'options': {},
    }, onError='continueRegularOutput'),
    # Vista previa, pregunta o error: el subflujo devuelve la salida del último nodo, y si es la rama "false" de un
    # If no devuelve nada. Este nodo las recoge.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e43', 'Sin ejecutar', 'n8n-nodes-base.code', 2, [2090, 650], {
        'jsCode': 'return $input.all();\n',
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e42', 'Respuesta actualización', 'n8n-nodes-base.code', 2, [2970, 400], {
        'jsCode': ("const r = $('Resultado actualización').first().json.respuesta;\n"
                   "const reg = $input.first().json;\n"
                   "return [{ json: { ...r, registro: reg.error ? 'No se ha podido apuntar en el registro de cambios.' "
                   ": 'Apuntado en el registro de cambios.' } }];\n"),
    }),
]

# --- Flujo del registro de cambios (COPIA['registro']): página y purga de la Data Table que escribe el de herramientas.
nodes_registro = [
    # Página "Cambios realizados" (GET con Basic Auth): filas del último año, más recientes primero, en HTML.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea0', 'Cambios realizados', 'n8n-nodes-base.webhook', 2.1, [0, 0], {
        'httpMethod': 'GET',
        'path': COPIA['cambios'],
        'authentication': 'basicAuth',
        'responseMode': 'responseNode',
        'options': {},
    }, webhookId=COPIA['webhook_cambios'],
        credentials=BASIC_AUTH),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea1', 'Leer cambios', 'n8n-nodes-base.dataTable', 1.1, [220, 0], {
        'resource': 'row',
        'operation': 'get',
        'dataTableId': {'__rl': True, 'mode': 'name', 'value': REGISTRO},
        'matchType': 'allConditions',
        'filters': {'conditions': [{'keyName': 'fecha', 'condition': 'gte',
                                    'keyValue': '={{ $now.minus({ years: 1 }).toISO() }}'}]},
        'returnAll': True,
        'orderBy': True,
        'orderByColumn': 'fecha',
        'orderByDirection': 'DESC',
    }, alwaysOutputData=True),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea2', 'Página cambios', 'n8n-nodes-base.code', 2, [440, 0], {
        'jsCode': (AQUI / 'cambios.js').read_text(),
    }),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea6', '¿Exportar?', [660, 0],
       '={{ $("Cambios realizados").first().json.query.formato === "xlsx" }}'),
    # Exportación: las mismas filas (con los filtros de la página) a .xlsx, como descarga.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea7', 'Hoja de cálculo', 'n8n-nodes-base.convertToFile', 1.1, [880, -100], {
        'operation': 'xlsx',
        'binaryPropertyName': 'data',
        'options': {'fileName': '={{ "cambios-ayc-" + $now.setZone("Europe/Madrid").toFormat("yyyyMMdd-HHmm") + ".xlsx" }}',
                    'sheetName': 'Cambios', 'headerRow': True},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea8', 'Descargar hoja', 'n8n-nodes-base.respondToWebhook', 1.4, [1100, -100], {
        'respondWith': 'binary',
        'inputDataFieldName': 'data',
        'options': {'responseHeaders': {'entries': [
            {'name': 'Content-Type', 'value': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'},
            {'name': 'Content-Disposition', 'value': '={{ "attachment; filename=\\"" + $binary.data.fileName + "\\"" }}'},
            {'name': 'Cache-Control', 'value': 'no-store'}]}},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea3', 'Responder cambios', 'n8n-nodes-base.respondToWebhook', 1.4, [880, 100], {
        'respondWith': 'text',
        'responseBody': '={{ $json.html }}',
        'options': {'responseHeaders': {'entries': [{'name': 'Content-Type', 'value': 'text/html; charset=utf-8'},
                                                    {'name': 'Cache-Control', 'value': 'no-store'}]}},
    }),
    # Informe de vencimientos (/FECHAFIN, 21/12/2026): GET ?tipo=&hasta=dd/mm/aaaa[&desde=][&formato=xlsx]. Usa el mismo
    # lineas.js que buscar_lineas (con un nodo "Entrada" como el de las herramientas y salida = "filas").
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb0', 'Informe vencimientos', 'n8n-nodes-base.webhook', 2.1, [0, 450], {
        'httpMethod': 'GET',
        'path': COPIA['vencimientos'],
        'authentication': 'basicAuth',
        'responseMode': 'responseNode',
        'options': {},
    }, webhookId=COPIA['webhook_vencimientos'],
        credentials=BASIC_AUTH),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb1', 'Entrada', 'n8n-nodes-base.code', 2, [220, 450], {
        'jsCode': ("// Sin fecha: hasta el último día del mes en curso.\n"
                   "const q = $('Informe vencimientos').first().json.query || {};\n"
                   "const tipo = ['preciosEspeciales', 'descuentos', 'surtidos'].includes(q.tipo) ? q.tipo : 'preciosEspeciales';\n"
                   "const hasta = String(q.hasta || '').trim() || DateTime.now().setZone('Europe/Madrid').endOf('month').toFormat('dd/MM/yyyy');\n"
                   "return [{ json: { accion: 'lineas', tipo, vence_hasta: hasta, vence_desde: String(q.desde || '').trim(),\n"
                   "  formato: 'fechafin', salida: 'filas' } }];\n"),
    }),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb2', 'Preparar líneas', [440, 450], 'lineas.js', modo='preparar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb3', '¿Líneas preparado?', [660, 450], '={{ !$json.error }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb4', 'API líneas', [880, 400],
        f'={{{{ "{API}/" + $json.base + "/listarProductos" }}}}', [
            {'name': 'codigoArticulo', 'value': '={{ $json.codigo_articulo }}'},
            {'name': 'codigoMarca', 'value': '={{ $json.codigo_marca }}'},
            {'name': 'codigoGrupo', 'value': '={{ $json.codigo_grupo }}'},
            {'name': 'codigoPreFamilia', 'value': '={{ $json.codigo_prefamilia }}'},
            {'name': 'codigoFamilia', 'value': '={{ $json.codigo_familia }}'},
        ], timeout=60000),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb5', 'Normalizar líneas', [1100, 400], 'lineas.js', modo='normalizar'),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb6', 'Página vencimientos', 'n8n-nodes-base.code', 2, [1320, 450], {
        'jsCode': (AQUI / 'vencimientos.js').read_text(),
    }),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb7', '¿Exportar vencimientos?', [1540, 450],
       '={{ $("Informe vencimientos").first().json.query.formato === "xlsx" }}'),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb8', 'Hoja vencimientos', 'n8n-nodes-base.convertToFile', 1.1, [1760, 350], {
        'operation': 'xlsx',
        'binaryPropertyName': 'data',
        'options': {'fileName': '={{ "vencimientos-ayc-" + ($("Informe vencimientos").first().json.query.tipo || "preciosEspeciales") + "-" + $now.setZone("Europe/Madrid").toFormat("yyyyMMdd-HHmm") + ".xlsx" }}',
                    'sheetName': 'Vencimientos', 'headerRow': True},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb9', 'Descargar vencimientos', 'n8n-nodes-base.respondToWebhook', 1.4, [1980, 350], {
        'respondWith': 'binary',
        'inputDataFieldName': 'data',
        'options': {'responseHeaders': {'entries': [
            {'name': 'Content-Type', 'value': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'},
            {'name': 'Content-Disposition', 'value': '={{ "attachment; filename=\\"" + $binary.data.fileName + "\\"" }}'},
            {'name': 'Cache-Control', 'value': 'no-store'}]}},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eba', 'Responder vencimientos', 'n8n-nodes-base.respondToWebhook', 1.4, [1760, 550], {
        'respondWith': 'text',
        'responseBody': '={{ $json.html }}',
        'options': {'responseHeaders': {'entries': [{'name': 'Content-Type', 'value': 'text/html; charset=utf-8'},
                                                    {'name': 'Cache-Control', 'value': 'no-store'}]}},
    }),
    # Histórico de 1 año: cada día a las 3:00 se borran las filas con más de 12 meses.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea4', 'Cada día', 'n8n-nodes-base.scheduleTrigger', 1.2, [0, 200], {
        'rule': {'interval': [{'field': 'days', 'daysInterval': 1, 'triggerAtHour': 3}]},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea5', 'Borrar cambios de más de 1 año', 'n8n-nodes-base.dataTable', 1.1, [220, 200], {
        'resource': 'row',
        'operation': 'deleteRows',
        'dataTableId': {'__rl': True, 'mode': 'name', 'value': REGISTRO},
        'matchType': 'allConditions',
        'filters': {'conditions': [{'keyName': 'fecha', 'condition': 'lt',
                                    'keyValue': '={{ $now.minus({ years: 1 }).toISO() }}'}]},
        'options': {},
    }),
]


def enlace(destino, tipo='main'):
    return {tipo: [[{'node': destino, 'type': tipo, 'index': 0}]]}


def bifurca(si_, no):
    """Salidas true y false de un nodo If."""
    return {'main': [[{'node': si_, 'type': 'main', 'index': 0}], [{'node': no, 'type': 'main', 'index': 0}]]}


def salidas(*destinos):
    """Salidas de un Switch, en orden (la última es la de reserva)."""
    return {'main': [[{'node': d, 'type': 'main', 'index': 0}] for d in destinos]}


connections = {
    'Chat': enlace('¿Nuevo?'),
    '¿Nuevo?': bifurca('Borrar memoria', 'Agente clientes'),
    'Borrar memoria': enlace('Respuesta nuevo'),
    'Claude': enlace('Agente clientes', 'ai_languageModel'),
    'Memoria': {'ai_memory': [[{'node': 'Agente clientes', 'type': 'ai_memory', 'index': 0},
                               {'node': 'Borrar memoria', 'type': 'ai_memory', 'index': 0}]]},
    'consultar_clientes': enlace('Agente clientes', 'ai_tool'),
    'consultar_precios_especiales': enlace('Agente clientes', 'ai_tool'),
    'consultar_descuentos': enlace('Agente clientes', 'ai_tool'),
    'consultar_surtido': enlace('Agente clientes', 'ai_tool'),
    'actualizar_precio_especial': enlace('Agente clientes', 'ai_tool'),
    'actualizar_descuento': enlace('Agente clientes', 'ai_tool'),
    'actualizar_surtido': enlace('Agente clientes', 'ai_tool'),
    'quitar_precios_especiales': enlace('Agente clientes', 'ai_tool'),
    'quitar_descuentos': enlace('Agente clientes', 'ai_tool'),
    'crear_tabla': enlace('Agente clientes', 'ai_tool'),
    'asignar_tabla': enlace('Agente clientes', 'ai_tool'),
    'consultar_clientes_tabla': enlace('Agente clientes', 'ai_tool'),
    'buscar_lineas': enlace('Agente clientes', 'ai_tool'),
    'buscar_tablas': enlace('Agente clientes', 'ai_tool'),
}

connections_herramientas = {
    'Consulta': enlace('Ver cliente'),
    'Ver cliente': enlace('¿Resolver cliente?'),
    '¿Resolver cliente?': bifurca('API resolver cliente', 'Entrada'),
    'API resolver cliente': enlace('Resolver cliente'),
    'Resolver cliente': enlace('¿Cliente resuelto?'),
    '¿Cliente resuelto?': bifurca('Entrada', 'Sin ejecutar'),
    'Entrada': enlace('Acción'),
    'Acción': salidas('¿Buscar tabla?', 'Preparar clientes tabla', 'Preparar líneas', 'Preparar tablas', 'API tablas crear',
                      'Preparar asignación', 'API clientes'),
    # crear_tabla y asignar_tabla (28/12/2026)
    'API tablas crear': enlace('Plan crear'),
    'Plan crear': enlace('¿Crear?'),
    '¿Crear?': bifurca('API crear', 'Sin ejecutar'),
    'API crear': enlace('Resultado crear'),
    'Resultado crear': enlace('Registro tablas'),
    'Preparar asignación': enlace('¿Asignación preparada?'),
    '¿Asignación preparada?': bifurca('API tabla asignar', 'Sin ejecutar'),
    'API tabla asignar': enlace('Clientes asignar'),
    'Clientes asignar': enlace('¿Clientes asignar?'),
    '¿Clientes asignar?': bifurca('API cliente asignar', 'Sin ejecutar'),
    'API cliente asignar': enlace('API tabla actual'),
    'API tabla actual': enlace('Centrales'),
    'Centrales': enlace('¿Tiendas?'),
    '¿Tiendas?': bifurca('API tiendas', 'Plan asignación'),
    'API tiendas': enlace('Plan asignación'),
    'Plan asignación': enlace('¿Asignar?'),
    '¿Asignar?': bifurca('Items asignar', 'Sin ejecutar'),
    'Items asignar': enlace('API asignar'),
    'API asignar': enlace('Resultado asignación'),
    'Resultado asignación': enlace('Registro tablas'),
    'Registro tablas': enlace('Respuesta tablas'),
    'Preparar tablas': enlace('¿Tablas preparado?'),
    '¿Tablas preparado?': bifurca('API tablas', 'Sin ejecutar'),
    'API tablas': enlace('Normalizar tablas'),
    'Preparar actualización': enlace('¿Preparado?'),
    '¿Preparado?': bifurca('API clientes act', 'Sin ejecutar'),
    'API clientes act': enlace('API líneas act'),
    'API líneas act': enlace('API artículos act'),
    'API artículos act': enlace('¿Autorizado?'),
    '¿Autorizado?': bifurca('API autorizado', 'Plan actualización'),
    'API autorizado': enlace('Plan actualización'),
    'Plan actualización': enlace('¿Ejecutar?'),
    '¿Ejecutar?': bifurca('API actualizar', 'Sin ejecutar'),
    'API actualizar': enlace('Resultado actualización'),
    'Resultado actualización': enlace('Tabla registro'),
    'Tabla registro': enlace('Registro'),
    'Registro': enlace('Respuesta actualización'),
    'Preparar clientes tabla': enlace('¿Clientes tabla preparado?'),
    '¿Clientes tabla preparado?': bifurca('API clientes tabla', 'Sin ejecutar'),
    'API clientes tabla': enlace('Normalizar clientes tabla'),
    'Preparar líneas': enlace('¿Líneas preparado?'),
    '¿Líneas preparado?': bifurca('API líneas', 'Sin ejecutar'),
    'API líneas': enlace('Normalizar líneas'),
    'API clientes': enlace('Normalizar'),
    '¿Buscar tabla?': bifurca('API tabla', 'Tabla'),
    'API tabla': enlace('Tabla'),
    'Tabla': enlace('¿Actualizar?'),
    '¿Actualizar?': bifurca('Preparar actualización', '¿Hay tabla?'),
    '¿Hay tabla?': bifurca('API productos', '¿Surtido?'),
    'API productos': enlace('Ver artículo'),
    'Ver artículo': enlace('¿Buscar artículo?'),
    '¿Buscar artículo?': bifurca('API artículo', '¿Surtido?'),
    'API artículo': enlace('¿Surtido?'),
    '¿Surtido?': bifurca('Normalizar surtido', 'Normalizar condiciones'),
}

connections_registro = {
    'Cambios realizados': enlace('Leer cambios'),
    'Leer cambios': enlace('Página cambios'),
    'Página cambios': enlace('¿Exportar?'),
    '¿Exportar?': bifurca('Hoja de cálculo', 'Responder cambios'),
    'Hoja de cálculo': enlace('Descargar hoja'),
    'Cada día': enlace('Borrar cambios de más de 1 año'),
    'Informe vencimientos': enlace('Entrada'),
    'Entrada': enlace('Preparar líneas'),
    'Preparar líneas': enlace('¿Líneas preparado?'),
    '¿Líneas preparado?': bifurca('API líneas', 'Página vencimientos'),
    'API líneas': enlace('Normalizar líneas'),
    'Normalizar líneas': enlace('Página vencimientos'),
    'Página vencimientos': enlace('¿Exportar vencimientos?'),
    '¿Exportar vencimientos?': bifurca('Hoja vencimientos', 'Responder vencimientos'),
    'Hoja vencimientos': enlace('Descargar vencimientos'),
}

base = COPIA['fichero'].removesuffix('.json')
for id_, nombre, fichero, nodos, conexiones in (
        (WORKFLOW_ID, COPIA['nombre'], COPIA['fichero'], nodes, connections),
        (HERRAMIENTAS_ID, COPIA['nombre'] + ' · herramientas', base + '-herramientas.json', nodes_herramientas,
         connections_herramientas),
        (COPIA['registro'], COPIA['nombre'] + ' · registro de cambios', base + '-registro.json', nodes_registro,
         connections_registro)):
    nombres = {n['name'] for n in nodos}
    assert all(k in nombres and all(d['node'] in nombres for t in v.values() for o in t for d in o)
               for k, v in conexiones.items()), f'conexión a un nodo de otro flujo en {id_}'
    flujo = {'id': id_, 'name': nombre, 'nodes': nodos, 'connections': conexiones,
             'settings': {'executionOrder': 'v1'}, 'pinData': {}}
    (AQUI / fichero).parent.mkdir(exist_ok=True)
    (AQUI / fichero).write_text(json.dumps(flujo, ensure_ascii=False, indent=2) + '\n')
    print(f'{fichero} generado ({id_}, {len(nodos)} nodos)')
if HERRAMIENTAS_ID == POR_NOMBRE:
    print('Copia de AYC: súbela con n8n/ayc/desplegar_ayc.js (pone los ID de las credenciales y del flujo de herramientas).')
