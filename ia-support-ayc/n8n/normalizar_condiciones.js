// Código del nodo "Normalizar condiciones" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo copia en el
// JSON, precedido de comun.js). Convierte la respuesta de listarProductos (precios especiales o descuentos) en
// { tabla, generales, marcas, grupos, familias, total_tabla, total, hay_mas, productos }.
//
// Cada línea es {codigoMarca, descripcionMarca, codigoGrupo, descripcionGrupo, codigoPreFamilia, codigoFamilia,
// codigoArticulo, descripcion, precio|descuento, fechaDesde, fechaFin}. Los campos vacíos pueden faltar. Según lo que
// venga relleno (visto el 11/11/2026 en descuentos 14 y 55):
//   - con artículo → artículo (marca y grupo son los del artículo, informativos; prefamilia y familia, del ERP);
//   - sin artículo, con marca y sin grupo → toda la marca ("marcas");
//   - sin artículo, con marca y grupo → ese grupo de la marca ("grupos");
//   - sin artículo ni marca, con prefamilia o familia → "familias" (no se ha visto ninguna);
//   - sin nada → línea general de la tabla ("generales", p. ej. el 6 % de descuentos 14).
// La API no expande marcas, grupos ni familias en artículos.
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

// Marcas, grupos, familias y generales: son pocas líneas y van siempre, sin filtrar, para que el agente pueda decir
// si a un artículo le puede afectar una línea de su marca o su grupo.
const marcas = sinArticulo.filter((l) => l.clase === 'marca')
  .map((l) => ({ codigo_marca: l.codigo_marca, marca: l.marca, ...valor(l) }));
const grupos = sinArticulo.filter((l) => l.clase === 'grupo')
  .map((l) => ({ codigo_marca: l.codigo_marca, marca: l.marca, codigo_grupo: l.codigo_grupo, grupo: l.grupo, ...valor(l) }));
const familias = sinArticulo.filter((l) => l.clase === 'familia')
  .map((l) => ({ prefamilia: l.prefamilia, familia: l.familia, ...valor(l) }));
const generales = sinArticulo.filter((l) => l.clase === 'general').map(valor);

// Artículos. El filtro busca en código, descripción, marca y grupo ("dulcesol" encuentra los artículos de la marca).
const articulos = lineas.filter((l) => l.articulo);
const texto = (l) => `${l.articulo} ${l.descripcion} ${l.marca} ${l.grupo}`;
const productos = articulos
  .filter((l) => aciertos(texto(l)) === palabras.length)
  .sort((a, b) => a.descripcion.localeCompare(b.descripcion, 'es') || iso(a.desde).localeCompare(iso(b.desde)))
  .map((l) => ({ articulo: l.articulo, descripcion: l.descripcion, marca: l.marca, grupo: l.grupo, ...valor(l) }));

// Artículo buscado que no tiene línea propia en la tabla: su marca y su grupo salen de sus líneas en otras tablas
// (API artículo) y con ellos se dice qué línea de la tabla se le aplica (lineaAplicable, en comun.js).
const vigentes = sinArticulo.filter((l) => l.vigente && l.clase !== 'familia');
const encontrados = palabras.length && !productos.length ? articulosFuera(e.articulo) : null;
const fuera = encontrados && encontrados.length ? encontrados.map((a) => {
  const l = lineaAplicable(a, vigentes);
  return { ...a, se_aplica: l ? { clase: l.clase, marca: l.codigo_marca ? l.marca : '', grupo: l.codigo_grupo ? l.grupo : '', ...valor(l) } : null };
}) : null;
// Texto para el usuario (el agente lo muestra tal cual). Orden: tabla, líneas que no son de artículo, artículos y, si
// se buscó un artículo sin línea propia, qué se le aplica.
const v = (l) => valorTxt(tipo.campo, l[tipo.campo]);
const lin = [];
const filtro = t(e.articulo);
lin.push(`${tablaTxt(tipo.que, tb.tabla)}.`);
if (sinCondiciones) {
  lin.push(`Es la tabla de los clientes sin ${tipo.que}: no tiene ${tipo.que}.`);
} else {
  sinArticulo.filter((l) => l.clase === 'general').forEach((l) => lin.push(conFechas(`- General, sin marca ni artículo: ${v(l)}`, l)));
  sinArticulo.filter((l) => l.clase === 'marca').forEach((l) => lin.push(conFechas(`- Marca completa ${l.marca}: ${v(l)}`, l)));
  sinArticulo.filter((l) => l.clase === 'grupo').forEach((l) => lin.push(conFechas(
    `- Grupo ${l.grupo}${l.codigo_marca ? ` de ${l.marca}` : ' (sin marca)'}: ${v(l)}`, l)));
  sinArticulo.filter((l) => l.clase === 'familia').forEach((l) => lin.push(conFechas(
    `- Familia ${l.familia || '-'} (prefamilia ${l.prefamilia || '-'}): ${v(l)} (línea de familia del ERP: no se sabe a qué artículos se aplica)`, l)));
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
// Qué se aplica a los artículos buscados sin línea propia (regla: grupo de su marca > marca > grupo sin marca > general).
const aplica = (a) => {
  const l = lineaAplicable(a, vigentes);
  if (!l) return `no tiene ${tipo.que} en esta tabla`;
  const por = l.clase === 'general' ? 'la línea general' : l.clase === 'marca' ? `la línea de la marca ${l.marca}`
    : `la línea del grupo ${l.grupo}${l.codigo_marca ? ` de ${l.marca}` : ''}`;
  return `se le aplica ${por}: ${v(l)}`;
};
if (fuera) {
  fuera.forEach((a) => lin.push(`- ${a.articulo} ${a.descripcion} no tiene línea propia (marca ${a.marca || '-'}, grupo ${a.grupo || '-'}): ${aplica(a)}.`));
  if (fuera.length > 1) lin.push('Si busca uno concreto, pregunta cuál es.');
} else if (encontrados && sinArticulo.length) {
  lin.push('No aparece en ninguna tabla de precios, así que no se sabe su marca ni su grupo: con el código exacto se puede comprobar; si no, se aplicaría la línea de su grupo o marca si la tiene y, si no, la general.');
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
