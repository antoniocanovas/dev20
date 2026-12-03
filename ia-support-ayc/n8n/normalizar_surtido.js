// Código del nodo "Normalizar surtido" del flujo chat-ia-clientes-ayc.json (se copia
// dentro del JSON con build_workflow.py, precedido de comun.js). Convierte la respuesta de
// surtidos/listarProductos en { tabla, avisos, clientes_factura, marcas, grupos, total, hay_mas, productos }.
//
// Un surtido es la lista cerrada de lo que se puede vender al cliente. Cada línea es
// {codigoMarca, descripcionMarca, codigoGrupo, descripcionGrupo, codigoArticulo, descripcion,
// fechaDesde, fechaFin} (fechaFin 31/12/2500 = sin fin; las descripciones faltan si el código
// va vacío). Según lo que venga relleno (09/11/2026):
//   - codigoArticulo numérico → artículo (marca y grupo son los del artículo, informativos);
//   - sin artículo, con marca y sin grupo → TODA la marca ("marcas");
//   - sin artículo, con grupo → todo ese grupo ("grupos"), de una marca o sin marca (los grupos no siempre son de
//     una sola marca: el 0777 de CUSTODIO es del grupo GRANEA, "GR ENVUELTO DSOL 1");
//   - código no numérico (SOLOENDOSO, FINDESERVI, CSACLIENTE...) → marca del ERP ("avisos").
// La API NO expande marcas ni grupos en artículos.
//
// Cada línea es además de un cliente factura (clienteFactura, 11/11/2026): el subdistribuidor que hace el endoso
// (p. ej. Vicky Foods 4400000173). 0000000001 = genérico: vale sea quien sea el que factura (nombres en comun.js,
// NOMBRES_CF). Con la entrada cliente_factura solo se devuelven las líneas de ese cliente factura.
// filtrarProveedorSN = 'S' (30/11/2026): ese cliente factura solo vende sus propios productos (ver cfSoloSuyos en comun.js).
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
  const hasta = t(p.fechaFin);
  const l = {
    codigo_cf: t(p.clienteFactura),
    articulo: t(p.codigoArticulo),
    descripcion: sp(p.descripcion),
    codigo_marca: t(p.codigoMarca),
    marca: sp(p.descripcionMarca) || t(p.codigoMarca),
    codigo_grupo: t(p.codigoGrupo),
    grupo: sp(p.descripcionGrupo) || t(p.codigoGrupo),
    desde: t(p.fechaDesde),
    hasta: hasta && !hasta.endsWith('/2500') ? hasta : '',
  };
  l.cliente_factura = nombreCf(l.codigo_cf);
  l.vigente = (!l.desde || iso(l.desde) <= hoy) && (!hasta || hoy <= iso(hasta));
  return l;
});
const soloSuyos = cfSoloSuyos(lista);
const cfFiltro = t(e.cliente_factura);
const lineas = cfFiltro ? todas.filter((l) => l.codigo_cf === cfFiltro) : todas;
const fechas = (l) => ({ cliente_factura: l.cliente_factura, desde: l.desde, hasta: l.hasta, vigente: l.vigente });
// Los avisos (SOLOENDOSO...) son de la tabla: se miran en todas las líneas.
const avisos = todas.filter((l) => l.articulo && !esArticulo(l.articulo)).map((l) => `${l.articulo}: ${l.descripcion}`);
// Marcas completas y grupos: son pocas líneas y van siempre, sin filtrar, para que el agente
// pueda decir si un artículo que no aparece suelto entra por su marca o su grupo.
const sinArticulo = lineas.filter((l) => !l.articulo && (l.codigo_marca || l.codigo_grupo));
const marcas = sinArticulo.filter((l) => !l.codigo_grupo)
  .map((l) => ({ codigo_marca: l.codigo_marca, marca: l.marca, ...fechas(l) }));
const grupos = sinArticulo.filter((l) => l.codigo_grupo)
  .map((l) => ({ codigo_marca: l.codigo_marca, marca: l.marca, codigo_grupo: l.codigo_grupo, grupo: l.grupo, ...fechas(l) }));
const articulos = lineas.filter((l) => esArticulo(l.articulo)).map((l) => ({
  articulo: l.articulo, descripcion: l.descripcion, marca: l.marca, grupo: l.grupo, ...fechas(l),
}));
// Primero los clientes factura concretos y al final el genérico.
const ordenCf = (n) => (n === 'Genérico' ? 'ZZZ' : n);
// El filtro busca en código, descripción, marca y grupo ("dulcesol" encuentra los artículos DSOL de la marca).
const texto = (l) => `${l.articulo} ${l.descripcion} ${l.marca} ${l.grupo}`;
const productos = articulos
  .filter((l) => aciertos(texto(l)) === palabras.length)
  .sort((a, b) => ordenCf(a.cliente_factura).localeCompare(ordenCf(b.cliente_factura), 'es')
    || a.marca.localeCompare(b.marca, 'es') || a.descripcion.localeCompare(b.descripcion, 'es')
    || iso(a.desde).localeCompare(iso(b.desde)));
// Resumen por cliente factura: código, nombre, nº de marcas completas, de grupos y de artículos, y artículos
// por marca (para surtidos grandes: el agente solo recibe LIMITE artículos).
const resumen = {};
lineas.filter((l) => l.codigo_marca || l.codigo_grupo || esArticulo(l.articulo)).forEach((l) => {
  const r = resumen[l.codigo_cf] ||= { codigo: l.codigo_cf, nombre: l.cliente_factura, marcas: 0, grupos: 0, articulos: 0, articulos_por_marca: {} };
  if (esArticulo(l.articulo)) {
    r.articulos += 1;
    const m = l.marca || 'SIN MARCA';
    r.articulos_por_marca[m] = (r.articulos_por_marca[m] || 0) + 1;
  } else if (!l.articulo) {
    r[l.codigo_grupo ? 'grupos' : 'marcas'] += 1;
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

// Artículo buscado que no está suelto en el surtido: su marca y su grupo salen de sus líneas en las tablas de precios
// especiales (API artículo). entra_por: las marcas completas o grupos del surtido que lo incluyen (un grupo con marca
// tiene que coincidir en las dos).
const encontrados = palabras.length && !productos.length ? articulosFuera(e.articulo) : null;
const fuera = encontrados && encontrados.length ? encontrados.map((a) => ({
  ...a,
  entra_por: [...marcas.filter((m) => a.codigo_marca && m.codigo_marca === a.codigo_marca),
    ...grupos.filter((g) => a.codigo_grupo && g.codigo_grupo === a.codigo_grupo && (!g.codigo_marca || g.codigo_marca === a.codigo_marca))],
})) : null;

// Texto para el usuario (el agente lo muestra tal cual): surtido, avisos y, por cada cliente factura, marcas completas,
// grupos y artículos sueltos agrupados por marca. Si hay más de LIMITE artículos, solo el recuento por marca.
const filtro = t(e.articulo);
const lin = [`${tablaTxt('surtido', tb.tabla)}.`];
if (cfFiltro) {
  lin.push(`Solo las líneas de ${nombreCf(cfFiltro)} (${cfFiltro})${todas.length - lineas.length ? `; la tabla tiene ${todas.length - lineas.length} líneas más de otros clientes factura` : ''}.`);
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
  marcas.filter((m) => m.cliente_factura === c.nombre).forEach((m) => lin.push(conFechas(`- Marca completa: ${m.marca}`, m)));
  grupos.filter((g) => g.cliente_factura === c.nombre).forEach((g) => lin.push(conFechas(
    `- Grupo ${g.grupo}${g.codigo_marca ? ` de ${g.marca}` : ' (de cualquier marca)'}`, g)));
  const suyos = productos.filter((p) => p.cliente_factura === c.nombre);
  if (!filtro) lin.push(`- Artículos sueltos: ${c.articulos}${listar ? '' : ` (por marca: ${Object.entries(c.articulos_por_marca).map(([m, n]) => `${m} ${n}`).join(', ')})`}`);
  if (listar) {
    agrupar(suyos, (p) => p.marca || 'SIN MARCA').forEach(([marca, ps]) => {
      lin.push(`  ${marca} (${ps.length}):`);
      ps.forEach((p) => lin.push(conFechas(`  - ${p.articulo} ${p.descripcion}${p.grupo ? ` (grupo ${p.grupo})` : ''}`, p)));
    });
  }
});
// Resumen explícito de quién tiene la restricción (si no, el agente la extiende a todos los clientes factura).
const conRestriccion = clientesFactura.filter((c) => soloSuyos.has(c.codigo));
if (conRestriccion.length) {
  const sinRestriccion = clientesFactura.filter((c) => !soloSuyos.has(c.codigo));
  lin.push(`\nSolo venden sus propios productos (no se les puede añadir un producto de otro proveedor): ${conRestriccion.map((c) => cfTxt(c.codigo)).join(', ')}.`
    + (sinRestriccion.length ? ` Los demás (${sinRestriccion.map((c) => (c.codigo === GENERICO ? 'Genérico' : cfTxt(c.codigo))).join(', ')}) NO tienen esa restricción.` : ''));
}
if (filtro && productos.length) lin.push(`\nArtículos sueltos que coinciden con «${filtro}»: ${productos.length}.`);
if (!listar) lin.push(`\nSon ${productos.length} artículos sueltos: para verlos, filtra por marca, artículo o cliente factura.`);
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
    const por = a.entra_por.map((x) => (x.codigo_grupo ? `el grupo ${x.grupo}` : `la marca completa ${x.marca}`) + ` (${x.cliente_factura})`);
    lin.push(`- ${a.articulo} ${a.descripcion} (marca ${a.marca || '-'}, grupo ${a.grupo || '-'}) no está suelto: `
      + (por.length ? `SÍ se le puede vender, por ${por.join(' y por ')}.` : 'NO está en su surtido (no entra por ninguna marca ni grupo).'));
  });
} else if (encontrados && (marcas.length || grupos.length)) {
  lin.push('No aparece en ninguna tabla de precios, así que no se sabe su marca ni su grupo: puede entrar por las marcas o grupos de arriba; con el código exacto se puede comprobar.');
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
