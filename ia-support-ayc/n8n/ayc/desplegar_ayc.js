// Despliegue de los flujos del chat en el n8n de AYC desde el navegador (29/12/2026): a ese n8n solo se llega por su
// VPN, que va en Chrome, así que no hay SSH ni n8n import:workflow como en ia-support.
// Se pega (o se inyecta) en la consola de una pestaña con el n8n de AYC abierto y la sesión iniciada. Añade un panel
// con: la clave de la API pública de n8n (Ajustes → n8n API; no se guarda), los JSON generados con
// `python3 build_workflow.py ayc` y el botón "Desplegar". Para cada fichero, por orden (herramientas, registro, chat):
//   - busca el flujo por su nombre: si existe, lo sustituye (PUT, mismo ID: no cambia ninguna referencia);
//     si no, lo crea (POST: n8n le pone un ID nuevo, que se enseña para apuntarlo en build_workflow.py);
//   - lo publica (activate), salvo que se desmarque.
// Las credenciales no se tocan: los nodos llevan los ID de las de AYC (SERVIDORES['ayc'] en build_workflow.py).
(() => {
  const ID = 'despliegue-ayc';
  document.getElementById(ID)?.remove();
  const caja = document.createElement('div');
  caja.id = ID;
  caja.style.cssText = 'position:fixed;top:12px;right:12px;z-index:99999;width:440px;max-height:85vh;overflow:auto;'
    + 'background:#fff;border:2px solid #1f6feb;border-radius:8px;padding:12px;font:13px system-ui;box-shadow:0 4px 16px #0004';
  caja.innerHTML = `
    <b>Despliegue del chat de AYC</b> <button id="${ID}-x" style="float:right">×</button>
    <p style="margin:6px 0">Clave de la API de n8n: <input id="${ID}-k" type="password" style="width:100%"></p>
    <p style="margin:6px 0">Flujos (JSON de n8n/ayc): <input id="${ID}-f" type="file" multiple accept=".json"></p>
    <label><input id="${ID}-p" type="checkbox" checked> Publicar después de subir</label>
    <p><button id="${ID}-b">Desplegar</button></p>
    <pre id="${ID}-l" style="white-space:pre-wrap;background:#f6f8fa;padding:6px;margin:0"></pre>`;
  document.body.appendChild(caja);
  const $ = (s) => document.getElementById(`${ID}-${s}`);
  const log = (t) => { $('l').textContent += `${t}\n`; console.log('[despliegue AYC]', t); };
  $('x').onclick = () => caja.remove();

  async function api(metodo, ruta, cuerpo) {
    const r = await fetch(`/api/v1${ruta}`, {
      method: metodo,
      headers: { 'X-N8N-API-KEY': $('k').value.trim(), 'Content-Type': 'application/json', accept: 'application/json' },
      ...(cuerpo ? { body: JSON.stringify(cuerpo) } : {}),
    });
    const texto = await r.text();
    if (!r.ok) throw new Error(`${metodo} ${ruta} → ${r.status} ${texto.slice(0, 300)}`);
    return texto ? JSON.parse(texto) : {};
  }
  async function porNombre(nombre) {
    let cursor = '';
    do {
      const d = await api('GET', `/workflows?limit=250${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`);
      const w = (d.data || []).filter((x) => x.name === nombre);
      if (w.length > 1) throw new Error(`Hay ${w.length} flujos llamados «${nombre}»: deja solo uno.`);
      if (w.length) return w[0];
      cursor = d.nextCursor;
    } while (cursor);
    return null;
  }
  // Orden: herramientas y registro antes que el chat (el chat llama a herramientas).
  const orden = (n) => (n.includes('herramientas') ? 0 : n.includes('registro') ? 1 : 2);

  $('b').onclick = async () => {
    $('l').textContent = '';
    const ficheros = [...$('f').files].sort((a, b) => orden(a.name) - orden(b.name));
    if (!$('k').value.trim() || !ficheros.length) return log('Falta la clave o los ficheros.');
    for (const f of ficheros) {
      try {
        const w = JSON.parse(await f.text());
        // El ID del propio flujo no cuenta (no se envía: al crearlo lo pone n8n).
        const pend = JSON.stringify({ ...w, id: undefined }).match(/PENDIENTE/g);
        if (pend) throw new Error(`${f.name} tiene ${pend.length} ID PENDIENTE: apúntalos en build_workflow.py y regenera.`);
        const cuerpo = { name: w.name, nodes: w.nodes, connections: w.connections, settings: w.settings || { executionOrder: 'v1' } };
        const ya = await porNombre(w.name);
        const r = ya ? await api('PUT', `/workflows/${ya.id}`, cuerpo) : await api('POST', '/workflows', cuerpo);
        log(`${ya ? 'Actualizado' : 'CREADO'} «${w.name}»: ID ${r.id}${ya ? '' : '  ← apúntalo si es el de herramientas'}`);
        if ($('p').checked) {
          await api('POST', `/workflows/${r.id}/activate`);
          log('  publicado');
        }
      } catch (e) {
        log(`ERROR en ${f.name}: ${e.message}`);
        return log('Parado: no se sigue con los demás.');
      }
    }
    log('Hecho.');
  };
  log('Listo: pon la clave, elige los JSON y pulsa Desplegar.');
})();
