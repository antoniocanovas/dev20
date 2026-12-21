"""Genera un flujo temporal de n8n (id TmpSurtidoAYC01 por defecto) a partir de los flujos generados en n8n/, para
probarlo con `n8n execute` sin tocar los publicados. Lo usa pruebas/n8n_tmp.sh.

    python3 flujo_tmp.py subflujo '<json con las entradas de Consulta>' salida.json
    python3 flujo_tmp.py agente   '<mensaje del usuario>'                salida.json
    python3 flujo_tmp.py pagina   '<query de la página, en json>'         salida.json

- subflujo: el flujo de herramientas (chat-ia-clientes-ayc-herramientas.json) con *Consulta* cambiada por un Code
  con las entradas fijas (accion, dato, codigo_cliente, codigo_tabla, articulo...).
- agente: el flujo del chat (chat-ia-clientes-ayc.json) sin el nodo Chat: el agente con su modelo, memoria y
  herramientas (que llaman al flujo PUBLICADO AycHerramientas1, así que hay que instalar antes la versión a probar), y
  el mensaje en un Code. Cada ejecución es una conversación nueva (la memoria no se conserva entre ejecuciones).
- pagina: la página "Informe de vencimientos" del flujo del registro (21/12/2026), con el webhook cambiado por un Code
  con la query ({"tipo": "surtidos", "hasta": "31/12/2026"}) y sin los nodos que responden al webhook.
"""
import json
import os
import sys
from pathlib import Path

# COPIA=02 usa la copia de pruebas (sus herramientas llaman al flujo AycHerramientas2).
BASE = 'chat-ia-clientes-ayc-02' if os.environ.get('COPIA') == '02' else 'chat-ia-clientes-ayc'
N8N_DIR = Path(__file__).resolve().parent.parent / 'n8n'
TMP_ID = os.environ.get('TMP_ID', 'TmpSurtidoAYC01')

modo, entrada, salida = sys.argv[1:4]
w = json.loads((N8N_DIR / (BASE + {'subflujo': '-herramientas.json', 'pagina': '-registro.json'}.get(modo, '.json'))).read_text())
inicio = {'parameters': {}, 'id': 'tmp0', 'name': 'Inicio', 'type': 'n8n-nodes-base.manualTrigger',
          'typeVersion': 1, 'position': [-400, 0]}

if modo == 'subflujo':
    nodos = list(w['nodes'])
    for n in nodos:
        if n['name'] == 'Consulta':
            n.update(type='n8n-nodes-base.code', typeVersion=2,
                     parameters={'jsCode': 'return [{json:%s}];' % json.dumps(json.loads(entrada), ensure_ascii=False)})
    primero = 'Consulta'
elif modo == 'agente':
    nodos = [n for n in w['nodes'] if n['name'] != 'Chat']
    for n in nodos:
        if n['name'] == 'Memoria':
            n['parameters'].update(sessionIdType='customKey', sessionKey='tmp-pruebas')
    nodos.append({'parameters': {'jsCode': 'return [{json:%s}];' % json.dumps(
        {'chatInput': entrada, 'sessionId': 'tmp-pruebas'}, ensure_ascii=False)},
        'id': 'tmp1', 'name': 'Mensaje', 'type': 'n8n-nodes-base.code', 'typeVersion': 2, 'position': [-200, 0]})
    primero = 'Mensaje'
elif modo == 'pagina':
    cadena = {'Informe vencimientos', 'Entrada', 'Preparar líneas', '¿Líneas preparado?', 'API líneas',
              'Normalizar líneas', 'Página vencimientos'}
    nodos = [n for n in w['nodes'] if n['name'] in cadena]
    for n in nodos:
        if n['name'] == 'Informe vencimientos':
            n.update(type='n8n-nodes-base.code', typeVersion=2, credentials={},
                     parameters={'jsCode': 'return [{json:%s}];' % json.dumps({'query': json.loads(entrada)}, ensure_ascii=False)})
            n.pop('webhookId', None)
    primero = 'Informe vencimientos'
else:
    sys.exit(f'modo desconocido: {modo}')

nombres = {n['name'] for n in nodos}
conexiones = {k: v for k, v in w['connections'].items() if k in nombres}
if modo == 'pagina':
    conexiones.pop('Página vencimientos', None)
conexiones['Inicio'] = {'main': [[{'node': primero, 'type': 'main', 'index': 0}]]}
if modo == 'agente':
    # Como el chat real: por ¿Nuevo? (comando /nuevo, desde el 21/12/2026) si el flujo lo tiene.
    primero_chat = '¿Nuevo?' if '¿Nuevo?' in nombres else 'Agente clientes'
    conexiones['Mensaje'] = {'main': [[{'node': primero_chat, 'type': 'main', 'index': 0}]]}
Path(salida).write_text(json.dumps({'id': TMP_ID, 'name': 'TMP pruebas AYC', 'nodes': [inicio] + nodos,
                                    'connections': conexiones, 'settings': {'executionOrder': 'v1'}, 'pinData': {}},
                                   ensure_ascii=False))
