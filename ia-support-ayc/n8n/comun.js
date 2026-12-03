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

// Cliente factura de las líneas de surtido. La API no da el nombre: los conocidos van aquí; el resto, por su código.
const GENERICO = '0000000001';
const NOMBRES_CF = { [GENERICO]: 'Genérico', '4400000173': 'VICKY FOODS PRODUCTS SLU' };
const nombreCf = (c) => NOMBRES_CF[c] || (c ? `Cliente factura ${c}` : 'Sin cliente factura');
// Nombre y código sin repetir el código cuando no se conoce el nombre: "VICKY FOODS PRODUCTS SLU (4400000173)", "cliente factura 4400000554".
const cfTxt = (c) => (NOMBRES_CF[c] ? `${NOMBRES_CF[c]} (${c})` : nombreCf(c));
// Clientes factura con filtrarProveedorSN = 'S' en alguna línea (30/11/2026): ese subdistribuidor solo vende sus propios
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
  if (lista && !Array.isArray(d)) return { error: d?.mensaje || `La API de ${que} ha dado un error.` };
  return { datos: d };
}

// Búsqueda por palabras en las descripciones, sin tildes ni mayúsculas y sin palabras vacías
// ("poker de vainilla" → POKER, VAINILLA). aciertos(texto) = cuántas palabras de la búsqueda contiene el texto.
const plano = (s) => t(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toUpperCase();
const VACIAS = new Set(['DE', 'DEL', 'LA', 'EL', 'LOS', 'LAS', 'CON', 'Y', 'EN', 'AL', 'A', 'UN', 'UNA', 'PARA', 'POR']);
function buscador(busqueda) {
  const palabras = plano(busqueda).split(/[\s,.;]+/).filter((w) => w && !VACIAS.has(w));
  return { palabras, aciertos: (texto) => { const p = plano(texto); return palabras.filter((w) => p.includes(w)).length; } };
}

// Código de artículo sin ceros a la izquierda (0129 = 129).
const sinCeros = (c) => t(c).replace(/^0+(?=.)/, '');

// Línea de precios especiales, descuentos o surtido de listarProductos → { tabla, descripcion_tabla, articulo,
// descripcion, codigo_marca, marca, codigo_grupo, grupo, prefamilia, familia, <campo>, desde, hasta, vigente, clase }.
// Surtido (campo null): sin valor y con codigo_cf (cliente factura); clase aviso = marca especial (SOLOENDOSO...).
// hasta vacío = sin fin (31/12/2500). clase: articulo | marca (marca completa) | grupo (grupo, con o sin marca) |
// familia | general (sin marca, grupo, familia ni artículo).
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
  l.clase = l.articulo ? (campo || /^\d+$/.test(l.articulo) ? 'articulo' : 'aviso') : l.codigo_grupo ? 'grupo' : l.codigo_marca ? 'marca'
    : (l.prefamilia || l.familia) ? 'familia' : 'general';
  return l;
}

// Marca y grupo de artículos que no tienen línea propia en la tabla consultada, sacados de las líneas de ese artículo
// en cualquier tabla (nodo "API artículo": listarProductos sin tabla). Devuelve como mucho 5 artículos distintos
// { articulo, descripcion, codigo_marca, marca, codigo_grupo, grupo } que coinciden con la búsqueda (código o palabras).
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
      marca: sp(p.descripcionMarca) || t(p.codigoMarca), codigo_grupo: t(p.codigoGrupo), grupo: sp(p.descripcionGrupo) || t(p.codigoGrupo) };
    const ok = porCodigo ? sinCeros(a) === sinCeros(b) : aciertos(`${a} ${r.descripcion} ${r.marca} ${r.grupo}`) === palabras.length;
    if (ok) vistos.set(sinCeros(a), r);
  }
  return [...vistos.values()].slice(0, 5);
}

// Línea que se aplica a un artículo sin línea propia (regla del ERP, 18/11/2026): la del grupo de su marca
// (marca+grupo), si no la de su marca completa, si no la de su grupo (línea de grupo sin marca), si no la general.
// lineas: de la clase marca, grupo o general, ya vigentes. Devuelve la línea o null.
function lineaAplicable(art, lineas) {
  const m = art.codigo_marca;
  const g = art.codigo_grupo;
  return lineas.find((l) => l.clase === 'grupo' && m && g && l.codigo_marca === m && l.codigo_grupo === g)
    || lineas.find((l) => l.clase === 'marca' && m && l.codigo_marca === m)
    || lineas.find((l) => l.clase === 'grupo' && g && !l.codigo_marca && l.codigo_grupo === g)
    || lineas.find((l) => l.clase === 'general')
    || null;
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
