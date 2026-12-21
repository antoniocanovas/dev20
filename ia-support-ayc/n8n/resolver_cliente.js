// Código de los nodos "¿Resolver cliente?" (MODO 'decidir'), "Resolver cliente" (MODO 'resolver') y "Entrada" (MODO
// 'entrada') del flujo chat-ia-clientes-ayc.json (build_workflow.py lo copia en el JSON, precedido de comun.js).
// Mejora del 18/11/2026 para ahorrar vueltas del agente: las herramientas de precios, descuentos y surtido (consultar y
// actualizar) aceptan en codigo_cliente el código, el CIF o parte del nombre. Si no es un código de cliente (10 cifras),
// se busca con consultarClientes (API resolver cliente):
//   - un solo cliente (o una sola coincidencia exacta de código o CIF) → se sigue con su código, sin otra vuelta;
//   - varios → se devuelve la lista para que el usuario elija (con cuántos hay por surtido, cadena y población);
//   - ninguno → error.
// "Entrada" es la entrada del subflujo para los demás nodos: la de Consulta con el código ya resuelto.
// Surtidos (21/12/2026): solo cuentan los clientes con surtido asignado (ni vacío ni 999, que es "sin surtido").
const c = $('Consulta').first().json;
const cliente = t(c.codigo_cliente);
const LIMITE = 10;

if (MODO === 'decidir') {
  const resolver = !!TIPOS[c.accion] && !t(c.codigo_tabla) && !!cliente && !/^\d{10}$/.test(cliente);
  return [{ json: { resolver, dato: cliente.toUpperCase() } }];
}

if (MODO === 'entrada') {
  const r = $('Resolver cliente').isExecuted ? $('Resolver cliente').first().json : null;
  return [{ json: { ...c, ...(r ? { codigo_cliente: r.codigo, nombre_cliente: r.nombre } : {}) } }];
}

// MODO 'resolver'
const { datos: lista, error } = leerApi($input.first().json, 'clientes', true);
if (error) return fallo(error);
const dato = cliente.toUpperCase();
const clientes = lista.map((x) => ({
  codigo: t(x.codigoCliente), nombre: sp(x.nombreCliente), cif: t(x.cif), poblacion: t(x.poblacion),
  cadena: sp(x.nombreClienteCadena), factura_a: sp(x.nombreClienteFactura),
  surtido: t(x.codigoTablaSurtido) ? `${t(x.codigoTablaSurtido)} ${sp(x.descripcionSurtido)}` : '',
  codigo_surtido: t(x.codigoTablaSurtido),
}));
const conSurtido = (x) => !!x.codigo_surtido && !['998', '999'].includes(String(Number(x.codigo_surtido)));
const esSurtido = TIPOS[c.accion]?.base === 'surtidos';
const sinSurtido = esSurtido ? clientes.filter((x) => !conSurtido(x)).length : 0;
if (esSurtido) clientes.splice(0, clientes.length, ...clientes.filter(conSurtido));
const exactos = clientes.filter((x) => x.codigo === dato || x.cif === dato);
const elegido = exactos.length === 1 ? exactos[0] : clientes.length === 1 ? clientes[0] : null;
if (elegido) return [{ json: { resuelto: true, codigo: elegido.codigo, nombre: elegido.nombre } }];
if (!clientes.length) {
  return fallo(sinSurtido ? `Los ${sinSurtido} clientes que coinciden con «${cliente}» no tienen surtido asignado.`
    : `No hay ningún cliente con «${cliente}» en el nombre, CIF, código, subdistribuidor, cadena o surtido.`);
}

// Varios: lista corta y recuento por surtido, cadena y población (para acotar, o para contestar por surtido si todos
// comparten el mismo).
const cuenta = (campo) => {
  const r = {};
  clientes.forEach((x) => { const k = x[campo] || '(ninguno)'; r[k] = (r[k] || 0) + 1; });
  return Object.entries(r).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([k, n]) => `${k}: ${n}`).join('; ');
};
const linea = (x, i) => `${i + 1}. ${x.nombre} (${x.codigo}), CIF ${x.cif}, ${x.poblacion}`
  + (x.cadena && x.cadena !== x.nombre ? `, cadena ${x.cadena}` : '')
  + (x.surtido ? `, surtido ${x.surtido}` : '');
const texto = [`Hay ${clientes.length} clientes${esSurtido ? ' con surtido' : ''} que coinciden con «${cliente}»`
  + `${sinSurtido ? ` (sin contar ${sinSurtido} sin surtido asignado)` : ''}.`,
  ...clientes.slice(0, LIMITE).map(linea),
  ...(clientes.length > LIMITE ? [`(y ${clientes.length - LIMITE} más)`, `Por surtido: ${cuenta('surtido')}.`,
    `Por cadena: ${cuenta('cadena')}.`, `Por población: ${cuenta('poblacion')}.`] : []),
].join('\n');
// En consultas de surtido, si varios de esos clientes comparten un surtido, se ofrece consultarlo directamente (el
// agente no lo hacía por su cuenta: 18/11/2026, CUDAL, 26 de 144 con el 455).
let sugerencia = '';
if (esSurtido) {
  const porSurtido = {};
  clientes.filter((x) => x.surtido).forEach((x) => { porSurtido[x.surtido] = (porSurtido[x.surtido] || 0) + 1; });
  const top = Object.entries(porSurtido).sort((a, b) => b[1] - a[1]).filter(([, n]) => n >= 2).slice(0, 3);
  if (top.length) {
    sugerencia = `\nSurtidos que comparten varios de ellos: ${top.map(([k, n]) => `${k} (${n} clientes)`).join(', ')}. `
      + 'Se puede consultar directamente uno de esos surtidos por su número, sin elegir cliente.';
  }
}
return [{ json: { resuelto: false, requiere_eleccion: true, total: clientes.length, texto: texto + sugerencia } }];
