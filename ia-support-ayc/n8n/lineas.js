// Código de los nodos "Preparar líneas" y "Normalizar líneas" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo
// copia en el JSON, precedido de comun.js; MODO lo pone build_workflow.py delante).
// Herramienta buscar_lineas: líneas de precios especiales, de descuentos o de surtido de TODAS las tablas, sin saber el cliente
// (p. ej. "¿qué líneas vencen el 30/11/2026?", "¿en qué tablas está el 14403?", "descuentos de la marca DULCES").
// GET /api/<base>/listarProductos sin codigoTabla: devuelve todas las tablas, también las líneas caducadas
// (18/11/2026: 9141 líneas de precios, 3,5 MB, ~2,6 s; 7019 de descuentos, ~2 s). La API filtra por artículo,
// marca, grupo, prefamilia y familia; las fechas y las palabras se filtran aquí. Surtidos, sin tabla desde el 18/11/2026 (antes la exigía).
// Fechas (decidido con el usuario el 18/11/2026):
//   - vence_hasta: líneas con fecha fin entre vence_desde (por defecto hoy) y vence_hasta; las sin fin no salen.
//   - sin vence_hasta: solo las no caducadas (fin a partir de hoy o sin fin), salvo caducadas = "si" o un
//     vence_desde anterior a hoy.
// codigo_tabla (18/11/2026): solo las líneas de esa tabla. Se filtra aquí y no con codigoTabla en la API, porque con
// tabla la API solo devuelve las vigentes y cambiaría el resultado (caducadas, futuras).
// Páginas de LIMITE líneas: pagina = 1, 2, 3... ("muestra las siguientes" = la misma consulta con la página siguiente).
// codigo_prefamilia y codigo_familia (21/12/2026): se filtran aquí (por las líneas de artículo, que llevan las agrupaciones
// del artículo, y por las de agrupación que los llevan); desde el 23/12/2026 también los filtra la API (menos datos).
// formato = "fechafin" (comando /FECHAFIN fecha, 21/12/2026): informe de las líneas con fecha fin entre un mes antes de
// vence_hasta y vence_hasta (vence_desde se calcula aquí si no viene). Son cientos de líneas (el modelo cortaba la tabla
// hacia la fila 50 y gastaba ~85.000 tokens): al chat va un resumen por tabla y el enlace a la página "Informe de
// vencimientos" (FECHAFIN_URL, flujo del registro), que usa este mismo código con salida = "filas" y recibe todas las
// filas (código y nombre de la tabla, código y nombre del producto, valor o subdistribuidor y fecha fin), sin páginas.
const LIMITE = 150;
const e = $('Entrada').first().json;
const tipo = TIPOS[t(e.tipo)];
const informe = t(e.formato).toLowerCase() === 'fechafin';

function fecha(v, nombre) {
  const s = t(v);
  if (!s) return { valor: '' };
  const m = s.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/);
  const d = m && new Date(Date.UTC(+m[3], +m[2] - 1, +m[1]));
  if (!m || d.getUTCDate() !== +m[1] || d.getUTCMonth() !== +m[2] - 1) return { error: `${nombre} no válida (${s}). Usa dd/mm/aaaa.` };
  return { valor: `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}` };
}

if (MODO === 'preparar') {
  if (!tipo) return fallo('Indica si son precios especiales, descuentos o surtidos.');
  const desde = fecha(e.vence_desde, 'Fecha vence desde');
  const hasta = fecha(e.vence_hasta, 'Fecha vence hasta');
  if (desde.error || hasta.error) return fallo(desde.error || hasta.error);
  if (informe && !hasta.valor) return fallo('Falta la fecha del informe: /FECHAFIN dd/mm/aaaa.');
  const art = t(e.articulo);
  if (t(e.codigo_tabla) && !/^\d+$/.test(t(e.codigo_tabla))) return fallo(`Número de tabla no válido: ${t(e.codigo_tabla)}.`);
  if (t(e.pagina) && !/^\d+$/.test(t(e.pagina))) return fallo(`Página no válida: ${t(e.pagina)}.`);
  if (!art && !t(e.codigo_marca) && !t(e.codigo_grupo) && !t(e.codigo_prefamilia) && !t(e.codigo_familia)
    && !t(e.codigo_tabla) && !hasta.valor && !desde.valor) {
    return fallo('Indica algún filtro: artículo, grupo, prefamilia, marca, familia, tabla o fechas de vencimiento (son miles de líneas).');
  }
  return [{ json: {
    base: tipo.base,
    // Con un código numérico filtra la API; con palabras se descarga todo y se filtra en Normalizar líneas.
    codigo_articulo: /^\d+$/.test(art) ? art : '',
    codigo_marca: t(e.codigo_marca).toUpperCase(),
    codigo_grupo: t(e.codigo_grupo).toUpperCase(),
    codigo_prefamilia: t(e.codigo_prefamilia).toUpperCase(),
    codigo_familia: t(e.codigo_familia).toUpperCase(),
  } }];
}

const { datos: lista, error } = leerApi($input.first().json, tipo.que, true);
if (error) return fallo(error);
const hoy = hoyIso();
const hasta = fecha(e.vence_hasta).valor;
// Informe /FECHAFIN: desde un mes antes de la fecha (puede ser anterior a hoy: salen también las ya caducadas).
const unMesAntes = (f) => { const [a, m, d] = f.split('-').map(Number); const x = new Date(Date.UTC(a, m - 2, d));
  if (x.getUTCMonth() !== (m + 10) % 12) x.setUTCDate(0); return x.toISOString().slice(0, 10); };
const desde = fecha(e.vence_desde).valor || (informe && hasta ? unMesAntes(hasta) : '');
const caducadas = /^s/i.test(t(e.caducadas)) || (desde && desde < hoy);
const art = t(e.articulo);
const porCodigo = /^\d+$/.test(art);
const { palabras, aciertos } = buscador(porCodigo ? '' : art);
const tablaFiltro = t(e.codigo_tabla) ? String(Number(e.codigo_tabla)) : '';
const pagina = Math.max(1, Number(t(e.pagina)) || 1);
const prefFiltro = t(e.codigo_prefamilia).toUpperCase();
const famFiltro = t(e.codigo_familia).toUpperCase();
const isoEs = (f) => f.split('-').reverse().join('/');

const lineas = lista.map((p) => lineaCondicion(p, tipo.campo, hoy)).filter((l) => {
  const fin = l.hasta ? iso(l.hasta) : '9999-12-31';
  if (tablaFiltro && String(Number(l.tabla)) !== tablaFiltro) return false;
  if (hasta) {
    if (!l.hasta || fin < (desde || hoy) || fin > hasta) return false;
  } else if ((desde && fin < desde) || (!caducadas && fin < hoy)) {
    return false;
  }
  if (prefFiltro && l.prefamilia.toUpperCase() !== prefFiltro) return false;
  if (famFiltro && l.familia.toUpperCase() !== famFiltro) return false;
  return aciertos(`${l.articulo} ${l.descripcion} ${l.marca} ${l.grupo}`) === palabras.length;
})
  .sort((a, b) => (a.hasta ? iso(a.hasta) : '9999').localeCompare(b.hasta ? iso(b.hasta) : '9999')
    || Number(a.tabla) - Number(b.tabla) || a.descripcion.localeCompare(b.descripcion, 'es'));

// Texto para el usuario (el agente lo muestra tal cual): resumen, y las líneas de la página agrupadas por tabla y, dentro,
// por marca, con los subtotales calculados aquí (el modelo los contaba mal).
const porTabla = {};
lineas.forEach((l) => {
  const r = porTabla[l.tabla] ||= { tabla: l.tabla, descripcion: l.descripcion_tabla, lineas: 0 };
  r.lineas += 1;
});
const numTablas = Object.keys(porTabla).length;
const paginas = Math.max(1, Math.ceil(lineas.length / LIMITE));
const pag = lineas.slice((pagina - 1) * LIMITE, pagina * LIMITE);
const hayMas = lineas.length > pagina * LIMITE;
const que = tipo.campo ? tipo.que : 'surtido';
const queLinea = (l) => (l.clase === 'articulo' ? `${l.articulo} ${l.descripcion}`
  : l.clase === 'agrupacion' ? `${agrupacionTxt(l)} (todos sus artículos)`
    : l.clase === 'aviso' ? `Aviso ${l.articulo}: ${l.descripcion}` : 'General, para todos los artículos');
const extra = (l) => (tipo.campo ? `: ${valorTxt(tipo.campo, l[tipo.campo])}`
  : l.codigo_cf && l.codigo_cf !== GENERICO ? ` [solo con endoso de ${nombreCf(l.codigo_cf)}]` : '');
const filtrosTxt = [art && `«${art}»`, t(e.codigo_grupo) && `grupo ${t(e.codigo_grupo)}`, prefFiltro && `prefamilia ${prefFiltro}`,
  t(e.codigo_marca) && `marca ${t(e.codigo_marca)}`, famFiltro && `familia ${famFiltro}`,
  tablaFiltro && `tabla ${tablaFiltro}`, hasta && `que vencen ${desde ? `del ${isoEs(desde)} ` : 'desde hoy '}hasta el ${isoEs(hasta)}`,
  caducadas && !hasta && 'incluidas las caducadas'].filter(Boolean).join(', ');
const nombreTipo = { preciosEspeciales: 'Precios especiales', descuentos: 'Descuentos', surtidos: 'Surtidos' }[tipo.base];
const lin = [`Líneas de ${que}${filtrosTxt ? ` (${filtrosTxt})` : ''}: ${lineas.length} en ${numTablas} tabla${numTablas === 1 ? '' : 's'}.`];
if (!lineas.length) lin.push('No hay ninguna.');
else if (pagina > paginas) lin.push(`No hay más líneas: son ${lineas.length} y ya se han mostrado todas.`);
else if (paginas > 1) lin.push(`Página ${pagina} de ${paginas}: líneas ${(pagina - 1) * LIMITE + 1} a ${Math.min(lineas.length, pagina * LIMITE)}.`);
// Informe /FECHAFIN: todas las líneas (sin páginas) para la página; al chat, el resumen por tabla y el enlace.
if (informe) {
  const codigoProd = (l) => (l.clase === 'articulo' || l.clase === 'aviso' ? l.articulo
    : l.clase === 'agrupacion' ? DIMENSIONES.filter(([c]) => l[c]).map(([c]) => l[c]).join(' + ') : '');
  const filas = lineas.map((l) => ({
    codigo_tabla: Number(l.tabla),
    nombre_tabla: l.descripcion_tabla,
    codigo_producto: codigoProd(l),
    nombre_producto: l.clase === 'articulo' || l.clase === 'aviso' ? l.descripcion : queLinea(l),
    valor: tipo.campo ? valorTxt(tipo.campo, l[tipo.campo]) : '',
    subdistribuidor: tipo.campo ? '' : nombreCf(l.codigo_cf || GENERICO),
    fecha_fin: l.hasta || 'sin fin',
  }));
  if (t(e.salida) === 'filas') {
    return [{ json: { tipo: tipo.base, nombre_tipo: nombreTipo, desde: desde ? isoEs(desde) : '', hasta: isoEs(hasta),
      total: lineas.length, tablas: numTablas, filas } }];
  }
  const url = `${FECHAFIN_URL}?tipo=${tipo.base}&hasta=${encodeURIComponent(isoEs(hasta))}`
    + (t(e.vence_desde) ? `&desde=${encodeURIComponent(isoEs(desde))}` : '');
  const res = [`${nombreTipo} que vencen del ${isoEs(desde)} al ${isoEs(hasta)}: ${lineas.length ? `${lineas.length} línea${lineas.length === 1 ? '' : 's'} en ${numTablas} tabla${numTablas === 1 ? '' : 's'}` : 'ninguna'}.`];
  const tablas = Object.values(porTabla).sort((a, b) => Number(a.tabla) - Number(b.tabla));
  tablas.slice(0, 40).forEach((r) => res.push(`- ${tipo.campo ? 'Tabla' : 'Surtido'} ${Number(r.tabla)} (${r.descripcion}): ${r.lineas} línea${r.lineas === 1 ? '' : 's'}`));
  if (tablas.length > 40) res.push(`- y ${tablas.length - 40} tablas más`);
  if (lineas.length) res.push(`[Ver el informe completo de ${nombreTipo.toLowerCase()} y exportarlo a hoja de cálculo](${url})`);
  return [{ json: { tipo: tipo.que, total: lineas.length, tablas: numTablas, texto: res.join('\n') } }];
}
agrupar(pag, (l) => l.tabla).forEach(([tabla, ls]) => {
  const pt = porTabla[tabla];
  lin.push(`\nTabla ${tabla} (${pt.descripcion}): ${pt.lineas} línea${pt.lineas === 1 ? '' : 's'}${ls.length < pt.lineas ? `, ${ls.length} en esta página` : ''}`);
  agrupar(ls, (l) => (l.clase === 'articulo' ? l.marca || 'SIN MARCA' : '')).forEach(([marca, ms]) => {
    if (marca) lin.push(`  ${marca} (${ms.length}):`);
    ms.forEach((l) => lin.push(conFechas(`  - ${queLinea(l)}${extra(l)}`, l)));
  });
});
if (hayMas) {
  lin.push(`\nQuedan ${lineas.length - pagina * LIMITE} líneas: se pueden pedir las siguientes o acotar por tabla, marca, grupo, artículo o fechas.`);
  if (numTablas > 1) lin.push(`Por tabla: ${Object.values(porTabla).sort((a, b) => b.lineas - a.lineas).slice(0, 15).map((r) => `${r.tabla} ${r.descripcion} (${r.lineas})`).join('; ')}.`);
}

return [{
  json: {
    tipo: tipo.que,
    total: lineas.length,
    pagina,
    paginas,
    hay_mas: hayMas,
    texto: lin.join('\n'),
  },
}];
