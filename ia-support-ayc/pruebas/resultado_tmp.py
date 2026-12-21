"""Resume la salida de `n8n execute --rawOutput`: herramientas llamadas por el agente y salida del último nodo."""
import json
import os
import sys

s = open(sys.argv[1]).read()
try:
    rd = json.loads(s[s.find('{'):])['data']['resultData']
except Exception as e:
    sys.exit(f'No se pudo leer la ejecución ({e}):\n{s[-1500:]}')
for nombre, runs in rd['runData'].items():
    if nombre.startswith(('consultar_', 'actualizar_', 'buscar_')):
        for r in runs:
            print('  [herramienta]', nombre, json.dumps(r.get('inputOverride', {}), ensure_ascii=False)[:250])
# Tokens de cada llamada al modelo (nodo Claude desde el 20/12/2026; antes OpenRouter) y total.
llamadas = []
for x in rd['runData'].get('Claude', []) + rd['runData'].get('OpenRouter', []):
    j = (x.get('data', {}).get('ai_languageModel') or [[{}]])[0][0].get('json', {})
    u = j.get('tokenUsage') or j.get('response', {}).get('tokenUsage') or {}
    llamadas.append((u.get('promptTokens', 0), u.get('completionTokens', 0)))
if llamadas:
    print(f'  [tokens] llamadas={len(llamadas)} entrada={sum(p for p, _ in llamadas)} salida={sum(c for _, c in llamadas)} {llamadas}')
ultimo = rd['lastNodeExecuted']
j = rd['runData'][ultimo][0]['data']['main'][0][0]['json']
if 'output' in j:
    print(j['output'])
elif 'html' in j:
    # Página (modo pagina): el HTML a un fichero (PAGINA_HTML, por defecto pagina_tmp.html junto a la salida).
    destino = os.environ.get('PAGINA_HTML') or os.path.join(os.path.dirname(sys.argv[1]), 'pagina_tmp.html')
    open(destino, 'w').write(j['html'])
    filas = rd['runData'].get('Normalizar líneas', [{}])[0].get('data', {}).get('main', [[{}]])[0][0].get('json', {})
    print(ultimo, '|', {k: v for k, v in filas.items() if k != 'filas'}, '| HTML en', destino)
elif 'texto' in j:
    print(ultimo, '|', json.dumps({k: v for k, v in j.items() if k != 'texto'}, ensure_ascii=False)[:400])
    print(j['texto'])
else:
    for k in ('productos', 'resultados', 'lineas', 'por_tabla', 'clientes'):
        if isinstance(j.get(k), list):
            j[k] = f'{len(j[k])} → ' + json.dumps(j[k][:3], ensure_ascii=False)
    print(ultimo, '|', json.dumps(j, ensure_ascii=False)[:1500])
