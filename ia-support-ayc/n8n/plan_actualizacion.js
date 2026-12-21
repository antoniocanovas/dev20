// Código del nodo "Plan actualización" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo copia en el JSON,
// precedido de comun.js).
// Con las líneas actuales del producto en la tabla (listarProductos; en surtidos, la tabla entera) y los proveedores del
// artículo (listarProveedores, si hay artículo), decide si es un alta o una modificación,
// prepara el cuerpo del POST .../actualizar y:
//   - sin confirmación (o si no coincide): devuelve la vista previa con codigo_confirmacion;
//   - con la confirmación de esa misma vista previa: { ejecutar: true, ... }.
// Si falta un dato (qué línea, qué subdistribuidor) devuelve { tipo: 'pregunta', mensaje }.
const p = $('Preparar actualización').first().json;
const pregunta = (mensaje, extra = {}) => [{ json: { tipo: 'pregunta', mensaje, ...extra } }];

const { datos: lista, error } = leerApi($('API líneas act').first().json, p.que, true);
if (error) return fallo(error);

// Proveedores del artículo (API proveedores act: articulos/listarProveedores, 03/12/2026). Da también su código
// interno (20020 → 6771). Si no existe, se dice ya; si la API falla, se sigue sin la comprobación (con el aviso de antes).
let art = null;
if (p.producto.codigoArticulo && $('API proveedores act').isExecuted) {
  const r = leerApi($('API proveedores act').first().json, 'artículos');
  if (r.datos) {
    art = {
      codigo: t(r.datos.codigoArticulo),
      proveedores: (r.datos.proveedores || []).map((v) => ({ codigo: t(v.codigoProveedor), nombre: sp(v.nombreProveedor) })),
    };
  } else if (/inexistente/i.test(r.error)) {
    return fallo(`El artículo ${p.producto.codigoArticulo} no existe en el ERP. Comprueba el código.`);
  }
}
const provTxt = art ? art.proveedores.map((v) => `${v.nombre} (${v.codigo})`).join(', ') || 'sin proveedor' : '';

// Clientes que tienen la tabla (API clientes act: listarClientes, 18/11/2026), para avisar en la vista previa de a
// quién afecta el cambio. Si falla, la vista previa sale igual, con lo que diera la consulta de la tabla del cliente.
const tabla = { ...p.tabla };
const ct = leerApi($('API clientes act').first().json, p.que).datos;
if (Array.isArray(ct?.clientes)) {
  tabla.num_clientes = ct.numeroClientes ?? ct.clientes.length;
  tabla.descripcion = tabla.descripcion || sp(ct.descripcion);
  tabla.clientes = ct.clientes.slice(0, 5).map((c) => `${sp(c.nombreCliente)} (${t(c.codigoCliente)}, ${t(c.poblacion)})`);
}

const surtido = p.base === 'surtidos';
// Subdistribuidores de la tabla que solo venden sus propios productos (filtrarProveedorSN = 'S').
const soloSuyos = surtido ? cfSoloSuyos(lista) : new Set();
const opcionCf = (c) => ({ codigo: c, nombre: nombreCf(c), ...(soloSuyos.has(c) ? { solo_sus_productos: true } : {}) });
// ¿Puede ese subdistribuidor llevar el artículo? true / false; null si no se sabe (agrupación, o la API falló).
const puede = (c) => (!soloSuyos.has(c) ? true : !art ? null : art.proveedores.some((v) => v.codigo === proveedorCf(c)));
const textoCf = (c) => `${cfTxt(c)}${!soloSuyos.has(c) ? '' : puede(c) === false ? ' (solo sus productos: este artículo no es suyo, no se puede)'
  : puede(c) ? ' (solo sus productos; este artículo es suyo)' : ' (solo sus productos)'}`;
const hoy = $now.setZone('Europe/Madrid').toFormat('dd/MM/yyyy');
const SIN_FIN = '31/12/2500';
const pr = p.producto;

// Líneas de este mismo producto: del artículo (sin tener en cuenta ceros a la izquierda), o de la misma agrupación
// (mismo grupo, prefamilia, marca y familia, vacíos incluidos) sin artículo. listarProductos no devuelve las caducadas.
const AGRUPACION = ['codigoGrupo', 'codigoPreFamilia', 'codigoMarca', 'codigoFamilia'];
const NOMBRE_DIM = { codigoGrupo: 'grupo', codigoPreFamilia: 'prefamilia', codigoMarca: 'marca', codigoFamilia: 'familia' };
const delProducto = (l) => (pr.codigoArticulo
  ? sinCeros(l.codigoArticulo) === sinCeros(pr.codigoArticulo)
  : !t(l.codigoArticulo) && AGRUPACION.every((c) => t(l[c]).toUpperCase() === pr[c]));
// "grupo TARCRI + marca X" (códigos tal como se piden).
const agrupacionPr = AGRUPACION.filter((c) => pr[c]).map((c) => `${NOMBRE_DIM[c]} ${pr[c]}`).join(' + ');
// Líneas de la tabla (artículos incluidos, que llevan sus agrupaciones) que están dentro de la agrupación pedida.
const dentro = (l) => AGRUPACION.every((c) => !pr[c] || t(l[c]).toUpperCase() === pr[c]);
let lineas = lista.filter(delProducto);

// Surtido: cada línea es de un subdistribuidor. Si se indica, solo cuentan las suyas.
let cf = p.cliente_factura;
// Subdistribuidor dado por su nombre: el de la tabla cuyo nombre lo contiene; si no está en la tabla, uno conocido
// (NOMBRES_CF). Si coinciden varios, se pregunta solo entre ellos.
if (surtido && p.cf_nombre) {
  const { palabras: pal, aciertos: aci } = buscador(p.cf_nombre);
  const enTabla = [...new Set([GENERICO, ...lista.map((l) => t(l.clienteFactura)).filter(Boolean)])];
  const coincide = (c) => pal.length && aci(nombreCf(c)) === pal.length;
  let candidatos = enTabla.filter(coincide);
  if (!candidatos.length) candidatos = Object.keys(NOMBRES_CF).filter(coincide);
  if (candidatos.length !== 1) {
    return pregunta(candidatos.length
      ? `Hay ${candidatos.length} subdistribuidores que coinciden con «${p.cf_nombre}»: ${candidatos.map(textoCf).join(', ')}. ¿Con cuál?`
      : `No conozco ningún subdistribuidor «${p.cf_nombre}». En la tabla ${p.tabla.codigo} hay: ${enTabla.map(textoCf).join(', ')}. ¿Con cuál?`,
    { opciones: (candidatos.length ? candidatos : enTabla).map(opcionCf) });
  }
  cf = candidatos[0];
}
if (surtido && cf) lineas = lineas.filter((l) => t(l.clienteFactura) === cf);
if (surtido && !cf && lineas.length) {
  const cfs = [...new Set(lineas.map((l) => t(l.clienteFactura)))];
  if (cfs.length > 1) {
    return pregunta(`Este producto está en el surtido con varios subdistribuidores: ${cfs.map(textoCf).join(', ')}. ¿Cuál quieres cambiar?`,
      { opciones: cfs.map(opcionCf) });
  }
  cf = cfs[0];
}

// ¿Qué línea se modifica? Con fecha_desde, la que empieza ese día; sin ella, la única que haya.
const verLinea = (l) => ({ desde: t(l.fechaDesde), hasta: t(l.fechaFin) === SIN_FIN ? 'sin fin' : t(l.fechaFin), ...(p.campo ? { [p.campo]: l[p.campo] } : {}) });
let linea = null;
if (p.fecha_desde) {
  linea = lineas.find((l) => t(l.fechaDesde) === p.fecha_desde) || null;
} else if (lineas.length > 1) {
  return pregunta(`Este producto tiene ${lineas.length} líneas en la tabla ${p.tabla.codigo}. ¿Cuál quieres cambiar? Indica su fecha desde.`,
    { lineas: lineas.map(verLinea) });
} else {
  linea = lineas[0] || null;
}
const esAlta = !linea;

// Surtido, alta sin subdistribuidor: en una agrupación, el de las líneas de la tabla que están dentro de ella (artículos
// u otras agrupaciones); si no hay, el genérico. De un artículo nuevo no se sabe la agrupación antes de guardar (no hay
// API de artículos): se pregunta, con los subdistribuidores que ya hay en la tabla (y el genérico).
if (surtido && esAlta && !cf) {
  if (pr.codigoArticulo) {
    const cfs = [...new Set([GENERICO, ...lista.map((l) => t(l.clienteFactura)).filter(Boolean)])];
    return pregunta('¿Con qué subdistribuidor se añade al surtido? El genérico (0000000001) vale haga quien haga el endoso; '
      + `uno concreto solo cuando el endoso lo hace él. En la tabla ${p.tabla.codigo} hay: ${cfs.map(textoCf).join(', ')}.`
      + (art ? ` El proveedor del artículo es ${provTxt}.` : '')
      + (cfs.some((c) => soloSuyos.has(c)) ? ' Los marcados con "solo sus productos" solo venden lo suyo: con ellos no se puede añadir un producto de otro proveedor.' : ''),
    { opciones: cfs.filter((c) => puede(c) !== false).map(opcionCf) });
  }
  const cfs = [...new Set(lista.filter(dentro).map((l) => t(l.clienteFactura)).filter(Boolean))];
  if (cfs.length > 1) {
    return pregunta(`En la tabla ${p.tabla.codigo} hay líneas de ${agrupacionPr} con varios subdistribuidores: `
      + `${cfs.map(textoCf).join(', ')}. ¿Con cuál se añade?`, { opciones: cfs.map(opcionCf) });
  }
  cf = cfs[0] || GENERICO;
}

// Fechas que quedarán y solape con las otras líneas del producto (la API también lo comprueba, con las caducadas).
const desde = p.fecha_desde || (esAlta ? hoy : t(linea.fechaDesde));
const hasta = p.fecha_fin || (esAlta ? SIN_FIN : t(linea.fechaFin) || SIN_FIN);
const otra = lineas.find((l) => l !== linea && iso(desde) <= iso(t(l.fechaFin) || SIN_FIN) && iso(t(l.fechaDesde)) <= iso(hasta));
if (otra) {
  return pregunta(`Se solaparía con la línea que va del ${t(otra.fechaDesde)} ${t(otra.fechaFin) === SIN_FIN ? 'sin fecha de fin' : `al ${t(otra.fechaFin)}`}. `
    + 'Para cambiar el valor a partir de una fecha, primero hay que cerrar la línea actual (fecha fin = el día anterior) y después dar de alta la nueva.',
  { linea_existente: verLinea(otra) });
}

// Sin cambios: mismo valor y mismas fechas.
if (!esAlta && (!p.campo || Number(linea[p.campo]) === p.valor)
  && desde === t(linea.fechaDesde) && hasta === (t(linea.fechaFin) || SIN_FIN)) {
  return [{ json: { tipo: 'sin_cambios', mensaje: 'La línea ya tiene ese valor y esas fechas: no hay nada que cambiar.', linea: verLinea(linea) } }];
}

// Cuerpo del POST: el código del artículo como en la línea existente; la API rellena lo demás.
const producto = {};
if (pr.codigoArticulo) producto.codigoArticulo = esAlta ? pr.codigoArticulo : t(linea.codigoArticulo);
else AGRUPACION.forEach((c) => { if (pr[c]) producto[c] = pr[c]; });
if (p.campo) producto[p.campo] = p.valor;
if (p.fecha_desde || !esAlta) producto.fechaDesde = desde;
if (p.fecha_fin) producto.fechaFin = p.fecha_fin;
const body = { codigoTabla: Number(p.tabla.codigo), subEmpresa: 'AYC', productos: [producto] };
if (surtido) body.clienteFactura = cf;

// Código de confirmación: resumen (hash) del cuerpo. Solo se ejecuta si llega el mismo que se dio en la vista previa.
let h = 5381;
for (const c of JSON.stringify(body)) h = ((h * 33) ^ c.charCodeAt(0)) >>> 0;
const codigo = `C${h.toString(36).toUpperCase().padStart(7, '0').slice(-6)}`;

const fmt = (v) => {
  if (v === null || v === undefined || v === '') return '';
  const n = Number(v);
  return p.campo === 'precio'
    ? `${n.toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 4 })} €`
    : `${n.toLocaleString('es-ES', { maximumFractionDigits: 4 })} %`;
};
const resumen = {
  que: p.que,
  tabla,
  tabla_compartida: tabla.num_clientes === undefined ? null : tabla.num_clientes > 1,
  operacion: esAlta ? 'alta' : 'modificacion',
  producto: pr.codigoArticulo
    ? {
      articulo: producto.codigoArticulo,
      descripcion: linea ? sp(linea.descripcion) : '(se verá al guardar)',
      marca: linea ? sp(linea.descripcionMarca || linea.codigoMarca) : '',
      ...(art ? { proveedor: provTxt } : {}),
      ...(art && sinCeros(art.codigo) !== sinCeros(producto.codigoArticulo) ? { codigo_interno: art.codigo } : {}),
    }
    : { agrupacion: agrupacionPr, ...Object.fromEntries(AGRUPACION.filter((c) => pr[c]).map((c) => [NOMBRE_DIM[c], pr[c]])) },
  valor_anterior: p.campo && linea ? fmt(linea[p.campo]) : '',
  valor_nuevo: p.campo ? fmt(p.valor) : '',
  fechas_anteriores: linea ? verLinea(linea) : null,
  desde,
  hasta: hasta === SIN_FIN ? 'sin fin' : hasta,
  cliente_factura: surtido ? opcionCf(cf) : null,
};
// Alta de un artículo en el surtido con un subdistribuidor que solo vende sus productos: si el artículo es de otro
// proveedor, la API la rechazaría (400): se dice ya, sin vista previa, y se ofrecen los que sí pueden.
if (surtido && esAlta && pr.codigoArticulo && puede(cf) === false) {
  const otros = [...new Set([GENERICO, ...lista.map((l) => t(l.clienteFactura)).filter(Boolean)])].filter((c) => c !== cf && puede(c) !== false);
  return pregunta(`${cfTxt(cf)} ${AVISO_SOLO_SUYOS}, y el artículo ${pr.codigoArticulo}${sinCeros(art.codigo) !== sinCeros(pr.codigoArticulo) ? ` (código interno ${art.codigo})` : ''} es de ${provTxt}: la API no dejaría `
    + `añadirlo con él. ¿Lo añado con otro subdistribuidor? En la tabla ${p.tabla.codigo} pueden: ${otros.map(textoCf).join(', ')}.`,
  { opciones: otros.map(opcionCf) });
}
// Agrupación con un subdistribuidor que solo vende sus productos (o sin respuesta de listarProveedores): no se puede
// comprobar antes cuántos de sus artículos son suyos (falta un endpoint de artículos, pedido al desarrollador el
// 21/12/2026); se avisa. Si el producto ya está con él en esta tabla, es suyo.
if (surtido && esAlta && soloSuyos.has(cf) && puede(cf) === null) {
  const yaSuyo = lista.some((l) => t(l.clienteFactura) === cf && (pr.codigoArticulo
    ? sinCeros(l.codigoArticulo) === sinCeros(pr.codigoArticulo)
    : delProducto(l)));
  if (!yaSuyo) {
    resumen.aviso_proveedor = `${cfTxt(cf)} ${AVISO_SOLO_SUYOS}. Si este producto no está en su lista, la API no dejará `
      + 'añadirlo (no se compra a ese proveedor); en ese caso se puede añadir con el genérico o con otro subdistribuidor.';
  }
}

if (p.confirmacion && p.confirmacion === codigo) {
  return [{ json: { ejecutar: true, base: p.base, body, resumen, codigo_cliente: p.codigo_cliente } }];
}
return [{
  json: {
    tipo: 'vista_previa',
    ...(p.confirmacion ? { aviso: 'El código de confirmación no corresponde a estos datos (han cambiado): hay que volver a confirmar.' } : {}),
    resumen,
    codigo_confirmacion: codigo,
  },
}];
