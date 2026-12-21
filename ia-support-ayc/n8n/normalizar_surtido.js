// Código del nodo "Normalizar surtido" del flujo de herramientas (build_workflow.py lo copia en el JSON, precedido de
// comun.js). Convierte la respuesta de surtidos/listarProductos en el texto preparado para el agente.
//
// Un surtido (tabla CSA, "Relación subdistribuidor, cliente, artículo") es la lista cerrada de lo que se puede vender al
// cliente. Cada línea es {codigoMarca, descripcionMarca, codigoGrupo, descripcionGrupo, codigoPreFamilia,
// codigoFamilia, codigoArticulo, descripcion, clienteFactura, filtrarProveedorSN, fechaDesde, fechaFin} (fechaFin
// 31/12/2500 = sin fin). Según lo que venga relleno (lineaCondicion, en comun.js):
//   - codigoArticulo numérico → artículo (sus agrupaciones son informativas);
//   - sin artículo, con grupo, prefamilia, marca o familia (una o varias) → agrupación: entran todos los artículos que
//     cumplen todas las que lleva (p. ej. marca DULCES + grupo GRANEA + prefamilia 1 en la 242);
//   - código no numérico (SOLOENDOSO, FINDESERVI, CSACLIENTE...) → marca del ERP ("avisos").
// La API NO expande las agrupaciones en artículos.
//
// Cada línea es además de un subdistribuidor (clienteFactura en la API): el que hace el endoso (p. ej. Vicky Foods
// 4400000173). 0000000001 = genérico: vale sea quien sea (nombres en comun.js, NOMBRES_CF). Con la entrada
// cliente_factura solo se devuelven las líneas de ese subdistribuidor.
// filtrarProveedorSN = 'S' (30/11/2026): ese subdistribuidor solo vende sus propios productos (cfSoloSuyos en comun.js).
const LIMITE = 60;
const e = $('Entrada').first().json;
const tb = $('Tabla').first().json;

if (tb.error) return fallo(tb.error);
// La respuesta de listarProductos: el nodo anterior puede ser API artículo (ver Ver artículo).
const { datos: lista, error } = leerApi($('API productos').first().json, 'surtidos', true);
if (error) return fallo(error);

const hoy = hoyIso();
const { palabras, aciertos } = buscador(e.articulo);
const esArticulo = (c) => /^\d+$/.test(c);

const todas = lista.map((p) => {
  const l = lineaCondicion(p, null, hoy);
  l.cliente_factura = nombreCf(l.codigo_cf);
  return l;
});
const soloSuyos = cfSoloSuyos(lista);
const cfFiltro = t(e.cliente_factura);
const lineas = cfFiltro ? todas.filter((l) => l.codigo_cf === cfFiltro) : todas;
const fechas = (l) => ({ cliente_factura: l.cliente_factura, desde: l.desde, hasta: l.hasta, vigente: l.vigente });
// Los avisos (SOLOENDOSO...) son de la tabla: se miran en todas las líneas.
const avisos = todas.filter((l) => l.clase === 'aviso').map((l) => `${l.articulo}: ${l.descripcion}`);
// Agrupaciones: son pocas líneas y van siempre, sin filtrar, para que el agente pueda decir si un artículo que no
// aparece suelto entra por alguna.
const agrupaciones = lineas.filter((l) => l.clase === 'agrupacion');
const articulos = lineas.filter((l) => esArticulo(l.articulo)).map((l) => ({
  articulo: l.articulo, descripcion: l.descripcion, marca: l.marca, grupo: l.grupo, ...fechas(l),
}));
// Primero los subdistribuidores concretos y al final el genérico.
const ordenCf = (n) => (n === 'Genérico' ? 'ZZZ' : n);
// El filtro busca en código, descripción, marca y grupo ("dulcesol" encuentra los artículos DSOL de la marca).
const texto = (l) => `${l.articulo} ${l.descripcion} ${l.marca} ${l.grupo}`;
const productos = articulos
  .filter((l) => aciertos(texto(l)) === palabras.length)
  .sort((a, b) => ordenCf(a.cliente_factura).localeCompare(ordenCf(b.cliente_factura), 'es')
    || a.marca.localeCompare(b.marca, 'es') || a.descripcion.localeCompare(b.descripcion, 'es')
    || iso(a.desde).localeCompare(iso(b.desde)));
// Resumen por subdistribuidor: código, nombre, nº de agrupaciones y de artículos, y artículos por marca (para surtidos
// grandes: el agente solo recibe LIMITE artículos).
const resumen = {};
lineas.filter((l) => l.clase === 'agrupacion' || l.clase === 'articulo').forEach((l) => {
  const r = resumen[l.codigo_cf] ||= { codigo: l.codigo_cf, nombre: l.cliente_factura, agrupaciones: 0, articulos: 0, articulos_por_marca: {} };
  if (l.clase === 'articulo') {
    r.articulos += 1;
    const m = l.marca || 'SIN MARCA';
    r.articulos_por_marca[m] = (r.articulos_por_marca[m] || 0) + 1;
  } else {
    r.agrupaciones += 1;
  }
});
const clientesFactura = Object.values(resumen).sort((a, b) => ordenCf(a.nombre).localeCompare(ordenCf(b.nombre), 'es'));

// Si con todas las palabras no sale nada, los que tienen más palabras en común (como mucho 10),
// para que el agente no conteste "no está" solo porque la descripción lo escribe distinto.
function parecidos(todos, hallados) {
  if (hallados.length || palabras.length < 2) return [];
  return todos.map((l) => [aciertos(texto(l)), l]).filter(([n]) => n > 0)
    .sort((a, b) => b[0] - a[0]).slice(0, 10).map(([, l]) => l);
}

// Artículo buscado que no está suelto en el surtido: sus agrupaciones salen de sus líneas en las tablas de precios
// especiales (API artículo). entra_por: las agrupaciones del surtido que lo incluyen (tiene que cumplir todas las
// dimensiones de la línea).
const encontrados = palabras.length && !productos.length ? articulosFuera(e.articulo) : null;
const fuera = encontrados && encontrados.length ? encontrados.map((a) => ({
  ...a, entra_por: agrupaciones.filter((g) => incluye(g, a)),
})) : null;

// Texto para el usuario (el agente lo muestra tal cual): surtido, avisos y, por cada subdistribuidor, agrupaciones
// y artículos sueltos agrupados por marca. Si hay más de LIMITE artículos, solo el recuento por marca.
const filtro = t(e.articulo);
const lin = [`${tablaTxt('surtido', tb.tabla)}.`];
if (cfFiltro) {
  lin.push(`Solo las líneas de ${nombreCf(cfFiltro)} (${cfFiltro})${todas.length - lineas.length ? `; la tabla tiene ${todas.length - lineas.length} líneas más de otros subdistribuidores` : ''}.`);
}
const avisosU = [...new Set(avisos)];
if (avisosU.length) lin.push(`Avisos del surtido: ${avisosU.join('; ')}.`);
const exclusivo = (c) => (soloSuyos.has(c.codigo) ? `; ${AVISO_SOLO_SUYOS}` : '');
const cabeceraCf = (c) => (c.codigo === GENERICO ? 'Genérico (vale haga quien haga el endoso)'
  : `Si el endoso lo hace ${cfTxt(c.codigo)}${exclusivo(c)}`);
const listar = productos.length <= LIMITE;
if (clientesFactura.length === 1) {
  const c = clientesFactura[0];
  lin.push(c.codigo === GENERICO ? 'Todas las líneas son genéricas (valen haga quien haga el endoso).'
    : `Todas las líneas son de ${cfTxt(c.codigo)}: solo valen cuando el endoso lo hace él${exclusivo(c)}.`);
}
clientesFactura.forEach((c) => {
  if (clientesFactura.length > 1) lin.push(`\n${cabeceraCf(c)}:`);
  agrupaciones.filter((g) => g.cliente_factura === c.nombre).forEach((g) => lin.push(conFechas(`- ${agrupacionTxt(g)} (todos sus artículos)`, g)));
  const suyos = productos.filter((p) => p.cliente_factura === c.nombre);
  if (!filtro) lin.push(`- Artículos sueltos: ${c.articulos}${listar ? '' : ` (por marca: ${Object.entries(c.articulos_por_marca).map(([m, n]) => `${m} ${n}`).join(', ')})`}`);
  if (listar) {
    agrupar(suyos, (p) => p.marca || 'SIN MARCA').forEach(([marca, ps]) => {
      lin.push(`  ${marca} (${ps.length}):`);
      ps.forEach((p) => lin.push(conFechas(`  - ${p.articulo} ${p.descripcion}${p.grupo ? ` (grupo ${p.grupo})` : ''}`, p)));
    });
  }
});
// Resumen explícito de quién tiene la restricción (si no, el agente la extiende a todos los subdistribuidores).
const conRestriccion = clientesFactura.filter((c) => soloSuyos.has(c.codigo));
if (conRestriccion.length) {
  const sinRestriccion = clientesFactura.filter((c) => !soloSuyos.has(c.codigo));
  lin.push(`\nSolo venden sus propios productos (no se les puede añadir un producto de otro proveedor): ${conRestriccion.map((c) => cfTxt(c.codigo)).join(', ')}.`
    + (sinRestriccion.length ? ` Los demás (${sinRestriccion.map((c) => (c.codigo === GENERICO ? 'Genérico' : cfTxt(c.codigo))).join(', ')}) NO tienen esa restricción.` : ''));
}
if (filtro && productos.length) lin.push(`\nArtículos sueltos que coinciden con «${filtro}»: ${productos.length}.`);
if (!listar) lin.push(`\nSon ${productos.length} artículos sueltos: para verlos, filtra por marca, artículo o subdistribuidor.`);
if (filtro && !productos.length) {
  const par = parecidos(articulos, productos);
  if (par.length) {
    lin.push(`Ningún artículo suelto coincide exactamente con «${filtro}». Parecidos:`);
    par.forEach((p) => lin.push(`- ${p.articulo} ${p.descripcion} (${p.marca}; ${p.cliente_factura})`));
  } else if (!fuera) {
    lin.push(`«${filtro}» no aparece suelto en el surtido.`);
  }
}
if (fuera) {
  fuera.forEach((a) => {
    const por = a.entra_por.map((x) => `${agrupacionTxt(x).toLowerCase()} (${x.cliente_factura})`);
    const clasif = DIMENSIONES.map(([c, d, n]) => `${n} ${a[d] || a[c] || '-'}`).join(', ');
    lin.push(`- ${a.articulo} ${a.descripcion} (${clasif}) no está suelto: `
      + (por.length ? `SÍ se le puede vender, por ${por.join(' y por ')}.` : 'NO está en su surtido (no entra por ninguna agrupación).'));
  });
} else if (encontrados && agrupaciones.length) {
  lin.push('No aparece en ninguna tabla de precios, así que no se sabe su grupo, prefamilia, marca ni familia: puede entrar por las agrupaciones de arriba; con el código exacto se puede comprobar.');
}

return [{
  json: {
    tipo: 'surtido',
    codigo_cliente: t(e.codigo_cliente),
    ...(e.nombre_cliente ? { nombre_cliente: e.nombre_cliente } : {}),
    tabla: tb.tabla,
    total: productos.length,
    texto: lin.join('\n'),
  },
}];
