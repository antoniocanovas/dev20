// Código de los nodos "Preparar tablas" y "Normalizar tablas" del flujo de herramientas (build_workflow.py lo copia en
// el JSON, precedido de comun.js; MODO lo pone build_workflow.py delante).
// Herramienta buscar_tablas (23/12/2026): tablas de precios especiales, descuentos o surtido (CSA) por su descripción
// ("descripción promoción": p. ej. "CORTE" → CSA 190 EL CORTE INGLES) o por su número. GET /api/<base>/listar
// ?descripcion=&codigoTabla= → { numeroTablas, tablas: [{ codigoTabla, descripcion, tipo }] }; no distingue mayúsculas.
// Sin tipo, busca en los tres (una petición por tipo, de una en una).
const NOMBRE = { preciosEspeciales: 'Precios especiales', descuentos: 'Descuentos', surtidos: 'Surtido (CSA)' };
const LIMITE = 50;
const e = $('Entrada').first().json;

if (MODO === 'preparar') {
  const dato = t(e.dato);
  const tabla = t(e.codigo_tabla);
  if (!dato && !tabla) return fallo('Indica parte de la descripción de la tabla o su número.');
  if (tabla && !/^\d+$/.test(tabla)) return fallo(`Número de tabla no válido: ${tabla}.`);
  const tipos = TIPOS[t(e.tipo)] ? [TIPOS[t(e.tipo)].base] : ['preciosEspeciales', 'descuentos', 'surtidos'];
  return tipos.map((base) => ({ json: { base, descripcion: dato, codigo_tabla: tabla } }));
}

// normalizar: una respuesta por tipo, en el mismo orden que Preparar tablas.
const pedidos = $('Preparar tablas').all().map((i) => i.json);
const busqueda = t(e.dato) ? `cuya descripción contiene «${t(e.dato)}»` : `con el número ${t(e.codigo_tabla)}`;
const partes = [];
const errores = [];
let total = 0;
$input.all().forEach((it, i) => {
  const base = pedidos[i]?.base;
  const { datos, error } = leerApi(it.json, NOMBRE[base].toLowerCase(), true);
  if (error) { errores.push(`${NOMBRE[base]}: ${error}`); return; }
  if (!datos.length) return;
  total += datos.length;
  partes.push(`${NOMBRE[base]} (${datos.length}):\n${datos.slice(0, LIMITE).map((x) => `- ${Number(x.codigoTabla)} ${sp(x.descripcion)}`).join('\n')}`
    + (datos.length > LIMITE ? `\n- … y ${datos.length - LIMITE} más: afina la búsqueda.` : ''));
});
const texto = total
  ? `Tablas ${busqueda}:\n\n${partes.join('\n\n')}`
  : `No hay tablas ${busqueda}.`;
return [{ json: { total, texto: texto + (errores.length ? `\n\nNo se han podido consultar: ${errores.join('; ')}` : '') } }];
