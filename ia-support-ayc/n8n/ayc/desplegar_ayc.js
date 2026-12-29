// Despliegue de los flujos del chat en el n8n de AYC desde el navegador (29/12/2026): a ese n8n solo se llega por su
// VPN, que va en Chrome, así que no hay SSH ni n8n import:workflow como en ia-support.
// Se carga en la consola de una pestaña con el n8n de AYC abierto y la sesión iniciada. Añade un panel con: la clave
// de la API pública de n8n (Ajustes → n8n API; no se guarda), los flujos generados con `python3 build_workflow.py ayc`
// y el botón "Desplegar". Los flujos se eligen como ficheros o, desde el escritorio remoto de la VPN (no se pueden
// subir ficheros), se leen de una URL temporal (?f=herramientas|registro|chat; window.AYC_URL la rellena).
// Para cada flujo, por orden (herramientas, registro, chat):
//   - busca el flujo por su nombre: si existe, lo sustituye (PUT, mismo ID: no cambia ninguna referencia);
//     si no, lo crea (POST: n8n le pone un ID nuevo, que se enseña para apuntarlo en build_workflow.py);
//   - lo publica (activate), salvo que se desmarque.
// Los ID que dependen del n8n de AYC llegan como POR_NOMBRE y se ponen aquí: el de cada credencial, buscándola por su
// nombre y tipo (/rest/credentials, con la sesión del navegador), y el del flujo de herramientas en el chat, por su nombre
// (se sube antes). Las credenciales se crean a mano en AYC con los nombres de SERVIDORES['ayc'] en build_workflow.py.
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
    <p style="margin:6px 0">URL de los flujos: <input id="${ID}-u" style="width:100%" value="${window.AYC_URL || ''}"></p>
    <p style="margin:6px 0">${['herramientas', 'registro', 'chat'].map((f) => `<label><input type="checkbox" class="${ID}-c" value="${f}" checked> ${f}</label>`).join(' ')}</p>
    <p style="margin:6px 0">o ficheros (JSON de n8n/ayc): <input id="${ID}-f" type="file" multiple accept=".json"></p>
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
  // Credenciales del n8n (API interna, con la cookie de la sesión y el browser-id que guarda la interfaz).
  let credenciales = null;
  async function credencial(tipo, nombre) {
    if (!credenciales) {
      const r = await fetch('/rest/credentials', { headers: { 'browser-id': localStorage.getItem('n8n-browserId') || '' } });
      if (!r.ok) throw new Error(`no se pueden leer las credenciales (${r.status})`);
      credenciales = (await r.json()).data || [];
    }
    const c = credenciales.filter((x) => x.type === tipo && x.name === nombre);
    if (c.length !== 1) throw new Error(`${c.length ? 'hay varias credenciales' : 'no hay ninguna credencial'} «${nombre}» de tipo ${tipo}`);
    return c[0].id;
  }
  async function resolver(w) {
    for (const n of w.nodes) {
      for (const [tipo, c] of Object.entries(n.credentials || {})) {
        if (c.id === 'POR_NOMBRE') c.id = await credencial(tipo, c.name);
      }
      const wf = n.parameters?.workflowId;
      if (wf && wf.value === 'POR_NOMBRE') {
        const h = await porNombre(`${w.name} · herramientas`);
        if (!h) throw new Error(`no existe el flujo «${w.name} · herramientas»: súbelo antes`);
        wf.value = h.id;
      }
    }
  }
  // Orden: herramientas y registro antes que el chat (el chat llama a herramientas).
  const orden = (n) => (n.includes('herramientas') ? 0 : n.includes('registro') ? 1 : 2);

  $('b').onclick = async () => {
    $('l').textContent = '';
    const url = $('u').value.trim();
    const ficheros = url
      ? [...document.querySelectorAll(`.${ID}-c:checked`)].map((c) => ({ name: c.value, text: async () => {
        const r = await fetch(`${url}${url.includes('?') ? '&' : '?'}f=${c.value}`);
        if (!r.ok) throw new Error(`no se puede leer ${c.value} de la URL (${r.status})`);
        return r.text();
      } }))
      : [...$('f').files];
    ficheros.sort((a, b) => orden(a.name) - orden(b.name));
    if (!$('k').value.trim() || !ficheros.length) return log('Falta la clave o los flujos.');
    for (const f of ficheros) {
      try {
        const w = JSON.parse(await f.text());
        await resolver(w);
        // Solo los ID (credenciales y llamadas a otros flujos): "pendiente" sale también en comentarios del código.
        const pend = w.nodes.flatMap((n) => [...Object.values(n.credentials || {}).map((c) => c.id), n.parameters?.workflowId?.value])
          .filter((v) => v === 'POR_NOMBRE' || v === 'PENDIENTE');
        if (pend.length) throw new Error(`${f.name}: quedan ${pend.length} ID sin resolver.`);
        const cuerpo = { name: w.name, nodes: w.nodes, connections: w.connections, settings: w.settings || { executionOrder: 'v1' } };
        const ya = await porNombre(w.name);
        const r = ya ? await api('PUT', `/workflows/${ya.id}`, cuerpo) : await api('POST', '/workflows', cuerpo);
        log(`${ya ? 'Actualizado' : 'Creado'} «${w.name}» (ID ${r.id})`);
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
