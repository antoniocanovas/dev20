// Funciones comunes de los nodos Code del flujo chat-ia-clientes-ayc.json. build_workflow.py pone este fichero
// delante del código de cada nodo, así que lo que se define aquí no se puede volver a declarar en los otros .js.
const t = (v) => String(v ?? '').trim();
// Quita los espacios de relleno de las descripciones del ERP.
const sp = (v) => t(v).replace(/\s{2,}/g, ' ');
// dd/mm/aaaa → aaaa-mm-dd, para comparar fechas como texto.
const iso = (f) => t(f).split('/').reverse().join('-');
const hoyIso = () => $now.setZone('Europe/Madrid').toFormat('yyyy-MM-dd');
const fallo = (mensaje) => [{ json: { error: mensaje } }];

// Acciones de las herramientas de tablas: base de la URL de la API (/api/<base>/...), nombre para los mensajes y
// campo del valor (null en surtidos).
const TIPOS = {
  preciosEspeciales: { base: 'preciosEspeciales', que: 'precios especiales', campo: 'precio' },
  descuentos: { base: 'descuentos', que: 'descuentos', campo: 'descuento' },
  surtidos: { base: 'surtidos', que: 'surtido', campo: null },
};
TIPOS.actualizarPreciosEspeciales = TIPOS.preciosEspeciales;
TIPOS.actualizarDescuentos = TIPOS.descuentos;
TIPOS.actualizarSurtidos = TIPOS.surtidos;

// Subdistribuidor de las líneas de surtido (en la API, clienteFactura; los usuarios lo llaman subdistribuidor desde el
// 21/12/2026: la empresa a la que facturamos, que ha vendido en el cliente y nos contrata el suministro en su nombre).
// La API no da el nombre: los conocidos van aquí; el resto, por su código.
const GENERICO = '0000000001';
// Los subdistribuidores son también fichas de cliente (44000…): los nombres salen de consultarClientes (21/12/2026).
// Uno nuevo sale como "Subdistribuidor 44000…" hasta que se añade aquí.
const NOMBRES_CF = {
  [GENERICO]: 'Genérico',
  '4400000173': 'VICKY FOODS PRODUCTS SLU',
  '4400000175': 'VICKY FOODS PRODUCTS SLU ALIME. INFANTIL',
  '4400000554': 'JESUS NAVARRO, S.A.',
  '4400000555': 'JESUS NAVARRO, S.A. (OTRAS MARCAS)',
  '4400000556': 'JESUS NAVARRO, S.A. (IVA REDUCIDO)',
  '4400000557': 'JESUS NAVARRO, S.A. (PASTELERIA)',
  '4400000558': 'JESUS NAVARRO, S.A. (BIO)',
  '4400000159': 'PANDIETA, SDAD. COOP. LTDA.',
  '4400000660': 'TRIGORICO, S.L.U.',
  '4400001075': 'DULGANDIA, S.L. UNIPERSONAL',
};
const nombreCf = (c) => NOMBRES_CF[c] || (c ? `Subdistribuidor ${c}` : 'Sin subdistribuidor');
// Nombre y código sin repetir el código cuando no se conoce el nombre: "VICKY FOODS PRODUCTS SLU (4400000173)", "subdistribuidor 4400000554".
const cfTxt = (c) => (NOMBRES_CF[c] ? `${NOMBRES_CF[c]} (${c})` : nombreCf(c));
// Subdistribuidores con filtrarProveedorSN = 'S' en alguna línea (30/11/2026): ese subdistribuidor solo vende sus propios
// productos; si se añade al surtido con él un artículo de otro proveedor, la API devuelve un 400 ("no pertenece al
// proveedor del subdistribuidor"). Desde el 03/12/2026, articulos/listarProveedores da los proveedores de un artículo y
// Plan actualización lo comprueba antes de la vista previa.
const cfSoloSuyos = (lineas) => new Set(lineas.filter((l) => t(l.filtrarProveedorSN).toUpperCase() === 'S').map((l) => t(l.clienteFactura)));
// Proveedor de un subdistribuidor: el mismo número con 40 delante en vez de 44 (4400000554 → 4000000554, JESUS NAVARRO /
// Carmencita; 4400000173 → 4000000173, VICKY FOODS). Comprobado el 03/12/2026 con los surtidos y con el mensaje del 400.
const proveedorCf = (cf) => (/^44\d{8}$/.test(cf) ? `40${cf.slice(2)}` : '');
const AVISO_SOLO_SUYOS = 'solo vende sus propios productos: no se le puede añadir un producto de otro proveedor';

// Mensaje de la API dentro de un error de n8n: '404 - {"mensaje":"No hay datos comerciales (CLP) ..."}'.
const mensajeApi = (err) => (String(err?.message || '').match(/"(?:mensaje|message)"\s*:\s*"([^"]*)"/) || [])[1];

// Lee la salida de un nodo HTTP de la API ({ data } en texto, o { error } si no ha respondido).
// Devuelve { datos } o { error } con un mensaje para el usuario. lista = true: se espera un array.
function leerApi(r, que, lista = false) {
  if (r.error) {
    return { error: mensajeApi(r.error) || `La API de ${que} no responde o ha dado un error. Prueba de nuevo en unos segundos.` };
  }
  let d;
  try {
    d = JSON.parse(r.data);
  } catch (err) {
    return { error: `La API de ${que} ha devuelto una respuesta no válida.` };
  }
  // consultarClientes devuelve desde el 23/12/2026 {dato, numeroClientes, numeroBloqueados, clientes} (solo no bloqueados).
  // Igual articulos/listar {numeroArticulos, numeroBloqueados, articulos} y …/listar {numeroTablas, tablas}.
  if (lista && !Array.isArray(d)) d = [d?.clientes, d?.articulos, d?.tablas].find(Array.isArray) || d;
  if (lista && !Array.isArray(d)) return { error: d?.mensaje || `La API de ${que} ha dado un error.` };
  return { datos: d };
}

// Búsqueda por palabras en las descripciones, sin tildes ni mayúsculas y sin palabras vacías
// ("poker de vainilla" → POKER, VAINILLA). aciertos(texto) = cuántas palabras de la búsqueda contiene el texto.
// En el ERP es "MADALENA" (sin g): "magdalenas" se busca como "madalenas" (28/12/2026).
const plano = (s) => t(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase().replace(/MAGDALEN/g, 'MADALEN');
const VACIAS = new Set(['DE', 'DEL', 'LA', 'EL', 'LOS', 'LAS', 'CON', 'Y', 'EN', 'AL', 'A', 'UN', 'UNA', 'PARA', 'POR']);
function buscador(busqueda) {
  const palabras = plano(busqueda).split(/[\s,.;]+/).filter((w) => w && !VACIAS.has(w));
  return { palabras, aciertos: (texto) => { const p = plano(texto); return palabras.filter((w) => p.includes(w)).length; } };
}

// Código de artículo sin ceros a la izquierda (0129 = 129).
const sinCeros = (c) => t(c).replace(/^0+(?=.)/, '');

// Línea de precios especiales, descuentos o surtido de listarProductos → { tabla, descripcion_tabla, articulo,
// descripcion, codigo_marca, marca, codigo_grupo, grupo, prefamilia, familia, <campo>, desde, hasta, vigente, clase }.
// Surtido (campo null): sin valor y con codigo_cf (subdistribuidor); clase aviso = marca especial (SOLOENDOSO...).
// hasta vacío = sin fin (31/12/2500). clase: articulo | aviso | agrupacion | general (sin artículo ni agrupación).
// Agrupaciones (21/12/2026): grupo, prefamilia, marca y familia son clasificaciones INDEPENDIENTES del artículo. Una
// línea sin artículo puede llevar una o varias (en la 242: marca DULCES + grupo GRANEA + prefamilia 1) y vale para los
// artículos que cumplen todas las que lleva. La API no da la descripción de la prefamilia ni de la familia.
function lineaCondicion(p, campo, hoy) {
  const hasta = t(p.fechaFin);
  const l = {
    tabla: t(p.codigoTabla),
    descripcion_tabla: sp(p.descripcionTabla),
    articulo: t(p.codigoArticulo),
    descripcion: sp(p.descripcion),
    codigo_marca: t(p.codigoMarca),
    marca: sp(p.descripcionMarca) || t(p.codigoMarca),
    codigo_grupo: t(p.codigoGrupo),
    grupo: sp(p.descripcionGrupo) || t(p.codigoGrupo),
    prefamilia: t(p.codigoPreFamilia),
    familia: t(p.codigoFamilia),
    ...(campo ? { [campo]: p[campo] } : { codigo_cf: t(p.clienteFactura) }),
    desde: t(p.fechaDesde),
    hasta: hasta && !hasta.endsWith('/2500') ? hasta : '',
  };
  l.vigente = (!l.desde || iso(l.desde) <= hoy) && (!l.hasta || hoy <= iso(l.hasta));
  l.clase = l.articulo ? (campo || /^\d+$/.test(l.articulo) ? 'articulo' : 'aviso')
    : DIMENSIONES.some(([c]) => l[c]) ? 'agrupacion' : 'general';
  return l;
}

// Dimensiones de agrupación: [campo del código en la línea normalizada, campo de la descripción, nombre]. El orden es
// el de los textos ("Grupo X + prefamilia Y + marca Z + familia W").
const DIMENSIONES = [['codigo_grupo', 'grupo', 'grupo'], ['prefamilia', 'prefamilia', 'prefamilia'],
  ['codigo_marca', 'marca', 'marca'], ['familia', 'familia', 'familia']];
// "Grupo GR ENVUELTO DSOL 1 + marca DULCESOL" (o con códigos, si no hay descripción).
const agrupacionTxt = (l) => {
  const s = DIMENSIONES.filter(([c]) => l[c]).map(([c, d, n]) => `${n} ${l[d] || l[c]}`).join(' + ');
  return s.charAt(0).toUpperCase() + s.slice(1);
};
// ¿Vale la línea de agrupación para el artículo? Tiene que coincidir en todas las dimensiones que lleva la línea.
// art: { codigo_marca, codigo_grupo, prefamilia, familia } (los que se sepan).
const incluye = (l, art) => DIMENSIONES.every(([c]) => !l[c] || l[c] === art[c]);

// Agrupaciones (marca, grupo, prefamilia y familia) de artículos que no tienen línea propia en la tabla consultada
// (nodo "API artículo": con un código, articulos/listar desde el 23/12/2026, que da las del ERP aunque el artículo no
// tenga ninguna línea y no devuelve los bloqueados; con palabras, articulos/buscar desde el 28/12/2026, tampoco con
// bloqueados; ninguno de los dos da la descripción de la marca ni del grupo, solo sus códigos). Devuelve
// como mucho 5 artículos distintos { articulo, descripcion, codigo_marca, marca, codigo_grupo, grupo, prefamilia,
// familia } que coinciden con la búsqueda (código o palabras).
function articulosFuera(busqueda) {
  const nodo = $('API artículo');
  if (!nodo.isExecuted) return null;
  const { datos, error } = leerApi(nodo.first().json, 'artículos', true);
  if (error) return null;
  const b = t(busqueda);
  const { palabras, aciertos } = buscador(b);
  const porCodigo = /^\d+$/.test(b);
  const vistos = new Map();
  for (const p of datos) {
    const a = t(p.codigoArticulo);
    if (!a || vistos.has(sinCeros(a))) continue;
    const r = { articulo: a, descripcion: sp(p.descripcion), codigo_marca: t(p.codigoMarca),
      marca: sp(p.descripcionMarca) || t(p.codigoMarca), codigo_grupo: t(p.codigoGrupo), grupo: sp(p.descripcionGrupo) || t(p.codigoGrupo),
      prefamilia: t(p.codigoPreFamilia), familia: t(p.codigoFamilia) };
    const ok = porCodigo ? sinCeros(a) === sinCeros(b) : aciertos(`${a} ${r.descripcion} ${r.marca} ${r.grupo}`) === palabras.length;
    if (ok) vistos.set(sinCeros(a), r);
  }
  return [...vistos.values()].slice(0, 5);
}

// Líneas que afectan a un artículo sin línea propia (21/12/2026): las de agrupación que lo incluyen; si no hay ninguna,
// la general. Si son varias, el chat las enseña todas sin decir cuál aplica el ERP: el orden entre grupo, prefamilia,
// marca y familia está pendiente de confirmar con AYC (antes, 18/11: grupo de su marca > marca > grupo sin marca).
// lineas: de la clase agrupacion o general, ya vigentes. Devuelve una lista (vacía si no le afecta ninguna).
function lineasAplicables(art, lineas) {
  const ag = lineas.filter((l) => l.clase === 'agrupacion' && incluye(l, art));
  return ag.length ? ag : lineas.filter((l) => l.clase === 'general');
}

// --- Presentación (18/11/2026): los nodos Normalizar devuelven el texto ya preparado (campo texto), para que el
// agente lo muestre tal cual en vez de montarlo él (menos reglas en el prompt, menos tokens y totales exactos).
const numEs = (v, dec = 4) => Number(v).toLocaleString('es-ES', { maximumFractionDigits: dec });
// 1,35 € / 6,5 %.
const valorTxt = (campo, v) => (v === undefined || v === null || v === '' ? ''
  : campo === 'precio' ? `${Number(v).toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 4 })} €`
    : `${numEs(v)} %`);
// Fechas de una línea: "a partir del dd/mm/aaaa" si aún no ha empezado, "hasta dd/mm/aaaa" si tiene fin.
const fechasTxt = (l) => [l.vigente === false && l.desde && iso(l.desde) > hoyIso() ? `a partir del ${l.desde}` : '',
  l.hasta ? `hasta ${l.hasta}` : ''].filter(Boolean).join(', ');
const conFechas = (s, l) => { const f = fechasTxt(l); return f ? `${s} (${f})` : s; };
// "Tabla 14 (04CDP CAD 14 UPPER TIENDAS), la comparten 211 clientes".
const tablaTxt = (que, tb) => `Tabla de ${que} ${Number(tb.codigo)}${tb.descripcion ? ` (${tb.descripcion})` : ''}`
  + (tb.num_clientes > 1 ? `, la comparten ${tb.num_clientes} clientes` : tb.num_clientes === 1 ? ', solo la tiene este cliente' : '');
// Agrupa una lista por clave conservando el orden de aparición: [[clave, elementos], ...].
function agrupar(lista, clave) {
  const m = new Map();
  lista.forEach((x) => { const k = clave(x); if (!m.has(k)) m.set(k, []); m.get(k).push(x); });
  return [...m.entries()];
}
