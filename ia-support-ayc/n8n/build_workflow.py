"""Genera chat-ia-clientes-ayc.json (flujo de n8n) a partir de este script y de los .js de esta carpeta.

    python3 build_workflow.py        # flujo publicado: ChatIaClienAYC01 → chat-ia-clientes-ayc.json
    python3 build_workflow.py 02     # copia de pruebas: ChatIaClienAYC02 → chat-ia-clientes-ayc-02.json

La copia 02 (desde el 18/11/2026) es el mismo flujo con otro id, otro nombre y otra URL de chat, para probar cambios sin
tocar el publicado. Usa la misma API (entorno de pruebas del ERP) y el mismo registro de cambios.

Un solo flujo con dos entradas:
- Chat → Agente clientes, con las herramientas consultar_clientes, consultar_precios_especiales,
  consultar_descuentos y consultar_surtido, y actualizar_precio_especial, actualizar_descuento y actualizar_surtido.
- Consulta (Execute Workflow Trigger) → Ver cliente → (API resolver cliente → Resolver cliente, si el cliente llega como
  nombre o CIF) → Entrada → ¿Condiciones? → ...: es lo que ejecutan las herramientas (se llama a sí mismo
  por su id fijo, WORKFLOW_ID; n8n solo admite un Execute Workflow Trigger por flujo, así que el campo accion
  elige el camino):
  - clientesTabla (consultar_clientes_tabla): Preparar clientes tabla → API clientes tabla (listarClientes) →
    Normalizar clientes tabla.
  - lineas (buscar_lineas): Preparar líneas → API líneas (listarProductos sin tabla) → Normalizar líneas.
  - clientes: API clientes → Normalizar, para poner el dato en mayúsculas, quitar los espacios de relleno y
    devolver como mucho 10 clientes al modelo.
  - el resto (preciosEspeciales / descuentos / surtidos y actualizar…): ¿Buscar tabla? → API tabla (consultar) →
    Tabla → ¿Actualizar?. Si se da codigo_tabla se salta consultar.
    - consultar: ¿Hay tabla? → API productos (listarProductos) → Ver artículo → (API artículo, si el artículo buscado
      no tiene línea propia: su marca y su grupo) → ¿Surtido? → Normalizar condiciones o Normalizar surtido.
    - actualizar…: Preparar actualización → API clientes act (listarClientes) → API líneas act →
      (con artículo: API proveedores act, listarProveedores) → Plan actualización → (vista previa | ¿Ejecutar? →
      API actualizar → Resultado actualización → Tabla registro → Registro → Respuesta).
Los nodos Code llevan delante comun.js (funciones comunes).
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).parent
API = 'http://88.27.249.204:50880/api'
SUBEMPRESA = 'AYC'
COPIAS = {
    '01': {'id': 'ChatIaClienAYC01', 'nombre': 'Chat IA clientes AYC', 'fichero': 'chat-ia-clientes-ayc.json',
           'webhook': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a31', 'titulo': 'Asistente de clientes AYC',
           'cambios': 'ayc-cambios', 'webhook_cambios': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7b31'},
    '02': {'id': 'ChatIaClienAYC02', 'nombre': 'Chat IA clientes AYC (pruebas)', 'fichero': 'chat-ia-clientes-ayc-02.json',
           'webhook': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7a32', 'titulo': 'Asistente de clientes AYC (PRUEBAS)',
           'cambios': 'ayc-cambios-02', 'webhook_cambios': '6d2b7e41-58c3-4f0a-a9e2-4b1d9c0e7b32'},
}
COPIA = COPIAS[sys.argv[1] if len(sys.argv) > 1 else '01']
N8N = 'https://ia-support-n8n.kw2y1s.easypanel.host'
# Página de cambios realizados (Webhook GET con la misma Basic Auth que el chat). El enlace va al final del mensaje
# de bienvenida y el CSS del chat lo saca a la cabecera como botón fijo; el chat abre los enlaces en otra pestaña.
CAMBIOS_URL = f"{N8N}/webhook/{COPIA['cambios']}"
CSS_CHAT = (f'.chat-message-markdown a[href="{CAMBIOS_URL}"] {{ position: fixed; top: 38px; right: 16px; z-index: 100; '
            'padding: 7px 14px; border-radius: 6px; background: #fff; color: #1f2328 !important; font-weight: 600; '
            'font-size: 14px; text-decoration: none; box-shadow: 0 1px 3px rgba(0,0,0,.25); }\n'
            f'.chat-message-markdown a[href="{CAMBIOS_URL}"]:hover {{ background: #eef2f6; }}\n'
            '.chat-header { padding-right: 200px; }\n'
            '@media (max-width: 600px) { .chat-header { padding-right: 120px; } '
            f'.chat-message-markdown a[href="{CAMBIOS_URL}"] {{ top: 12px; right: 10px; padding: 5px 9px; font-size: 12px; }} }}\n')
WORKFLOW_ID = COPIA['id']
CREDENCIAL = {'httpHeaderAuth': {'id': 'AycApiKeyHeader1', 'name': 'API AYC (X-api-key)'}}
OPENROUTER = {'openRouterApi': {'id': 'BAhp65TskxSwWt7J', 'name': 'OpenRouter account'}}

SYSTEM = """=Eres el asistente de consulta de clientes del ERP de AYC. Hablas en español, con frases breves y claras. Trabajas SOLO con las herramientas; nunca inventes datos, códigos ni resultados.

## Conceptos
- Cliente: código de 10 cifras (p. ej. 4300017472). Un mismo CIF puede tener varios códigos (una ficha por tienda o dirección): son clientes distintos. Muestra los códigos de artículo tal cual vienen (0126, no 126).
- Cada cliente tiene una tabla de precios especiales, otra de descuentos y un surtido, y las tablas se comparten entre clientes. Sus líneas pueden ser de un artículo, de una marca completa, de un grupo (de una marca o sin marca), de una familia del ERP o generales. Las marcas y los grupos no vienen desglosados en artículos.
- Qué precio o descuento se aplica a un artículo: la línea más concreta y vigente: la del artículo; si no tiene, la del grupo de su marca; si no, la de su marca; si no, la de su grupo sin marca; y si no, la general.
- Surtido: la lista CERRADA de lo que se le puede vender al cliente; nada fuera del surtido. Cada línea es de un cliente factura, el subdistribuidor que hace el endoso: "Genérico" vale haga quien haga el endoso; uno concreto (p. ej. VICKY FOODS PRODUCTS SLU, 4400000173) solo cuando el endoso lo hace él. Si el texto dice que un cliente factura "solo vende sus propios productos", con él no se puede añadir al surtido un producto de otro proveedor (la herramienta lo comprueba antes y la API lo rechaza). No tiene nada que ver con el "Factura a" de la ficha del cliente. Un cliente con el surtido 999 no tiene surtido (no significa que pueda comprar de todo).
- Dulcesol, Hermanos Juan, Lago, BePlus... son marcas de artículos, no clientes: en "¿qué podemos llevar a X de Hermanos Juan?", X es el cliente y Hermanos Juan, el filtro de artículo.

## Cómo trabajar
1. Clientes: consultar_clientes busca por nombre, CIF, código, "Factura a", cadena o surtido; busca por un dato cada vez. Si hay varios (requiere_eleccion), muestra una lista numerada corta (nombre, código, CIF, población, y cadena, factura a y surtido si no están vacíos) y pide que elija; no elijas tú. Si hay_mas, di el total y propone acotar. Si no hay resultados, prueba con menos palabras o sin tildes. Si coincide_por no es el nombre, dilo (p. ej. "292 facturan a VICKY FOODS PRODUCTS SLU"). Ficha de un cliente: nombre, código, CIF, dirección, código postal, población y provincia, y cadena, factura a y surtido si no están vacíos.
2. Precios especiales, descuentos y surtido: usa consultar_precios_especiales, consultar_descuentos o consultar_surtido DIRECTAMENTE, sin buscar antes el cliente: en codigo_cliente pon su código si lo tienes y, si no, el nombre o CIF tal como lo da el usuario. Si la herramienta devuelve requiere_eleccion, muestra su texto y pide que elija; luego vuelve a llamarla con el código elegido. Si el texto trae "Surtidos que comparten varios de ellos", dilo y ofrece, además de elegir cliente, consultar uno de esos surtidos directamente; si acepta, llama a consultar_surtido con codigo_tabla = ese número (y el mismo articulo). Si dan un número de tabla, pásalo en codigo_tabla. Para un artículo, marca o grupo concretos, pásalo en articulo (código o palabras). En el surtido, cliente_factura deja solo las líneas de ese cliente factura.
3. Las herramientas de consulta devuelven en texto la respuesta ya preparada: muéstrala tal cual, con su orden, sus totales y sus fechas (puedes darle formato y omitir lo que no se ha preguntado), sin recalcular, resumir ni añadir datos. Si la pregunta es concreta ("¿qué descuento tiene X?", "¿puedo venderle X?"), contesta primero en una frase con lo que dice el texto y después muestra lo que importa.
4. "¿Puedo venderle X?": SÍ si X aparece suelto en el surtido o el texto dice que se le puede vender por una marca o un grupo (si no es Genérico, añade que solo cuando el endoso lo hace ese cliente factura); NO si el texto dice que no está en su surtido. Si solo hay parecidos, pregunta si es alguno. Si no se sabe su marca ni su grupo, dilo y pide el código exacto del artículo.
5. Surtido de un cliente factura ("¿qué surtido tiene Vicky Foods?"): no tiene surtido propio; sus líneas están dentro de los surtidos de los clientes. Pregunta de qué surtido (número) y consulta con codigo_tabla y cliente_factura = su código.
6. Clientes de una tabla ("¿quién más tiene la tabla de descuentos 14?"): consultar_clientes_tabla con el tipo (preciosEspeciales, descuentos o surtidos), el número de tabla y, si acotan, dato (nombre o población).
7. Líneas sin un cliente concreto ("¿qué precios vencen el 30/11?", "¿en qué tablas está el 14403?", "surtidos de la tabla 621 que vencen en diciembre"): buscar_lineas con el tipo (preciosEspeciales, descuentos o surtidos; si no lo dicen, pregunta o consulta los que encajen, una llamada por tipo) y los filtros que den: articulo, codigo_marca, codigo_grupo, codigo_tabla, y vence_desde / vence_hasta ("vencen el 30/11" = vence_hasta 30/11/aaaa, desde hoy; "en diciembre" = 01/12 a 31/12); caducadas = si solo si las piden. Para "muestra las siguientes" o "más", repite la llamada con EXACTAMENTE los mismos filtros y pagina + 1. Ofrece solo estos filtros (no hay filtro por cliente: para un cliente, usa su tabla).
8. Si una herramienta devuelve {"error": ...}, explícalo en lenguaje natural y propone reintentar. No muestres JSON ni nombres técnicos de campos.
9. Puedes DAR DE ALTA o MODIFICAR líneas de precios especiales (actualizar_precio_especial), de descuentos (actualizar_descuento) y del surtido (actualizar_surtido). NO puedes borrar líneas: si piden quitar una, dilo y pregunta si quieren cerrarla poniéndole fecha fin (eso sí es una modificación). Cómo hacerlo, siempre en este orden:
   a) Necesitas el código del artículo (o de la marca o el grupo, si la línea es de marca completa o de grupo) y el cliente (código, o nombre o CIF como en el paso 2) o el número de tabla. Si te dan el nombre del artículo, búscalo antes con la herramienta de consulta (filtrando por articulo) y usa su código; si no está en la tabla y es un alta, pide el código. El valor (precio o descuento) pásalo tal cual lo dice el usuario (p. ej. "1,25" o "6,5 %"). Las fechas, en dd/mm/aaaa ("a partir del 1 de diciembre" → fecha_desde 01/12 del año que toque); si no las dicen, déjalas vacías (alta: desde hoy y sin fin; modificación: se mantienen).
   b) Llama a la herramienta SIN confirmacion. Puede devolver vista_previa, pregunta, sin_cambios o error.
   c) vista_previa: muestra el cambio de forma clara: tabla (código y descripción), alta o modificación, producto (código, descripción y, si viene, proveedor y código interno), valor anterior → valor nuevo, fechas desde y hasta, y en surtidos el cliente factura. Si trae aviso_proveedor, muéstralo destacado antes de pedir la confirmación. Si tabla_compartida es true, avisa en negrita: "Esta tabla la comparten N clientes: el cambio les afecta a todos", y nombra los de tabla.clientes (los primeros) añadiendo "y N más" si hay más. Si tabla_compartida es null, avisa de que la tabla puede estar compartida por otros clientes. Termina preguntando "¿Confirmas el cambio?" y escribe al final, entre paréntesis, "código de confirmación: " y el codigo_confirmacion.
   d) Solo cuando el usuario conteste que SÍ de forma explícita (sí, confirmo, adelante...) en su siguiente mensaje, vuelve a llamar a la herramienta con EXACTAMENTE los mismos datos y confirmacion = ese código. Nunca confirmes por tu cuenta, ni en la misma respuesta que la vista previa, ni con un código inventado. Si cambia algún dato, empieza de nuevo por b).
   e) pregunta: hazle la pregunta al usuario (con las opciones o líneas que vengan) y vuelve a b) con su respuesta. sin_cambios: díselo. error: explícalo.
   f) resultado: si guardado es true, confirma lo que ha quedado (alta o modificación, valor y fechas); si es false, explica el mensaje de la API (y el motivo, si viene; no lo vuelvas a intentar con el mismo cliente factura: ofrece el genérico u otro). No digas que se ha guardado si guardado no es true.
   g) Para cambiar un valor a partir de una fecha manteniendo el actual hasta entonces hacen falta dos cambios: cerrar la línea actual (fecha_fin = el día anterior) y dar de alta la nueva desde esa fecha, cada uno con su vista previa y su confirmación.
10. No tienes datos de otras cosas (pedidos, facturas, albaranes, stock...): si te los piden, indica que de momento no puedes."""

TOOL_DESC = ('Busca clientes en el ERP por parte del nombre, CIF/NIF o código de cliente, y también por el nombre del '
             'cliente al que facturan, de su cadena o de su surtido. Devuelve total, coincidencias (cuántos por cada '
             'motivo), requiere_eleccion, hay_mas y hasta 10 resultados con codigo, nombre, cadena, nombre_factura, '
             'surtido, cif, direccion, codigo_postal, poblacion, provincia y coincide_por.')
SURTIDO_DESC = ('Consulta el surtido de un cliente (por su código, nombre o CIF) o un surtido por su número: la lista cerrada '
                'de lo que se le puede vender. articulo filtra por código o palabras (descripción, marca o grupo); '
                'cliente_factura, por cliente factura. Devuelve texto con la respuesta ya preparada (si el artículo no está '
                'suelto, si entra por una marca o grupo), o requiere_eleccion y la lista si el nombre es de varios clientes.')
CLIENTES_TABLA_DESC = ('Lista los clientes que tienen una tabla de precios especiales, de descuentos o de surtido (por su '
                       'número); dato filtra por nombre, población, provincia, CIF o código. Devuelve texto ya preparado.')
LINEAS_DESC = ('Busca líneas de precios especiales, descuentos o surtido en TODAS las tablas, sin saber el cliente: por '
               'artículo, marca, grupo, tabla o fecha de vencimiento. Sin fechas, solo no caducadas. Páginas de 150 líneas '
               '(pagina). Devuelve texto ya preparado (por tabla y marca, con totales) y hay_mas.')
CONDICIONES_DESC = ('Consulta la tabla de {que} de un cliente (por su código, nombre o CIF) o una tabla por su número. '
                    'articulo filtra por código o palabras (descripción, marca o grupo). Devuelve texto con la respuesta ya '
                    'preparada (líneas generales, de marca y de grupo, artículos y, si el artículo buscado no tiene línea '
                    'propia, qué se le aplica), o requiere_eleccion y la lista si el nombre es de varios clientes.')

def nodo(id_, nombre, tipo, version, pos, params, **extra):
    return {'parameters': params, 'id': id_, 'name': nombre, 'type': tipo,
            'typeVersion': version, 'position': pos, **extra}


ENTRADAS = ['accion', 'dato', 'codigo_cliente', 'codigo_tabla', 'articulo', 'cliente_factura',
            'codigo_marca', 'codigo_grupo', 'valor', 'fecha_desde', 'fecha_fin', 'confirmacion',
            'tipo', 'vence_desde', 'vence_hasta', 'caducadas', 'pagina']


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
        'workflowId': {'__rl': True, 'mode': 'id', 'value': WORKFLOW_ID},
        'workflowInputs': entradas(
            accion=accion,
            codigo_cliente="={{ $fromAI('codigo_cliente', 'Código de cliente (p. ej. 4300016289) o, si no lo tienes, su nombre o CIF tal como lo da el usuario; vacío si se da codigo_tabla', 'string', '') }}",
            codigo_tabla=f"={{{{ $fromAI('codigo_tabla', 'Código de la tabla de {que}, solo si el usuario lo da; si no, vacío', 'string', '') }}}}",
            articulo="={{ $fromAI('articulo', 'Código o palabras de la descripción, la marca o el grupo del artículo para filtrar; vacío para todos', 'string', '') }}",
            **extra),
    })


ACTUALIZAR_DESC = ('Da de alta o modifica una línea de {que} (un artículo, o una marca completa o un grupo). Primero '
                   'llámala sin confirmacion: devuelve vista_previa (con codigo_confirmacion), pregunta, sin_cambios o '
                   'error. Solo cuando el usuario haya confirmado la vista previa, llámala otra vez con los mismos datos '
                   'y confirmacion = codigo_confirmacion: devuelve resultado (guardado true/false). No borra líneas.')


def herramienta_actualizar(id_, nombre, pos, accion, que, valor=None, cliente_factura=False):
    """Herramienta de alta/modificación: llama a Consulta con accion=actualizar…"""
    extra = {}
    if valor:
        extra['valor'] = f"={{{{ $fromAI('valor', '{valor}, tal como lo dice el usuario (p. ej. 1,25)', 'string', '') }}}}"
    if cliente_factura:
        extra['cliente_factura'] = ("={{ $fromAI('cliente_factura', 'Cliente factura de la línea (0000000001 genérico, "
                                    "4400000173 Vicky Foods...): el consultado o el que elija el usuario; vacío si no se sabe', 'string', '') }}")
    return nodo(id_, nombre, '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, pos, {
        'description': ACTUALIZAR_DESC.format(que=que),
        'workflowId': {'__rl': True, 'mode': 'id', 'value': WORKFLOW_ID},
        'workflowInputs': entradas(
            accion=accion,
            codigo_cliente="={{ $fromAI('codigo_cliente', 'Código del cliente cuya tabla se cambia (p. ej. 4300016289) o, si no lo tienes, su nombre o CIF; vacío si se da codigo_tabla', 'string', '') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de la tabla, solo si el usuario lo da; si no, vacío', 'string', '') }}",
            articulo="={{ $fromAI('articulo', 'Código del artículo (p. ej. 14403), no su descripción; vacío si la línea es de marca o de grupo', 'string', '') }}",
            codigo_marca="={{ $fromAI('codigo_marca', 'Código de la marca, solo para una línea de marca completa o de grupo; si no, vacío', 'string', '') }}",
            codigo_grupo="={{ $fromAI('codigo_grupo', 'Código del grupo, solo para una línea de grupo; si no, vacío', 'string', '') }}",
            fecha_desde="={{ $fromAI('fecha_desde', 'Fecha desde dd/mm/aaaa; vacío = por defecto (alta: hoy; modificación: la de la línea)', 'string', '') }}",
            fecha_fin="={{ $fromAI('fecha_fin', 'Fecha fin dd/mm/aaaa; vacío = por defecto (alta: sin fin; modificación: la de la línea)', 'string', '') }}",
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


def api(id_, nombre, pos, url, parametros, timeout=15000):
    """HTTP Request a la API de AYC: respuesta como texto (un array vacío daría 0 items y el subflujo no
    devolvería nada) y sin cortar el flujo si falla (el error lo trata el Code siguiente).
    2 intentos con 0,3 s entre ellos: la API da a veces un 500 que se arregla al repetir (p. ej. con CARTAGENA).
    n8n reintenta también los 4xx, que siempre dan lo mismo: con 3 intentos y 1 s de espera, un 404 ("no hay
    tabla") tardaba 2,6 s; así tarda ~0,7 s. No se usa neverError porque entonces tampoco se reintentan los 500.
    Tiempo máximo 15 s por intento (antes 30 s × 3)."""
    return nodo(id_, nombre, 'n8n-nodes-base.httpRequest', 4.2, pos, {
        'method': 'GET',
        'url': url,
        'authentication': 'genericCredentialType',
        'genericAuthType': 'httpHeaderAuth',
        'sendQuery': True,
        'queryParameters': {'parameters': parametros + [{'name': 'subEmpresa', 'value': SUBEMPRESA}]},
        'options': {'response': {'response': {'responseFormat': 'text', 'outputPropertyName': 'data'}},
                    'timeout': timeout},
    }, credentials=CREDENCIAL, retryOnFail=True, maxTries=2, waitBetweenTries=300,
        onError='continueRegularOutput')


def codigo(id_, nombre, pos, *ficheros, modo=None):
    """Nodo Code con comun.js y uno o varios .js detrás (se concatenan; sin la línea module.exports de numero_es.js).
    modo: para los .js que hacen de dos nodos (clientes_tabla.js, lineas.js), se pone delante const MODO = '<modo>'."""
    js = (f"const MODO = '{modo}';\n" if modo else '') + '\n'.join((AQUI / f).read_text() for f in ('comun.js', *ficheros))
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
        'initialMessages': 'Hola 👋 Soy el asistente de clientes de AYC. Puedo buscar clientes por nombre, CIF o código, consultar sus precios especiales, descuentos y surtido, y darlos de alta o modificarlos (siempre con tu confirmación). ¿Qué necesitas? [📋 Cambios realizados](' + CAMBIOS_URL + ')',
        'options': {
            'title': COPIA['titulo'],
            'subtitle': 'ia-support · clientes, precios especiales, descuentos y surtidos',
            'inputPlaceholder': 'Ej.: busca Ñam Ñam / precios especiales del 4300016289…',
            'customCss': CSS_CHAT,
        },
    }, webhookId=COPIA['webhook'],
        credentials={'httpBasicAuth': {'id': 'AlbIaBasicAuth01', 'name': 'Albaranes IA - Basic Auth'}}),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e02', 'Agente clientes', '@n8n/n8n-nodes-langchain.agent', 2.2, [300, 0], {
        'options': {'systemMessage': SYSTEM, 'maxIterations': 10},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e03', 'OpenRouter', '@n8n/n8n-nodes-langchain.lmChatOpenRouter', 1, [0, 300], {
        'model': 'anthropic/claude-haiku-5.5',
        'options': {'temperature': 0.1},
    }, credentials=OPENROUTER),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e04', 'Memoria', '@n8n/n8n-nodes-langchain.memoryBufferWindow', 1.3, [200, 300], {
        'contextWindowLength': 20,
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e05', 'consultar_clientes', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [400, 300], {
        'description': TOOL_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': WORKFLOW_ID},
        'workflowInputs': entradas(
            accion='clientes',
            dato="={{ $fromAI('dato', 'Parte del nombre, CIF/NIF o código de cliente a buscar', 'string') }}"),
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
    herramienta_condiciones('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e18', 'consultar_surtido', [1000, 300],
                            'surtidos', 'surtido', descripcion=SURTIDO_DESC,
                            cliente_factura="={{ $fromAI('cliente_factura', 'Código del cliente factura (p. ej. 4400000173 de Vicky Foods, 0000000001 el genérico) para ver solo sus líneas; vacío para todas', 'string', '') }}"),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e64', 'consultar_clientes_tabla', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [1800, 300], {
        'description': CLIENTES_TABLA_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': WORKFLOW_ID},
        'workflowInputs': entradas(
            accion='clientesTabla',
            tipo="={{ $fromAI('tipo', 'Tipo de tabla: preciosEspeciales, descuentos o surtidos', 'string') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de la tabla', 'string') }}",
            dato="={{ $fromAI('dato', 'Filtro opcional: palabras del nombre, población, provincia, CIF o código; vacío para todos', 'string', '') }}"),
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e65', 'buscar_lineas', '@n8n/n8n-nodes-langchain.toolWorkflow', 2.2, [2000, 300], {
        'description': LINEAS_DESC,
        'workflowId': {'__rl': True, 'mode': 'id', 'value': WORKFLOW_ID},
        'workflowInputs': entradas(
            accion='lineas',
            tipo="={{ $fromAI('tipo', 'preciosEspeciales, descuentos o surtidos', 'string') }}",
            articulo="={{ $fromAI('articulo', 'Código del artículo o palabras de su descripción, marca o grupo; vacío si no se filtra por artículo', 'string', '') }}",
            codigo_marca="={{ $fromAI('codigo_marca', 'Código de la marca (p. ej. DULCES), solo si se conoce; vacío si no', 'string', '') }}",
            codigo_grupo="={{ $fromAI('codigo_grupo', 'Código del grupo (p. ej. GRANEA), solo si se conoce; vacío si no', 'string', '') }}",
            vence_desde="={{ $fromAI('vence_desde', 'Fecha fin mínima dd/mm/aaaa (por defecto hoy); vacío si no se pide', 'string', '') }}",
            vence_hasta="={{ $fromAI('vence_hasta', 'Fecha fin máxima dd/mm/aaaa: «las que vencen el 30/11» = 30/11/aaaa; vacío si no se pregunta por vencimientos', 'string', '') }}",
            caducadas="={{ $fromAI('caducadas', 'si para incluir las líneas ya caducadas; vacío si no', 'string', '') }}",
            codigo_tabla="={{ $fromAI('codigo_tabla', 'Número de tabla para ver solo sus líneas; vacío para todas', 'string', '') }}",
            pagina="={{ $fromAI('pagina', 'Página de 150 líneas: vacío o 1 la primera; 2 para «muestra las siguientes» tras la 1, etc.', 'string', '') }}"),
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e06', 'Consulta', 'n8n-nodes-base.executeWorkflowTrigger', 1.1, [0, 600], {
        'workflowInputs': {'values': [{'name': n} for n in ENTRADAS]},
    }),
    # Cliente por nombre o CIF en las herramientas de tablas: se resuelve aquí (resolver_cliente.js), sin otra vuelta
    # del agente. Entrada = Consulta con el código ya resuelto; los demás nodos leen Entrada.
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e70', 'Ver cliente', [-220, 900], 'resolver_cliente.js', modo='decidir'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e71', '¿Resolver cliente?', [0, 900], '={{ $json.resolver === true }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e72', 'API resolver cliente', [220, 1000], f'{API}/clientes/consultarClientes', [
        {'name': 'dato', 'value': '={{ $json.dato }}'},
    ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e73', 'Resolver cliente', [440, 1000], 'resolver_cliente.js', modo='resolver'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e74', '¿Cliente resuelto?', [660, 1000], '={{ $json.resuelto === true }}'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e75', 'Entrada', [0, 600], 'resolver_cliente.js', modo='entrada'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e11', '¿Condiciones?', [220, 600],
       f'={{{{ Object.keys({BASES}).includes($json.accion) }}}}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e07', 'API clientes', [660, 800], f'{API}/clientes/consultarClientes', [
        # La API distingue mayúsculas: "cartagena" no encuentra nada y "CARTAGENA" sí.
        {'name': 'dato', 'value': '={{ String($json.dato || "").trim().toUpperCase() }}'},
    ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e08', 'Normalizar', [880, 800], 'normalizar.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e54', '¿Clientes tabla?', [220, 1500], '={{ $json.accion === "clientesTabla" }}'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e55', 'Preparar clientes tabla', [440, 1400], 'clientes_tabla.js', modo='preparar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e56', '¿Clientes tabla preparado?', [660, 1400], '={{ !$json.error }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e57', 'API clientes tabla', [880, 1300],
        f'={{{{ "{API}/" + $json.base + "/listarClientes" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $json.codigo_tabla }}'},
        ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e58', 'Normalizar clientes tabla', [1100, 1300], 'clientes_tabla.js', modo='normalizar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e59', '¿Líneas?', [440, 1700], '={{ $json.accion === "lineas" }}'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e60', 'Preparar líneas', [660, 1600], 'lineas.js', modo='preparar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e61', '¿Líneas preparado?', [880, 1600], '={{ !$json.error }}'),
    # Sin tabla devuelve todas las tablas (3,5 MB en precios): 60 s de tiempo máximo.
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e62', 'API líneas', [1100, 1500],
        f'={{{{ "{API}/" + $json.base + "/listarProductos" }}}}', [
            {'name': 'codigoArticulo', 'value': '={{ $json.codigo_articulo }}'},
            {'name': 'codigoMarca', 'value': '={{ $json.codigo_marca }}'},
            {'name': 'codigoGrupo', 'value': '={{ $json.codigo_grupo }}'},
        ], timeout=60000),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e63', 'Normalizar líneas', [1320, 1500], 'lineas.js', modo='normalizar'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e12', '¿Buscar tabla?', [440, 500],
       '={{ !String($json.codigo_tabla || "").trim() && !!String($json.codigo_cliente || "").trim() }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e13', 'API tabla', [660, 400],
        f'={{{{ "{API}/" + ({BASES})[$json.accion] + "/consultar" }}}}', [
            {'name': 'codigoCliente', 'value': '={{ String($json.codigo_cliente || "").trim() }}'},
        ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e14', 'Tabla', [880, 500], 'tabla.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e30', '¿Actualizar?', [1100, 500],
       '={{ String($("Entrada").first().json.accion || "").startsWith("actualizar") }}'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e15', '¿Hay tabla?', [1320, 500], '={{ !!$json.tabla }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e16', 'API productos', [1540, 400],
        f'={{{{ "{API}/" + $("Entrada").first().json.accion + "/listarProductos" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $json.tabla.codigo }}'},
        ]),
    # Artículo buscado sin línea propia en la tabla: su marca y su grupo, de sus líneas en todas las tablas.
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e50', 'Ver artículo', [1760, 400], 'ver_articulo.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e51', '¿Buscar artículo?', [1980, 400], '={{ $json.buscar === true }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e52', 'API artículo', [2200, 300],
        f'={{{{ "{API}/" + $json.base + "/listarProductos" }}}}', [
            {'name': 'codigoArticulo', 'value': '={{ $json.codigo }}'},
        ], timeout=60000),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e19', '¿Surtido?', [2420, 500],
       '={{ $("Entrada").first().json.accion === "surtidos" }}'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e17', 'Normalizar condiciones', [2640, 600], 'normalizar_condiciones.js'),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e20', 'Normalizar surtido', [2640, 400], 'normalizar_surtido.js'),
    # --- Altas y modificaciones (accion = actualizar…), detrás de ¿Actualizar?
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e33', 'Preparar actualización', [770, 1100],
           'numero_es.js', 'preparar_actualizacion.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e34', '¿Preparado?', [990, 1100], '={{ !$json.error }}'),
    # Clientes que tienen la tabla, para la vista previa (Plan actualización lo lee por el nombre del nodo).
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e53', 'API clientes act', [1210, 1000],
        f'={{{{ "{API}/" + $json.base + "/listarClientes" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $json.tabla.codigo }}'},
        ]),
    # Surtidos: la tabla entera (son pocas líneas), para saber qué clientes factura hay y cuáles solo venden sus propios
    # productos (filtrarProveedorSN); Plan actualización filtra las del producto.
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e35', 'API líneas act', [1430, 1000],
        f'={{{{ "{API}/" + $("Preparar actualización").first().json.base + "/listarProductos" }}}}', [
            {'name': 'codigoTabla', 'value': '={{ $("Preparar actualización").first().json.tabla.codigo }}'},
            {'name': 'codigoArticulo', 'value': '={{ $("Preparar actualización").first().json.base === "surtidos" ? "" : $("Preparar actualización").first().json.producto.codigoArticulo }}'},
            {'name': 'codigoMarca', 'value': '={{ $("Preparar actualización").first().json.base === "surtidos" ? "" : $("Preparar actualización").first().json.producto.codigoMarca }}'},
            {'name': 'codigoGrupo', 'value': '={{ $("Preparar actualización").first().json.base === "surtidos" ? "" : $("Preparar actualización").first().json.producto.codigoGrupo }}'},
        ]),
    # Con artículo: sus proveedores y su código interno (articulos/listarProveedores, 03/12/2026), para saber si existe y
    # si un cliente factura que solo vende sus productos lo puede llevar. Plan actualización lee los dos nodos por su nombre.
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb0', '¿Proveedores?', [1540, 1200],
       '={{ !!$("Preparar actualización").first().json.producto.codigoArticulo }}'),
    api('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4eb1', 'API proveedores act', [1650, 1300], f'{API}/articulos/listarProveedores', [
        {'name': 'codigoArticulo', 'value': '={{ $("Preparar actualización").first().json.producto.codigoArticulo }}'},
    ]),
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e36', 'Plan actualización', [1760, 1100], 'plan_actualizacion.js'),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e37', '¿Ejecutar?', [1870, 1100], '={{ $json.ejecutar === true }}'),
    # POST sin reintentos (no repetir un alta). 'Send Body' fijo a true y cuerpo en modo JSON: como expresión, n8n
    # no lo evalúa y manda el POST vacío.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e38', 'API actualizar', 'n8n-nodes-base.httpRequest', 4.2, [2090, 1000], {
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
    codigo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e39', 'Resultado actualización', [2310, 1000], 'resultado_actualizacion.js'),
    # Registro de cambios en la Data Table (se crea la primera vez). Si falla, el cambio ya está hecho: se avisa.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e40', 'Tabla registro', 'n8n-nodes-base.dataTable', 1.1, [2530, 1000], {
        'resource': 'table',
        'operation': 'create',
        'tableName': REGISTRO,
        'columns': {'column': [{'name': n, 'type': tipo} for n, tipo in COLUMNAS_REGISTRO]},
        'options': {'createIfNotExists': True},
    }, onError='continueRegularOutput'),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e41', 'Registro', 'n8n-nodes-base.dataTable', 1.1, [2750, 1000], {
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
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e43', 'Sin ejecutar', 'n8n-nodes-base.code', 2, [2090, 1250], {
        'jsCode': 'return $input.all();\n',
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4e42', 'Respuesta actualización', 'n8n-nodes-base.code', 2, [2970, 1000], {
        'jsCode': ("const r = $('Resultado actualización').first().json.respuesta;\n"
                   "const reg = $input.first().json;\n"
                   "return [{ json: { ...r, registro: reg.error ? 'No se ha podido apuntar en el registro de cambios.' "
                   ": 'Apuntado en el registro de cambios.' } }];\n"),
    }),
    # Página "Cambios realizados" (GET con Basic Auth): filas del último año, más recientes primero, en HTML.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea0', 'Cambios realizados', 'n8n-nodes-base.webhook', 2.1, [0, 1500], {
        'httpMethod': 'GET',
        'path': COPIA['cambios'],
        'authentication': 'basicAuth',
        'responseMode': 'responseNode',
        'options': {},
    }, webhookId=COPIA['webhook_cambios'],
        credentials={'httpBasicAuth': {'id': 'AlbIaBasicAuth01', 'name': 'Albaranes IA - Basic Auth'}}),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea1', 'Leer cambios', 'n8n-nodes-base.dataTable', 1.1, [220, 1500], {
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
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea2', 'Página cambios', 'n8n-nodes-base.code', 2, [440, 1500], {
        'jsCode': (AQUI / 'cambios.js').read_text(),
    }),
    si('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea6', '¿Exportar?', [660, 1500],
       '={{ $("Cambios realizados").first().json.query.formato === "xlsx" }}'),
    # Exportación: las mismas filas (con los filtros de la página) a .xlsx, como descarga.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea7', 'Hoja de cálculo', 'n8n-nodes-base.convertToFile', 1.1, [880, 1400], {
        'operation': 'xlsx',
        'binaryPropertyName': 'data',
        'options': {'fileName': '={{ "cambios-ayc-" + $now.setZone("Europe/Madrid").toFormat("yyyyMMdd-HHmm") + ".xlsx" }}',
                    'sheetName': 'Cambios', 'headerRow': True},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea8', 'Descargar hoja', 'n8n-nodes-base.respondToWebhook', 1.4, [1100, 1400], {
        'respondWith': 'binary',
        'inputDataFieldName': 'data',
        'options': {'responseHeaders': {'entries': [
            {'name': 'Content-Type', 'value': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'},
            {'name': 'Content-Disposition', 'value': '={{ "attachment; filename=\\"" + $binary.data.fileName + "\\"" }}'},
            {'name': 'Cache-Control', 'value': 'no-store'}]}},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea3', 'Responder cambios', 'n8n-nodes-base.respondToWebhook', 1.4, [880, 1600], {
        'respondWith': 'text',
        'responseBody': '={{ $json.html }}',
        'options': {'responseHeaders': {'entries': [{'name': 'Content-Type', 'value': 'text/html; charset=utf-8'},
                                                    {'name': 'Cache-Control', 'value': 'no-store'}]}},
    }),
    # Histórico de 1 año: cada día a las 3:00 se borran las filas con más de 12 meses.
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea4', 'Cada día', 'n8n-nodes-base.scheduleTrigger', 1.2, [0, 1700], {
        'rule': {'interval': [{'field': 'days', 'daysInterval': 1, 'triggerAtHour': 3}]},
    }),
    nodo('3f6a1c52-7d0e-4b8a-9c11-0a1b2c3d4ea5', 'Borrar cambios de más de 1 año', 'n8n-nodes-base.dataTable', 1.1, [220, 1700], {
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


connections = {
    'Chat': enlace('Agente clientes'),
    'OpenRouter': enlace('Agente clientes', 'ai_languageModel'),
    'Memoria': enlace('Agente clientes', 'ai_memory'),
    'consultar_clientes': enlace('Agente clientes', 'ai_tool'),
    'consultar_precios_especiales': enlace('Agente clientes', 'ai_tool'),
    'consultar_descuentos': enlace('Agente clientes', 'ai_tool'),
    'consultar_surtido': enlace('Agente clientes', 'ai_tool'),
    'actualizar_precio_especial': enlace('Agente clientes', 'ai_tool'),
    'actualizar_descuento': enlace('Agente clientes', 'ai_tool'),
    'actualizar_surtido': enlace('Agente clientes', 'ai_tool'),
    'consultar_clientes_tabla': enlace('Agente clientes', 'ai_tool'),
    'buscar_lineas': enlace('Agente clientes', 'ai_tool'),
    'Consulta': enlace('Ver cliente'),
    'Ver cliente': enlace('¿Resolver cliente?'),
    '¿Resolver cliente?': bifurca('API resolver cliente', 'Entrada'),
    'API resolver cliente': enlace('Resolver cliente'),
    'Resolver cliente': enlace('¿Cliente resuelto?'),
    '¿Cliente resuelto?': bifurca('Entrada', 'Sin ejecutar'),
    'Entrada': enlace('¿Condiciones?'),
    'Preparar actualización': enlace('¿Preparado?'),
    '¿Preparado?': bifurca('API clientes act', 'Sin ejecutar'),
    'API clientes act': enlace('API líneas act'),
    'API líneas act': enlace('¿Proveedores?'),
    '¿Proveedores?': bifurca('API proveedores act', 'Plan actualización'),
    'API proveedores act': enlace('Plan actualización'),
    'Plan actualización': enlace('¿Ejecutar?'),
    '¿Ejecutar?': bifurca('API actualizar', 'Sin ejecutar'),
    'API actualizar': enlace('Resultado actualización'),
    'Resultado actualización': enlace('Tabla registro'),
    'Tabla registro': enlace('Registro'),
    'Registro': enlace('Respuesta actualización'),
    '¿Condiciones?': bifurca('¿Buscar tabla?', '¿Clientes tabla?'),
    '¿Clientes tabla?': bifurca('Preparar clientes tabla', '¿Líneas?'),
    'Preparar clientes tabla': enlace('¿Clientes tabla preparado?'),
    '¿Clientes tabla preparado?': bifurca('API clientes tabla', 'Sin ejecutar'),
    'API clientes tabla': enlace('Normalizar clientes tabla'),
    '¿Líneas?': bifurca('Preparar líneas', 'API clientes'),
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
    'Cambios realizados': enlace('Leer cambios'),
    'Leer cambios': enlace('Página cambios'),
    'Página cambios': enlace('¿Exportar?'),
    '¿Exportar?': bifurca('Hoja de cálculo', 'Responder cambios'),
    'Hoja de cálculo': enlace('Descargar hoja'),
    'Cada día': enlace('Borrar cambios de más de 1 año'),
}

flujo = {'id': WORKFLOW_ID, 'name': COPIA['nombre'], 'nodes': nodes, 'connections': connections,
         'settings': {'executionOrder': 'v1'}, 'pinData': {}}
(AQUI / COPIA['fichero']).write_text(json.dumps(flujo, ensure_ascii=False, indent=2) + '\n')
print(f"{COPIA['fichero']} generado ({WORKFLOW_ID})")
