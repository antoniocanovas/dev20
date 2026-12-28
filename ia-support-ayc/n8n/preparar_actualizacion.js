// Código del nodo "Preparar actualización" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo copia en el JSON,
// precedido de comun.js y numero_es.js). Valida lo que pide el agente para dar de alta o modificar una línea de precios
// especiales, descuentos o surtido. La tabla la decide antes el nodo Tabla (la que da el usuario o la del cliente).
// Devuelve { base, campo, tabla, producto, valor, fecha_desde, fecha_fin, cliente_factura, ... } o { error }.
const e = $('Entrada').first().json;
const tipo = TIPOS[e.accion];
const tb = $('Tabla').first().json;
if (tb.error) return fallo(tb.error);
const tabla = tb.tabla;
// Quitar (28/12/2026): cerrar con fecha fin = ayer una línea o todas las de la tabla, solo precios y descuentos.
const quitar = t(e.quitar) === 'si';
if (quitar && !tipo.campo) return fallo('Quitar solo vale para precios especiales y descuentos; en el surtido, cierra la línea con fecha fin.');
if (!/^\d+$/.test(tabla.codigo) || Number(tabla.codigo) <= 0) return fallo(`Número de tabla no válido: ${tabla.codigo}.`);
// En precios y descuentos, 998 es "cliente sin precios especiales / descuentos" y 999 "cliente bloqueado" (en surtidos no
// existen como tabla). Las comparten miles de clientes: sus líneas no se tocan.
if (['998', '999'].includes(String(Number(tabla.codigo)))) {
  return fallo(`La tabla ${Number(tabla.codigo)} es la de los clientes ${Number(tabla.codigo) === 998 ? `sin ${tipo.que}` : 'bloqueados'} y la comparten miles de clientes: `
    + 'no se modifica. Si el cliente necesita condiciones propias, hay que asignarle otra tabla.');
}

// Producto: un artículo, o una agrupación (21/12/2026): grupo, prefamilia, marca y familia, una o varias a la vez
// (la línea vale para los artículos que cumplen todas).
const producto = {
  codigoArticulo: t(e.articulo).toUpperCase(),
  codigoMarca: t(e.codigo_marca).toUpperCase(),
  codigoGrupo: t(e.codigo_grupo).toUpperCase(),
  codigoPreFamilia: t(e.codigo_prefamilia).toUpperCase(),
  codigoFamilia: t(e.codigo_familia).toUpperCase(),
};
const AGRUPACION = ['codigoGrupo', 'codigoPreFamilia', 'codigoMarca', 'codigoFamilia'];
// Línea general (sin artículo ni agrupación; 28/12/2026: la API ya deja darlas de alta, modificarlas y cerrarlas), solo
// en precios y descuentos: hay que pedirla expresamente (general = si), para no crearla por olvidar el artículo.
const general = t(e.general) === 'si';
if (general && !tipo.campo) return fallo('La línea general solo existe en precios especiales y descuentos.');
if (general && (producto.codigoArticulo || AGRUPACION.some((c) => producto[c]))) {
  return fallo('La línea general no lleva artículo ni agrupación: o es general, o es de un artículo o agrupación.');
}
if (!quitar && !general && !producto.codigoArticulo && AGRUPACION.every((c) => !producto[c])) {
  return fallo('Falta el código del artículo, o el de la agrupación (grupo, prefamilia, marca o familia) si la línea es de una agrupación, '
    + 'o indicar que es la línea general de la tabla.');
}
if (producto.codigoArticulo && !/^[A-Z0-9]{1,10}$/.test(producto.codigoArticulo)) {
  return fallo(`"${e.articulo}" no es un código de artículo. Busca antes el artículo para saber su código (p. ej. 14403).`);
}
if (producto.codigoArticulo) AGRUPACION.forEach((c) => { producto[c] = ''; });
if (AGRUPACION.some((c) => producto[c].length > 6)) return fallo('Los códigos de grupo, prefamilia, marca y familia tienen como mucho 6 caracteres.');

// Valor: obligatorio en precios y descuentos (la API guardaría 0 si faltara). aNumero viene de numero_es.js.
let valor = null;
if (tipo.campo && !quitar) {
  const nombre = tipo.campo === 'precio' ? 'Precio' : 'Descuento';
  if (!t(e.valor)) return fallo(`Falta el ${tipo.campo} nuevo.`);
  const n = aNumero(e.valor);
  if (n.error) return fallo(`${nombre}: ${n.error}`);
  valor = n.valor;
  if (tipo.campo === 'precio' && valor < 0) return fallo('El precio no puede ser negativo.');
  if (tipo.campo === 'descuento' && (valor < 0 || valor > 100)) return fallo('El descuento tiene que estar entre 0 y 100 %.');
}

// Fechas dd/mm/aaaa (vacías = por defecto: alta desde hoy y sin fin; modificación, las que tenga).
function fecha(v, nombre) {
  const s = t(v);
  if (!s) return { valor: '' };
  const m = s.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/);
  const d = m && new Date(Date.UTC(+m[3], +m[2] - 1, +m[1]));
  if (!m || d.getUTCDate() !== +m[1] || d.getUTCMonth() !== +m[2] - 1) return { error: `${nombre} no válida (${s}). Usa dd/mm/aaaa.` };
  return { valor: `${m[1].padStart(2, '0')}/${m[2].padStart(2, '0')}/${m[3]}` };
}
const desde = fecha(e.fecha_desde, 'Fecha desde');
const hasta = fecha(quitar ? '' : e.fecha_fin, 'Fecha fin');
if (desde.error || hasta.error) return fallo(desde.error || hasta.error);
if (desde.valor && hasta.valor && iso(hasta.valor) < iso(desde.valor)) return fallo('La fecha fin no puede ser anterior a la fecha desde.');

// Subdistribuidor: su código (10 cifras) o su nombre ("para servicios por JESUS NAVARRO"); el nombre lo resuelve Plan
// actualización con los subdistribuidores de la tabla (21/12/2026).
const cfDato = tipo.base === 'surtidos' ? t(e.cliente_factura) : '';
const clienteFactura = /^\d{10}$/.test(cfDato) ? cfDato : '';
const cfNombre = cfDato && !clienteFactura ? cfDato : '';

return [{
  json: {
    accion: e.accion,
    base: tipo.base,
    que: tipo.que,
    campo: tipo.campo,
    codigo_cliente: t(e.codigo_cliente),
    tabla,
    producto,
    valor,
    fecha_desde: desde.valor,
    fecha_fin: hasta.valor,
    cliente_factura: clienteFactura,
    cf_nombre: cfNombre,
    confirmacion: t(e.confirmacion),
    quitar,
    general,
  },
}];
