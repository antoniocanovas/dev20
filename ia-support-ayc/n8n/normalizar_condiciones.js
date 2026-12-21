// Código del nodo "Normalizar condiciones" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo copia en el
// JSON, precedido de comun.js). Convierte la respuesta de listarProductos (precios especiales o descuentos) en el
// texto preparado para el agente.
//
// Cada línea es {codigoMarca, descripcionMarca, codigoGrupo, descripcionGrupo, codigoPreFamilia, codigoFamilia,
// codigoArticulo, descripcion, precio|descuento, fechaDesde, fechaFin}. Los campos vacíos pueden faltar. Según lo que
// venga relleno (lineaCondicion, en comun.js):
//   - con artículo → artículo (marca, grupo, prefamilia y familia son los del artículo, informativos);
//   - sin artículo, con grupo, prefamilia, marca o familia (una o varias) → agrupación: vale para los artículos que
//     cumplen todas las que lleva (p. ej. marca DULCES + grupo GRANEA en descuentos 55);
//   - sin nada → línea general de la tabla (p. ej. el 6 % de descuentos 14).
// La API no expande las agrupaciones en artículos.
const LIMITE = 60;
const e = $('Entrada').first().json;
const tb = $('Tabla').first().json;
const tipo = TIPOS[e.accion];

if (tb.error) return fallo(tb.error);
// La respuesta de listarProductos: el nodo anterior puede ser API artículo (ver Ver artículo).
const { datos: lista, error } = leerApi($('API productos').first().json, tipo.que, true);
if (error) return fallo(error);

// La API no devuelve líneas caducadas, pero sí futuras, y a veces el mismo artículo
// con dos periodos (p. ej. uno desde 2024 y otro que empieza hoy): se dejan todas.
const hoy = hoyIso();
const { palabras, aciertos } = buscador(e.articulo);

// 998 y 999 son las tablas de los clientes sin precios especiales o descuentos (o bloqueados). La 998 de descuentos
// trae una línea general al 0 %: no se enseña, para que el agente diga que el cliente no tiene.
const sinCondiciones = ['998', '999'].includes(String(Number(tb.tabla.codigo)));
const lineas = (sinCondiciones ? [] : lista).map((p) => lineaCondicion(p, tipo.campo, hoy));
const valor = (l) => ({ [tipo.campo]: l[tipo.campo], desde: l.desde, hasta: l.hasta, vigente: l.vigente });
const sinArticulo = lineas.filter((l) => !l.articulo);

// Artículos. El filtro busca en código, descripción, marca y grupo ("dulcesol" encuentra los artículos de la marca).
const articulos = lineas.filter((l) => l.articulo);
const texto = (l) => `${l.articulo} ${l.descripcion} ${l.marca} ${l.grupo}`;
const productos = articulos
  .filter((l) => aciertos(texto(l)) === palabras.length)
  .sort((a, b) => a.descripcion.localeCompare(b.descripcion, 'es') || iso(a.desde).localeCompare(iso(b.desde)))
  .map((l) => ({ articulo: l.articulo, descripcion: l.descripcion, marca: l.marca, grupo: l.grupo, ...valor(l) }));

// Artículo buscado que no tiene línea propia en la tabla: sus agrupaciones salen de sus líneas en otras tablas
// (API artículo) y con ellas se dice qué líneas de la tabla le afectan (lineasAplicables, en comun.js).
const vigentes = sinArticulo.filter((l) => l.vigente);
const encontrados = palabras.length && !productos.length ? articulosFuera(e.articulo) : null;
const fuera = encontrados && encontrados.length ? encontrados : null;
// Texto para el usuario (el agente lo muestra tal cual). Orden: tabla, líneas que no son de artículo, artículos y, si
// se buscó un artículo sin línea propia, qué se le aplica.
const v = (l) => valorTxt(tipo.campo, l[tipo.campo]);
const lin = [];
const filtro = t(e.articulo);
lin.push(`${tablaTxt(tipo.que, tb.tabla)}.`);
if (sinCondiciones) {
  lin.push(`Es la tabla de los clientes sin ${tipo.que}: no tiene ${tipo.que}.`);
} else {
  sinArticulo.filter((l) => l.clase === 'general').forEach((l) => lin.push(conFechas(`- General, para todos los artículos: ${v(l)}`, l)));
  sinArticulo.filter((l) => l.clase === 'agrupacion').forEach((l) => lin.push(conFechas(`- ${agrupacionTxt(l)}: ${v(l)}`, l)));
  if (productos.length) {
    lin.push(filtro ? `Artículos con línea propia que coinciden con «${filtro}»: ${productos.length} (de ${articulos.length} en la tabla).`
      : `Artículos con línea propia: ${articulos.length}.`);
    productos.slice(0, LIMITE).forEach((l) => lin.push(conFechas(`- ${l.articulo} ${l.descripcion}: ${valorTxt(tipo.campo, l[tipo.campo])}`, l)));
    if (productos.length > LIMITE) lin.push(`(se muestran ${LIMITE} de ${productos.length}: se puede filtrar por artículo o marca)`);
  } else if (filtro) {
    lin.push(`Ningún artículo con línea propia coincide con «${filtro}».`);
  } else if (!sinArticulo.length) {
    lin.push(`No tiene ${tipo.que} en esta tabla.`);
  }
}
// Qué líneas afectan a los artículos buscados sin línea propia: las de agrupación que los incluyen o, si no hay, la
// general. Con varias de agrupación no se dice cuál aplica el ERP (orden pendiente de confirmar con AYC).
const aplica = (a) => {
  const ls = lineasAplicables(a, vigentes);
  if (!ls.length) return `no tiene ${tipo.que} en esta tabla`;
  if (ls.length === 1) return `se le aplica ${ls[0].clase === 'general' ? 'la línea general' : `la línea de ${agrupacionTxt(ls[0]).toLowerCase()}`}: ${v(ls[0])}`;
  return `le afectan ${ls.length} líneas: ${ls.map((l) => `${agrupacionTxt(l)} (${v(l)})`).join('; ')}. `
    + 'No se sabe cuál de ellas aplica el ERP (está pendiente de confirmar con AYC)';
};
const clasif = (a) => DIMENSIONES.map(([c, d, n]) => `${n} ${a[d] || a[c] || '-'}`).join(', ');
if (fuera) {
  fuera.forEach((a) => lin.push(`- ${a.articulo} ${a.descripcion} no tiene línea propia (${clasif(a)}): ${aplica(a)}.`));
  if (fuera.length > 1) lin.push('Si busca uno concreto, pregunta cuál es.');
} else if (encontrados && sinArticulo.length) {
  lin.push('No aparece en ninguna tabla de precios, así que no se sabe su grupo, prefamilia, marca ni familia: con el código exacto se puede comprobar; si no, le afectaría la línea de su agrupación si la tiene y, si no, la general.');
}

return [{
  json: {
    tipo: tipo.que,
    codigo_cliente: t(e.codigo_cliente),
    ...(e.nombre_cliente ? { nombre_cliente: e.nombre_cliente } : {}),
    tabla: tb.tabla,
    total: productos.length,
    hay_mas: productos.length > LIMITE,
    texto: lin.join('\n'),
  },
}];
