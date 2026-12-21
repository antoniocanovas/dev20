// Página "Cambios realizados": recibe las filas de la Data Table "Cambios ERP AYC" (último año, más recientes
// primero). Sin ?formato=xlsx devuelve { html } para "Responder cambios"; con ?formato=xlsx devuelve una fila por
// cambio (columnas de la hoja), filtradas con los mismos q/tipo/usuario/resultado de la página, para "Hoja de cálculo".
// Sin nada guardado en el navegador: la página va en un marco aislado (sandbox de n8n), donde localStorage no funciona.
const filas = $input.all().map(i => i.json).filter(f => f && f.id !== undefined);
const query = $('Cambios realizados').first().json.query || {};

const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fechaHora = v => {
  const d = DateTime.fromISO(String(v || '')).setZone('Europe/Madrid');
  return d.isValid ? d.toFormat('dd/MM/yyyy HH:mm') : esc(v);
};
const fin = v => (v === '31/12/2500' ? 'sin fin' : v);
const OPERACION = { alta: 'Alta', modificacion: 'Modificación' };
const TIPO = { 'precios especiales': 'Precio especial', descuentos: 'Descuento', surtido: 'Surtido' };

const textoBusqueda = f => [f.usuario, TIPO[f.tipo] || f.tipo, f.codigo_tabla, f.codigo_cliente, f.cliente_factura,
  f.producto, OPERACION[f.operacion] || f.operacion, f.valor_anterior, f.valor_nuevo, f.fecha_desde, f.fecha_fin, f.mensaje]
  .join(' ').toLowerCase();

if (query.formato === 'xlsx') {
  const q = String(query.q || '').trim().toLowerCase();
  const elegidas = filas.filter(f => (!q || textoBusqueda(f).includes(q)) && (!query.tipo || f.tipo === query.tipo) &&
    (!query.usuario || f.usuario === query.usuario) &&
    (!query.resultado || (f.resultado === 'ok' ? 'ok' : 'error') === query.resultado));
  const hoja = elegidas.map(f => ({
    'Fecha': fechaHora(f.fecha),
    'Usuario': f.usuario || '',
    'Tipo': TIPO[f.tipo] || f.tipo || '',
    'Tabla': f.codigo_tabla ?? '',
    'Cliente': f.codigo_cliente || '',
    'Subdistribuidor': f.cliente_factura || '',
    'Producto': f.producto || '',
    'Operación': OPERACION[f.operacion] || f.operacion || '',
    'Valor anterior': f.valor_anterior || '',
    'Valor nuevo': f.valor_nuevo || '',
    'Fecha desde': f.fecha_desde || '',
    'Fecha fin': fin(f.fecha_fin || ''),
    'Resultado': f.resultado === 'ok' ? 'Guardado' : 'Error',
    'Mensaje': f.mensaje || '',
    'Petición': f.peticion || '',
  }));
  // Sin filas, una fila que lo diga: Convertir a fichero sin entradas no devolvería nada y el navegador esperaría.
  return (hoja.length ? hoja : [{ 'Fecha': 'No hay cambios con estos filtros' }]).map(json => ({ json }));
}

const opciones = (campo, nombres) => [...new Set(filas.map(f => f[campo]).filter(Boolean))].sort()
  .map(v => `<option value="${esc(v)}">${esc(nombres ? nombres[v] || v : v)}</option>`).join('');

const cuerpo = filas.map(f => {
  const ok = f.resultado === 'ok';
  const valores = f.valor_anterior || f.valor_nuevo
    ? `${esc(f.valor_anterior || '—')} → <b>${esc(f.valor_nuevo || '—')}</b>` : '';
  const buscar = textoBusqueda(f);
  return `<tr data-tipo="${esc(f.tipo)}" data-usuario="${esc(f.usuario)}" data-resultado="${ok ? 'ok' : 'error'}" data-buscar="${esc(buscar)}">
<td class="nw">${fechaHora(f.fecha)}</td>
<td>${esc(f.usuario)}</td>
<td>${esc(TIPO[f.tipo] || f.tipo)}</td>
<td class="num">${esc(f.codigo_tabla)}</td>
<td class="nw">${esc(f.codigo_cliente)}${f.cliente_factura ? `<div class="sub">subdistribuidor ${esc(f.cliente_factura)}</div>` : ''}</td>
<td>${esc(f.producto)}</td>
<td>${esc(OPERACION[f.operacion] || f.operacion)}</td>
<td class="nw">${valores}</td>
<td class="nw">${esc(f.fecha_desde)} – ${esc(fin(f.fecha_fin))}</td>
<td><span class="estado ${ok ? 'ok' : 'error'}">${ok ? 'Guardado' : 'Error'}</span>${ok ? '' : `<div class="sub">${esc(f.mensaje)}</div>`}
${f.peticion ? `<details><summary>petición</summary><code>${esc(f.peticion)}</code></details>` : ''}</td>
</tr>`;
}).join('\n');

const ahora = DateTime.now().setZone('Europe/Madrid').toFormat('dd/MM/yyyy HH:mm');
const html = `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cambios realizados · AYC</title>
<style>
:root { --fondo:#f6f7f9; --papel:#fff; --texto:#1f2328; --suave:#636c76; --borde:#d8dee4; --acento:#0b5cad;
  --ok:#1a7f37; --ok-f:#dafbe1; --err:#cf222e; --err-f:#ffebe9; }
@media (prefers-color-scheme: dark) { :root { --fondo:#0d1117; --papel:#161b22; --texto:#e6edf3; --suave:#8d96a0;
  --borde:#30363d; --acento:#4493f8; --ok:#3fb950; --ok-f:#12261e; --err:#f85149; --err-f:#2d1416; } }
* { box-sizing: border-box; }
body { margin:0; background:var(--fondo); color:var(--texto); font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; }
header { padding:20px 16px 8px; max-width:1400px; margin:0 auto; }
h1 { margin:0 0 4px; font-size:22px; }
.nota { color:var(--suave); margin:0; }
.filtros { display:flex; flex-wrap:wrap; gap:8px; padding:12px 16px; max-width:1400px; margin:0 auto; }
.filtros input, .filtros select { font:inherit; padding:7px 10px; border:1px solid var(--borde); border-radius:6px;
  background:var(--papel); color:var(--texto); }
.filtros input { flex:1 1 240px; min-width:0; }
.contador { align-self:center; color:var(--suave); }
.exportar { align-self:center; margin-left:auto; padding:7px 14px; border-radius:6px; background:var(--acento); color:#fff;
  font-weight:600; text-decoration:none; white-space:nowrap; }
.exportar:hover { filter:brightness(1.1); }
.marco { max-width:1400px; margin:0 auto 24px; padding:0 16px; }
.tabla { overflow-x:auto; background:var(--papel); border:1px solid var(--borde); border-radius:8px; }
table { border-collapse:collapse; width:100%; }
th, td { text-align:left; vertical-align:top; padding:8px 10px; border-bottom:1px solid var(--borde); }
th { position:sticky; top:0; background:var(--papel); font-size:12px; text-transform:uppercase; letter-spacing:.03em; color:var(--suave); }
tr:last-child td { border-bottom:0; }
.nw { white-space:nowrap; }
.num { text-align:right; }
.sub { color:var(--suave); font-size:12px; }
.estado { display:inline-block; padding:1px 8px; border-radius:10px; font-size:12px; font-weight:600; }
.estado.ok { color:var(--ok); background:var(--ok-f); }
.estado.error { color:var(--err); background:var(--err-f); }
details { margin-top:4px; font-size:12px; color:var(--suave); }
details code { display:block; max-width:420px; white-space:pre-wrap; word-break:break-all; }
.vacio { padding:32px 16px; text-align:center; color:var(--suave); }
</style>
</head>
<body>
<header>
<h1>Cambios realizados</h1>
<p class="nota">Altas y modificaciones hechas desde el asistente de clientes AYC en los últimos 12 meses (los cambios más antiguos se borran automáticamente). Actualizado el ${ahora}.</p>
</header>
${filas.length ? `<div class="filtros">
<input id="q" type="search" placeholder="Buscar cliente, tabla, artículo, marca…" aria-label="Buscar">
<select id="tipo" aria-label="Tipo"><option value="">Todos los tipos</option>${opciones('tipo', TIPO)}</select>
<select id="usuario" aria-label="Usuario"><option value="">Todos los usuarios</option>${opciones('usuario')}</select>
<select id="resultado" aria-label="Resultado"><option value="">Guardados y errores</option><option value="ok">Solo guardados</option><option value="error">Solo errores</option></select>
<span class="contador" id="contador">${filas.length} cambio(s)</span>
<a class="exportar" id="exportar" href="?formato=xlsx" download>⬇ Exportar a hoja de cálculo</a>
</div>
<div class="marco"><div class="tabla"><table>
<thead><tr><th>Fecha</th><th>Usuario</th><th>Tipo</th><th>Tabla</th><th>Cliente</th><th>Producto</th><th>Operación</th><th>Valor</th><th>Vigencia</th><th>Resultado</th></tr></thead>
<tbody>
${cuerpo}
</tbody></table></div></div>
<script>
(function () {
  var q = document.getElementById('q'), tipo = document.getElementById('tipo'),
      usuario = document.getElementById('usuario'), resultado = document.getElementById('resultado'),
      contador = document.getElementById('contador'), exportar = document.getElementById('exportar'),
      filas = document.querySelectorAll('tbody tr');
  function filtrar() {
    var t = q.value.trim().toLowerCase(), n = 0;
    filas.forEach(function (f) {
      var ver = (!t || f.dataset.buscar.indexOf(t) >= 0) && (!tipo.value || f.dataset.tipo === tipo.value) &&
        (!usuario.value || f.dataset.usuario === usuario.value) && (!resultado.value || f.dataset.resultado === resultado.value);
      f.hidden = !ver; if (ver) n++;
    });
    contador.textContent = n + ' de ' + filas.length + ' cambio(s)';
    // La exportación lleva los mismos filtros que se ven en pantalla.
    var p = ['formato=xlsx'];
    [['q', q.value.trim()], ['tipo', tipo.value], ['usuario', usuario.value], ['resultado', resultado.value]]
      .forEach(function (c) { if (c[1]) p.push(c[0] + '=' + encodeURIComponent(c[1])); });
    exportar.href = '?' + p.join('&');
  }
  [q, tipo, usuario, resultado].forEach(function (e) { e.addEventListener('input', filtrar); });
})();
</script>` : '<div class="marco"><div class="tabla vacio">No hay cambios en los últimos 12 meses.</div></div>'}
</body>
</html>`;

return [{ json: { html } }];
