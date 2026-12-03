// Código de los nodos "Preparar líneas" y "Normalizar líneas" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo
// copia en el JSON, precedido de comun.js; MODO lo pone build_workflow.py delante).
// Herramienta buscar_lineas: líneas de precios especiales, de descuentos o de surtido de TODAS las tablas, sin saber el cliente
// (p. ej. "¿qué líneas vencen el 30/11/2026?", "¿en qué tablas está el 14403?", "descuentos de la marca DULCES").
// GET /api/<base>/listarProductos sin codigoTabla: devuelve todas las tablas, también las líneas caducadas
// (18/11/2026: 9141 líneas de precios, 3,5 MB, ~2,6 s; 7019 de descuentos, ~2 s). La API solo filtra por artículo,
// marca y grupo; las fechas y las palabras se filtran aquí. Surtidos, sin tabla desde el 18/11/2026 (antes la exigía).
// Fechas (decidido con el usuario el 18/11/2026):
//   - vence_hasta: líneas con fecha fin entre vence_desde (por defecto hoy) y vence_hasta; las sin fin no salen.
//   - sin vence_hasta: solo las no caducadas (fin a partir de hoy o sin fin), salvo caducadas = "si" o un
//     vence_desde anterior a hoy.
// codigo_tabla (18/11/2026): solo las líneas de esa tabla. Se filtra aquí y no con codigoTabla en la API, porque con
// tabla la API solo devuelve las vigentes y cambiaría el resultado (caducadas, futuras).
// Páginas de LIMITE líneas: pagina = 1, 2, 3... ("muestra las siguientes" = la misma consulta con la página siguiente).
const LIMITE = 150;
const e = $('Entrada').first().json;
const tipo = TIPOS[t(e.tipo)];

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
  const art = t(e.articulo);
  if (t(e.codigo_tabla) && !/^\d+$/.test(t(e.codigo_tabla))) return fallo(`Número de tabla no válido: ${t(e.codigo_tabla)}.`);
  if (t(e.pagina) && !/^\d+$/.test(t(e.pagina))) return fallo(`Página no válida: ${t(e.pagina)}.`);
  if (!art && !t(e.codigo_marca) && !t(e.codigo_grupo) && !t(e.codigo_tabla) && !hasta.valor && !desde.valor) {
    return fallo('Indica algún filtro: artículo, marca, grupo, tabla o fechas de vencimiento (son miles de líneas).');
  }
  return [{ json: {
    base: tipo.base,
    // Con un código numérico filtra la API; con palabras se descarga todo y se filtra en Normalizar líneas.
    codigo_articulo: /^\d+$/.test(art) ? art : '',
    codigo_marca: t(e.codigo_marca).toUpperCase(),
    codigo_grupo: t(e.codigo_grupo).toUpperCase(),
  } }];
}

const { datos: lista, error } = leerApi($input.first().json, tipo.que, true);
if (error) return fallo(error);
const hoy = hoyIso();
const desde = fecha(e.vence_desde).valor;
const hasta = fecha(e.vence_hasta).valor;
const caducadas = /^s/i.test(t(e.caducadas)) || (desde && desde < hoy);
const art = t(e.articulo);
const porCodigo = /^\d+$/.test(art);
const { palabras, aciertos } = buscador(porCodigo ? '' : art);
const tablaFiltro = t(e.codigo_tabla) ? String(Number(e.codigo_tabla)) : '';
const pagina = Math.max(1, Number(t(e.pagina)) || 1);

const lineas = lista.map((p) => lineaCondicion(p, tipo.campo, hoy)).filter((l) => {
  const fin = l.hasta ? iso(l.hasta) : '9999-12-31';
  if (tablaFiltro && String(Number(l.tabla)) !== tablaFiltro) return false;
  if (hasta) {
    if (!l.hasta || fin < (desde || hoy) || fin > hasta) return false;
  } else if ((desde && fin < desde) || (!caducadas && fin < hoy)) {
    return false;
  }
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
  : l.clase === 'marca' ? `Marca completa ${l.marca}`
    : l.clase === 'grupo' ? `Grupo ${l.grupo}${l.codigo_marca ? ` de ${l.marca}` : ' (sin marca)'}`
      : l.clase === 'familia' ? `Familia ${l.familia || '-'} (prefamilia ${l.prefamilia || '-'})`
        : l.clase === 'aviso' ? `Aviso ${l.articulo}: ${l.descripcion}` : 'General, sin marca ni artículo');
const extra = (l) => (tipo.campo ? `: ${valorTxt(tipo.campo, l[tipo.campo])}`
  : l.codigo_cf && l.codigo_cf !== GENERICO ? ` [solo con endoso de ${nombreCf(l.codigo_cf)}]` : '');
const filtrosTxt = [art && `«${art}»`, t(e.codigo_marca) && `marca ${t(e.codigo_marca)}`, t(e.codigo_grupo) && `grupo ${t(e.codigo_grupo)}`,
  tablaFiltro && `tabla ${tablaFiltro}`, hasta && `que vencen ${desde ? `del ${t(e.vence_desde)} ` : 'desde hoy '}hasta el ${t(e.vence_hasta)}`,
  caducadas && !hasta && 'incluidas las caducadas'].filter(Boolean).join(', ');
const lin = [`Líneas de ${que}${filtrosTxt ? ` (${filtrosTxt})` : ''}: ${lineas.length} en ${numTablas} tabla${numTablas === 1 ? '' : 's'}.`];
if (!lineas.length) lin.push('No hay ninguna.');
else if (pagina > paginas) lin.push(`No hay más líneas: son ${lineas.length} y ya se han mostrado todas.`);
else if (paginas > 1) lin.push(`Página ${pagina} de ${paginas}: líneas ${(pagina - 1) * LIMITE + 1} a ${Math.min(lineas.length, pagina * LIMITE)}.`);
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
