// Código del nodo "Normalizar" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo copia en el JSON, precedido
// de comun.js). Convierte la respuesta de consultarClientes en { total, requiere_eleccion, hay_mas, resultados }.
const LIMITE = 10;
const dato = t($('Entrada').first().json.dato).toUpperCase();

if (!dato) return fallo('Falta el dato a buscar (nombre, CIF/NIF o código de cliente).');
const { datos: lista, error } = leerApi($input.first().json, 'clientes', true);
if (error) return fallo(error);

// nombreClienteCadena solo viene si el cliente es de una cadena (~4 %) y nombreClienteFactura (el subdistribuidor, la
// "Factura a" del ERP; 21/12/2026) casi siempre es igual al nombre: se dejan vacíos si faltan o coinciden con el nombre.
// tipo = surtidos (21/12/2026): solo los clientes con surtido asignado (ni vacío ni 999).
const distinto = (v, nombre) => (t(v) && t(v) !== nombre ? t(v) : '');
// Desde el 18/11/2026 la API busca también por cliente factura, cadena y descripción del surtido, y devuelve el
// surtido del cliente (codigoTablaSurtido, descripcionSurtido). No dice por qué ha salido cada uno: se deduce
// (coincide_por) comparando el dato, sin tildes, con cada campo.
const tiene = (v) => plano(v).includes(plano(dato));
const clientes = lista.map((c) => ({
  codigo: t(c.codigoCliente),
  nombre: sp(c.nombreCliente),
  cadena: distinto(sp(c.nombreClienteCadena), sp(c.nombreCliente)),
  subdistribuidor: distinto(sp(c.nombreClienteFactura), sp(c.nombreCliente)),
  surtido: t(c.codigoTablaSurtido) ? `${t(c.codigoTablaSurtido)} ${sp(c.descripcionSurtido)}`.trim() : '',
  cif: t(c.cif),
  direccion: t(c.direccion),
  codigo_postal: t(c.codigoPostal),
  poblacion: t(c.poblacion),
  provincia: t(c.provincia),
  coincide_por: t(c.codigoCliente) === dato || t(c.cif) === dato ? 'código o CIF'
    : tiene(c.nombreCliente) ? 'nombre'
      : tiene(c.nombreClienteFactura) ? 'subdistribuidor'
        : tiene(c.nombreClienteCadena) ? 'cadena'
          : tiene(c.descripcionSurtido) ? 'surtido' : 'otro',
}));
const soloSurtido = t($('Entrada').first().json.tipo) === 'surtidos';
const sinSurtido = soloSurtido ? clientes.filter((c) => !c.surtido || /^99[89]\b/.test(c.surtido)).length : 0;
if (soloSurtido) clientes.splice(0, clientes.length, ...clientes.filter((c) => c.surtido && !/^99[89]\b/.test(c.surtido)));
// Cuántos han salido por cada motivo (para "297 clientes facturan a VICKY FOODS").
const coincidencias = {};
clientes.forEach((c) => { coincidencias[c.coincide_por] = (coincidencias[c.coincide_por] || 0) + 1; });

// Primero las coincidencias exactas de código o CIF, después por nombre.
const exacto = (c) => (c.codigo === dato || c.cif === dato ? 0 : 1);
clientes.sort((a, b) => exacto(a) - exacto(b) || a.nombre.localeCompare(b.nombre, 'es'));

return [{
  json: {
    dato,
    total: clientes.length,
    ...(soloSurtido ? { sin_surtido_descartados: sinSurtido } : {}),
    coincidencias,
    requiere_eleccion: clientes.length > 1,
    hay_mas: clientes.length > LIMITE,
    resultados: clientes.slice(0, LIMITE),
  },
}];
