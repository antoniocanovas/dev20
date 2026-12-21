// Página "Informe de vencimientos" (comando /FECHAFIN del chat, 21/12/2026), en el flujo del registro de cambios.
// Recibe de "Normalizar líneas" (lineas.js con salida = "filas") { tipo, nombre_tipo, desde, hasta, total, tablas,
// filas } o { error }. Sin ?formato=xlsx devuelve { html } para "Responder vencimientos"; con ?formato=xlsx, una fila
// por línea (columnas de la hoja, con el mismo filtro q de la página) para "Hoja vencimientos".
// Parámetros: tipo (preciosEspeciales, descuentos, surtidos), hasta (dd/mm/aaaa), desde (opcional: un mes antes).
const query = $('Informe vencimientos').first().json.query || {};
const r = $input.first().json || {};
const filas = r.filas || [];
const surtido = r.tipo === 'surtidos';

const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const textoBusqueda = (f) => [f.codigo_tabla, f.nombre_tabla, f.codigo_producto, f.nombre_producto, f.valor,
  f.subdistribuidor, f.fecha_fin].join(' ').toLowerCase();
const queTabla = surtido ? 'surtido' : 'tabla';

if (query.formato === 'xlsx') {
  const q = String(query.q || '').trim().toLowerCase();
  const hoja = filas.filter((f) => !q || textoBusqueda(f).includes(q)).map((f) => ({
    [`Código ${queTabla}`]: f.codigo_tabla,
    [`Nombre ${queTabla}`]: f.nombre_tabla,
    'Código producto': f.codigo_producto,
    'Nombre producto': f.nombre_producto,
    [surtido ? 'Subdistribuidor' : 'Valor']: surtido ? f.subdistribuidor : f.valor,
    'Fecha fin': f.fecha_fin,
  }));
  // Sin filas, una que lo diga: Convertir a fichero sin entradas no devolvería nada y el navegador esperaría.
  return (hoja.length ? hoja : [{ [`Código ${queTabla}`]: r.error || 'No hay líneas con estos filtros' }]).map((json) => ({ json }));
}

const TIPOS = [['preciosEspeciales', 'Precios especiales'], ['descuentos', 'Descuentos'], ['surtidos', 'Surtidos']];
const hasta = r.hasta || query.hasta || '';
const enlaceTipo = ([c, n]) => (c === r.tipo ? `<b class="pest activa">${n}</b>`
  : `<a class="pest" href="?tipo=${c}&hasta=${encodeURIComponent(hasta)}${query.desde ? `&desde=${encodeURIComponent(query.desde)}` : ''}">${n}</a>`);

const cuerpo = filas.map((f) => `<tr data-buscar="${esc(textoBusqueda(f))}">
<td class="num">${esc(f.codigo_tabla)}</td>
<td>${esc(f.nombre_tabla)}</td>
<td class="nw">${esc(f.codigo_producto)}</td>
<td>${esc(f.nombre_producto)}</td>
<td class="nw">${esc(surtido ? f.subdistribuidor : f.valor)}</td>
<td class="nw">${esc(f.fecha_fin)}</td>
</tr>`).join('\n');

const ahora = DateTime.now().setZone('Europe/Madrid').toFormat('dd/MM/yyyy HH:mm');
const resumen = r.error ? `<p class="aviso">${esc(r.error)}</p>`
  : `<p class="nota">${esc(r.nombre_tipo)} con fecha fin del ${esc(r.desde)} al ${esc(r.hasta)}: ${r.total} línea(s) en ${r.tablas} ${queTabla}(s). Datos del ERP a las ${ahora}.</p>`;
const html = `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Informe de vencimientos · AYC</title>
<style>
:root { --fondo:#f6f7f9; --papel:#fff; --texto:#1f2328; --suave:#636c76; --borde:#d8dee4; --acento:#0b5cad; --err:#cf222e; }
@media (prefers-color-scheme: dark) { :root { --fondo:#0d1117; --papel:#161b22; --texto:#e6edf3; --suave:#8d96a0;
  --borde:#30363d; --acento:#4493f8; --err:#f85149; } }
* { box-sizing: border-box; }
body { margin:0; background:var(--fondo); color:var(--texto); font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; }
header, .filtros, .marco { max-width:1400px; margin:0 auto; padding-left:16px; padding-right:16px; }
header { padding-top:20px; padding-bottom:8px; }
h1 { margin:0 0 8px; font-size:22px; }
.nota { color:var(--suave); margin:8px 0 0; }
.aviso { color:var(--err); margin:8px 0 0; font-weight:600; }
.pestanas { display:flex; flex-wrap:wrap; gap:6px; align-items:center; }
.pest { padding:6px 12px; border:1px solid var(--borde); border-radius:6px; background:var(--papel); color:var(--texto); text-decoration:none; }
.pest.activa { background:var(--acento); border-color:var(--acento); color:#fff; }
form.fecha { display:flex; gap:6px; align-items:center; margin-left:auto; }
.filtros { display:flex; flex-wrap:wrap; gap:8px; padding-top:12px; padding-bottom:12px; }
input, button { font:inherit; padding:7px 10px; border:1px solid var(--borde); border-radius:6px; background:var(--papel); color:var(--texto); }
button { cursor:pointer; }
.filtros input { flex:1 1 240px; min-width:0; }
.contador { align-self:center; color:var(--suave); }
.exportar { align-self:center; margin-left:auto; padding:7px 14px; border-radius:6px; background:var(--acento); color:#fff;
  font-weight:600; text-decoration:none; white-space:nowrap; }
.exportar:hover { filter:brightness(1.1); }
.marco { margin-bottom:24px; }
.tabla { overflow-x:auto; background:var(--papel); border:1px solid var(--borde); border-radius:8px; }
table { border-collapse:collapse; width:100%; }
th, td { text-align:left; vertical-align:top; padding:8px 10px; border-bottom:1px solid var(--borde); }
th { position:sticky; top:0; background:var(--papel); font-size:12px; text-transform:uppercase; letter-spacing:.03em; color:var(--suave); }
tr:last-child td { border-bottom:0; }
.nw { white-space:nowrap; }
.num { text-align:right; }
.vacio { padding:32px 16px; text-align:center; color:var(--suave); }
</style>
</head>
<body>
<header>
<h1>Informe de vencimientos</h1>
<div class="pestanas">${TIPOS.map(enlaceTipo).join('')}
<form class="fecha" method="get"><input type="hidden" name="tipo" value="${esc(r.tipo || query.tipo || 'preciosEspeciales')}">
<label for="hasta">Vencen hasta</label><input id="hasta" name="hasta" type="text" inputmode="numeric" placeholder="dd/mm/aaaa" value="${esc(hasta)}" size="10" pattern="\\d{2}/\\d{2}/\\d{4}">
<button type="submit">Ver</button></form></div>
${resumen}
</header>
${filas.length ? `<div class="filtros">
<input id="q" type="search" placeholder="Buscar tabla, artículo, agrupación…" aria-label="Buscar">
<span class="contador" id="contador">${filas.length} línea(s)</span>
<a class="exportar" id="exportar" href="?tipo=${esc(r.tipo)}&hasta=${encodeURIComponent(hasta)}${query.desde ? `&desde=${encodeURIComponent(query.desde)}` : ''}&formato=xlsx" download>⬇ Exportar a hoja de cálculo</a>
</div>
<div class="marco"><div class="tabla"><table>
<thead><tr><th>Código ${queTabla}</th><th>Nombre ${queTabla}</th><th>Código producto</th><th>Nombre producto</th><th>${surtido ? 'Subdistribuidor' : 'Valor'}</th><th>Fecha fin</th></tr></thead>
<tbody>
${cuerpo}
</tbody></table></div></div>
<script>
(function () {
  var q = document.getElementById('q'), contador = document.getElementById('contador'),
      exportar = document.getElementById('exportar'), base = exportar.getAttribute('href'),
      filas = document.querySelectorAll('tbody tr');
  q.addEventListener('input', function () {
    var t = q.value.trim().toLowerCase(), n = 0;
    filas.forEach(function (f) { var ver = !t || f.dataset.buscar.indexOf(t) >= 0; f.hidden = !ver; if (ver) n++; });
    contador.textContent = n + ' de ' + filas.length + ' línea(s)';
    // La exportación lleva el mismo filtro que se ve en pantalla.
    exportar.href = base + (t ? '&q=' + encodeURIComponent(t) : '');
  });
})();
</script>` : `<div class="marco"><div class="tabla vacio">${r.error ? 'Indica la fecha en dd/mm/aaaa.' : 'No hay líneas que venzan en esas fechas.'}</div></div>`}
</body>
</html>`;

return [{ json: { html } }];
