// Código de los nodos "Preparar clientes tabla" y "Normalizar clientes tabla" del flujo chat-ia-clientes-ayc.json
// (build_workflow.py lo copia en el JSON, precedido de comun.js; MODO lo pone build_workflow.py delante).
// Herramienta consultar_clientes_tabla: qué clientes tienen asignada una tabla de precios especiales, de descuentos o
// de surtido (GET /api/<base>/listarClientes?codigoTabla=). Respuesta de la API (18/11/2026):
// { codigoTabla, descripcion, numeroClientes, clientes: [{ codigoCliente, nombreCliente, cif, direccion,
//   codigoPostal, poblacion, provincia }] }, o 404 { mensaje } si la tabla no existe. La 14 la tienen 211 clientes.
const LIMITE = 25;
const e = $('Entrada').first().json;
const tipo = TIPOS[t(e.tipo)];
const codigo = t(e.codigo_tabla);

if (MODO === 'preparar') {
  if (!tipo) return fallo('Indica si es la tabla de precios especiales, de descuentos o de surtido.');
  if (!/^\d+$/.test(codigo) || Number(codigo) <= 0) return fallo(`Número de tabla no válido: ${codigo || '(vacío)'}.`);
  // 998 (sin precios especiales o descuentos) y 999 (cliente bloqueado) las tienen miles de clientes: no se listan.
  if (['998', '999'].includes(String(Number(codigo)))) {
    return fallo(`La tabla ${Number(codigo)} es la de los clientes ${Number(codigo) === 998 ? `sin ${tipo.que}` : 'bloqueados'}: la tienen miles de clientes y no se listan.`);
  }
  return [{ json: { base: tipo.base, codigo_tabla: String(Number(codigo)) } }];
}

const { datos: d, error } = leerApi($input.first().json, tipo.que);
if (error) return fallo(error);
if (!Array.isArray(d?.clientes)) return fallo(d?.mensaje || `La API de ${tipo.que} ha dado un error.`);
// Filtro opcional por nombre, población, provincia, CIF o código (dato).
const { palabras, aciertos } = buscador(e.dato);
const clientes = d.clientes.map((c) => ({
  codigo: t(c.codigoCliente),
  nombre: sp(c.nombreCliente),
  cif: t(c.cif),
  poblacion: t(c.poblacion),
  provincia: t(c.provincia),
})).filter((c) => aciertos(`${c.codigo} ${c.nombre} ${c.cif} ${c.poblacion} ${c.provincia}`) === palabras.length)
  .sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'));
// Por provincia, para resumir tablas grandes.
const porProvincia = {};
d.clientes.forEach((c) => { const p = t(c.provincia) || 'SIN PROVINCIA'; porProvincia[p] = (porProvincia[p] || 0) + 1; });
// Texto para el usuario (el agente lo muestra tal cual).
const tb = { codigo: t(d.codigoTabla), descripcion: sp(d.descripcion), num_clientes: d.numeroClientes };
const lin = [`Tabla de ${tipo.que} ${Number(tb.codigo)}${tb.descripcion ? ` (${tb.descripcion})` : ''}: la tienen ${tb.num_clientes} clientes.`];
if (t(e.dato)) lin.push(`Con «${t(e.dato)}»: ${clientes.length}.`);
clientes.slice(0, LIMITE).forEach((c) => lin.push(`- ${c.nombre} (${c.codigo}), ${c.poblacion}${c.provincia ? ` (${c.provincia})` : ''}`));
if (clientes.length > LIMITE) {
  lin.push(`(se muestran ${LIMITE} de ${clientes.length}; se puede filtrar por nombre o población)`);
  lin.push(`Por provincia: ${Object.entries(porProvincia).sort((a, b) => b[1] - a[1]).map(([p, n]) => `${p} ${n}`).join(', ')}.`);
}
return [{ json: { tipo: tipo.que, tabla: tb, total: clientes.length, hay_mas: clientes.length > LIMITE, texto: lin.join('\n') } }];
