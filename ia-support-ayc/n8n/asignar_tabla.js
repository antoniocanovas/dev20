// Código de los nodos de crear_tabla y asignar_tabla (28/12/2026) del flujo de herramientas (build_workflow.py lo copia
// en el JSON, precedido de comun.js y de const MODO = '<modo>'):
//   crear_tabla:   Plan crear (MODO 'plan_crear', tras API tablas crear = …/listar) → ¿Crear? → API crear → Resultado
//                  crear (MODO 'resultado_crear') → Registro tablas → Respuesta tablas (MODO 'respuesta').
//   asignar_tabla: Preparar asignación (MODO 'preparar') → API tabla asignar (…/listarClientes de la tabla destino) →
//                  Clientes asignar (MODO 'clientes': un item por cliente) → API cliente asignar (consultarClientes) →
//                  API tabla actual (…/consultar del cliente) → Centrales (MODO 'centrales') → ¿Tiendas? → API tiendas
//                  (consultarClientes por la cadena) → Plan asignación (MODO 'plan') → ¿Asignar? → Items asignar (MODO
//                  'items') → API asignar (POST …/asignarCliente, de uno en uno) → Resultado asignación (MODO
//                  'resultado') → Registro tablas → Respuesta tablas.
// Decisiones del usuario (18/12 y 28/12/2026): la tabla nueva se crea VACÍA y las líneas se dan de alta una a una; se
// asigna a uno o varios clientes; si uno es una central (su nombre = el de su cadena), se ofrece asignar también sus
// tiendas, en el mismo cambio y con una sola confirmación. Quitar el surtido a un cliente = asignar la tabla 0 (solo en
// surtidos). Quitar precios o descuentos NO es asignar: es cerrar las líneas (quitar_precios_especiales/quitar_descuentos).
const e = $('Entrada').first().json;
const TIPO_TABLA = TIPOS[t(e.tipo)] || null;
const NOMBRE_TABLA = { preciosEspeciales: 'precios especiales', descuentos: 'descuentos', surtidos: 'surtido (CSA)' };
const hash = (obj) => {
  let h = 5381;
  for (const c of JSON.stringify(obj)) h = ((h * 33) ^ c.charCodeAt(0)) >>> 0;
  return `C${h.toString(36).toUpperCase().padStart(7, '0').slice(-6)}`;
};
const vistaPrevia = (resumen, codigo) => [{ json: { tipo: 'vista_previa',
  ...(t(e.confirmacion) ? { aviso: 'El código de confirmación no corresponde a estos datos (han cambiado): hay que volver a confirmar.' } : {}),
  resumen, codigo_confirmacion: codigo } }];
const tipoValido = () => (TIPO_TABLA ? '' : 'Indica el tipo de tabla: precios especiales, descuentos o surtido.');
const fila = (extra) => ({ fecha: $now.toISO(), usuario: 'revision', tipo: TIPO_TABLA ? TIPO_TABLA.que : '', codigo_cliente: '',
  cliente_factura: '', valor_anterior: '', valor_nuevo: '', fecha_desde: '', fecha_fin: '', ...extra });
// Respuesta de un POST (texto en data, o error de n8n).
function leerPost(r) {
  if (r.error) return { error: mensajeApi(r.error) || t(r.error.message) || 'La API no ha respondido.' };
  try {
    const d = JSON.parse(r.data);
    return d && d.mensaje && !d.codigoTabla && d.codigoTabla !== 0 ? { error: d.mensaje } : { datos: d };
  } catch (err) {
    return { error: 'La API ha devuelto una respuesta no válida.' };
  }
}

// --- crear_tabla
if (MODO === 'plan_crear') {
  if (tipoValido()) return fallo(tipoValido());
  const descripcion = sp(e.dato).toUpperCase();
  if (!descripcion) return fallo('Falta la descripción de la tabla nueva.');
  if (descripcion.length > 30) return fallo(`La descripción tiene ${descripcion.length} caracteres: como mucho 30.`);
  const num = t(e.codigo_tabla);
  // Como mucho 3 cifras (29/12/2026): el ERP solo admite números de tabla de 3 cifras; la API crea una de 4 sin
  // error, pero queda rota (la CDP 1000 y la 1002 dan 500 "error de conversión"). Sin número, la API busca un hueco.
  if (num && (!/^\d{1,3}$/.test(num) || Number(num) <= 0 || [998, 999].includes(Number(num)))) {
    return fallo(`Número de tabla no válido: ${num}. Tiene que ser de 1 a 997 (el ERP solo admite 3 cifras; la 998 y la 999 están reservadas).`);
  }
  // API tablas crear: …/listar con el número (¿existe ya?) o con la descripción (¿hay otras que se llaman igual?).
  const { datos } = leerApi($('API tablas crear').first().json, 'tablas');
  const existentes = Array.isArray(datos?.tablas) ? datos.tablas : [];
  if (num) {
    const ya = existentes.find((x) => Number(x.codigoTabla) === Number(num));
    if (ya) return fallo(`Ya existe la tabla de ${TIPO_TABLA.que} ${Number(num)} (${sp(ya.descripcion)}). Elige otro número o déjalo vacío para usar el siguiente libre.`);
  }
  const iguales = num ? [] : existentes.filter((x) => sp(x.descripcion).toUpperCase() === descripcion);
  const body = { subEmpresa: 'AYC', descripcion, ...(num ? { codigoTabla: Number(num) } : {}) };
  const codigo = hash({ crear: TIPO_TABLA.base, body });
  const resumen = {
    operacion: 'crear tabla',
    que: NOMBRE_TABLA[TIPO_TABLA.base],
    descripcion,
    numero: num ? Number(num) : 'el primer hueco libre (lo da el ERP al crearla)',
    vacia: true,
    ...(iguales.length ? { aviso: `Ya hay ${iguales.length} tabla(s) con esa descripción: ${iguales.map((x) => `${x.codigoTabla}`).join(', ')}.` } : {}),
  };
  if (t(e.confirmacion) && t(e.confirmacion) === codigo) return [{ json: { ejecutar: true, base: TIPO_TABLA.base, body, resumen } }];
  return vistaPrevia(resumen, codigo);
}

if (MODO === 'resultado_crear') {
  const plan = $('Plan crear').first().json;
  const r = leerPost($input.first().json);
  const ok = !r.error && r.datos?.codigoTabla !== undefined;
  const mensaje = ok ? `Creada la tabla ${r.datos.codigoTabla}` : r.error || 'Respuesta inesperada de la API.';
  return [{ json: {
    respuesta: { tipo: 'resultado', guardado: ok, operacion: 'crear tabla', mensaje, que: plan.resumen.que,
      ...(ok ? { tabla: { codigo: String(r.datos.codigoTabla), descripcion: sp(r.datos.descripcion) } } : {}) },
    fila: fila({ codigo_tabla: ok ? Number(r.datos.codigoTabla) : Number(plan.body.codigoTabla) || 0, producto: plan.body.descripcion,
      operacion: 'crear tabla', resultado: ok ? 'ok' : 'error', mensaje, peticion: JSON.stringify(plan.body) }),
  } }];
}

// --- asignar_tabla
if (MODO === 'preparar') {
  if (tipoValido()) return fallo(tipoValido());
  const num = t(e.codigo_tabla);
  if (!/^\d{1,5}$/.test(num)) return fallo('Falta el número de la tabla que se asigna (en surtidos, 0 para quitarle el surtido).');
  const n = Number(num);
  if (n === 0 && TIPO_TABLA.base !== 'surtidos') {
    return fallo('La tabla 0 solo vale en surtidos (quitar el surtido). Para quitar precios especiales o descuentos se cierran sus líneas con fecha de ayer.');
  }
  if (n === 999) return fallo('La tabla 999 es la de los clientes bloqueados: no se asigna desde el chat.');
  const codigos = [...new Set(t(e.dato).split(/[\s,;]+/).filter(Boolean))];
  if (!codigos.length) return fallo('Faltan los clientes: sus códigos de 10 cifras (si solo tienes el nombre, búscalos antes).');
  const malos = codigos.filter((c) => !/^\d{10}$/.test(c));
  if (malos.length) return fallo(`No son códigos de cliente (10 cifras): ${malos.join(', ')}. Búscalos antes por su nombre.`);
  if (codigos.length > 20) return fallo('Como mucho 20 clientes a la vez (las tiendas de una central no cuentan).');
  return [{ json: { base: TIPO_TABLA.base, codigo_tabla: n, codigos } }];
}

if (MODO === 'clientes') {
  const p = $('Preparar asignación').first().json;
  if (p.codigo_tabla !== 0) {
    const r = leerApi($('API tabla asignar').first().json, 'tablas');
    if (r.error) return fallo(/no se encontr|no existe/i.test(r.error) ? `No existe la tabla de ${TIPO_TABLA.que} ${p.codigo_tabla}.` : r.error);
  }
  return p.codigos.map((codigo) => ({ json: { codigo } }));
}

// Datos de un cliente de la lista de consultarClientes (exacto por código).
const ficha = (x) => ({ codigo: t(x.codigoCliente), nombre: sp(x.nombreCliente), poblacion: t(x.poblacion),
  cadena: sp(x.nombreClienteCadena), surtido: t(x.codigoTablaSurtido) });

if (MODO === 'centrales') {
  // Un item por central con tiendas posibles (dato = nombre de la cadena) o uno solo { saltar: true }.
  if (t(e.tiendas) === 'no') return [{ json: { saltar: true } }];
  const centrales = $('API cliente asignar').all().map((it, i) => {
    const codigo = $('Clientes asignar').all()[i].json.codigo;
    const { datos } = leerApi(it.json, 'clientes', true);
    const x = (datos || []).map(ficha).find((c) => c.codigo === codigo);
    return x && x.cadena && x.cadena === x.nombre ? x.cadena : '';
  }).filter(Boolean);
  const unicas = [...new Set(centrales)];
  return unicas.length ? unicas.map((dato) => ({ json: { dato } })) : [{ json: { saltar: true } }];
}

if (MODO === 'plan') {
  const p = $('Preparar asignación').first().json;
  const tablaApi = p.codigo_tabla === 0 ? null : leerApi($('API tabla asignar').first().json, 'tablas').datos;
  const destino = p.codigo_tabla === 0 ? { codigo: '0', descripcion: 'sin surtido' }
    : { codigo: String(p.codigo_tabla), descripcion: sp(tablaApi?.descripcion), num_clientes: tablaApi?.numeroClientes };
  // Clientes nombrados: su ficha (consultarClientes, solo no bloqueados) y su tabla actual (…/consultar).
  const nombrados = [];
  const faltan = [];
  $('Clientes asignar').all().forEach((it, i) => {
    const codigo = it.json.codigo;
    const { datos } = leerApi($('API cliente asignar').all()[i].json, 'clientes', true);
    const x = (datos || []).map(ficha).find((c) => c.codigo === codigo);
    if (!x) { faltan.push(codigo); return; }
    const ta = leerApi($('API tabla actual').all()[i].json, 'tablas').datos;
    const actual = ta?.codigoTabla !== undefined ? String(ta.codigoTabla) : TIPO_TABLA.base === 'surtidos' ? '0' : '';
    nombrados.push({ ...x, tabla_actual: actual ? `${actual}${ta?.descripcion ? ` ${sp(ta.descripcion)}` : actual === '0' ? ' (sin surtido)' : ''}` : 'no se sabe',
      codigo_actual: actual });
  });
  if (faltan.length) return fallo(`No encuentro ${faltan.length > 1 ? 'los clientes' : 'el cliente'} ${faltan.join(', ')}: no existe o está bloqueado.`);
  // Tiendas de las centrales: los clientes cuya cadena es exactamente la de la central (sin ella ni los ya nombrados).
  const centrales = nombrados.filter((x) => x.cadena && x.cadena === x.nombre);
  const tiendasDe = {};
  if ($('API tiendas').isExecuted) {
    $('API tiendas').all().forEach((it, i) => {
      const cadena = $('Centrales').all()[i].json.dato;
      const { datos } = leerApi(it.json, 'clientes', true);
      tiendasDe[cadena] = (datos || []).map(ficha).filter((c) => c.cadena === cadena && c.nombre !== cadena
        && !nombrados.some((n) => n.codigo === c.codigo));
    });
  }
  const conTiendas = centrales.filter((c) => (tiendasDe[c.cadena] || []).length);
  if (conTiendas.length && !['si', 'no'].includes(t(e.tiendas))) {
    return [{ json: { tipo: 'pregunta', mensaje: conTiendas.map((c) => `${c.nombre} (${c.codigo}) es la central de su cadena, con `
      + `${tiendasDe[c.cadena].length} tiendas (p. ej. ${tiendasDe[c.cadena].slice(0, 3).map((x) => `${x.nombre}, ${x.poblacion}`).join('; ')}).`).join(' ')
      + ' ¿Asigno la tabla también a sus tiendas, en el mismo cambio?', opciones: ['si', 'no'] } }];
  }
  const tiendas = t(e.tiendas) === 'si' ? [...new Map(conTiendas.flatMap((c) => tiendasDe[c.cadena]).map((x) => [x.codigo, x])).values()] : [];
  // En surtidos se sabe la tabla de las tiendas (codigoTablaSurtido): las que ya la tienen no se cambian.
  const yaLaTienen = (x) => TIPO_TABLA.base === 'surtidos' && String(Number(x.surtido || 0)) === String(p.codigo_tabla);
  const cambian = [...nombrados.filter((x) => x.codigo_actual !== String(p.codigo_tabla)), ...tiendas.filter((x) => !yaLaTienen(x))];
  const sinCambio = [...nombrados.filter((x) => x.codigo_actual === String(p.codigo_tabla)), ...tiendas.filter(yaLaTienen)];
  if (!cambian.length) {
    return [{ json: { tipo: 'sin_cambios', mensaje: `${sinCambio.length > 1 ? 'Todos ya tienen' : 'Ya tiene'} la tabla ${destino.codigo}: no hay nada que cambiar.` } }];
  }
  const codigos = cambian.map((x) => x.codigo).sort();
  const codigo = hash({ asignar: TIPO_TABLA.base, tabla: p.codigo_tabla, codigos });
  const resumen = {
    operacion: p.codigo_tabla === 0 ? 'quitar surtido' : 'asignar tabla',
    que: NOMBRE_TABLA[TIPO_TABLA.base],
    tabla: destino,
    clientes: nombrados.map((x) => ({ codigo: x.codigo, nombre: x.nombre, poblacion: x.poblacion, tabla_actual: x.tabla_actual,
      ...(x.codigo_actual === String(p.codigo_tabla) ? { ya_la_tiene: true } : {}) })),
    ...(tiendas.length ? { tiendas: { total: tiendas.length, ejemplos: tiendas.slice(0, 5).map((x) => `${x.nombre} (${x.codigo}, ${x.poblacion})`),
      ...(TIPO_TABLA.base === 'surtidos' ? { ya_la_tienen: tiendas.filter(yaLaTienen).length } : {}) } } : {}),
    total_cambios: cambian.length,
  };
  if (t(e.confirmacion) && t(e.confirmacion) === codigo) {
    return [{ json: { ejecutar: true, base: TIPO_TABLA.base, codigo_tabla: p.codigo_tabla, codigos, resumen,
      anteriores: Object.fromEntries(nombrados.map((x) => [x.codigo, x.codigo_actual])) } }];
  }
  return vistaPrevia(resumen, codigo);
}

if (MODO === 'items') {
  const plan = $('Plan asignación').first().json;
  return plan.codigos.map((codigoCliente) => ({ json: { base: plan.base,
    body: { subEmpresa: 'AYC', codigoTabla: plan.codigo_tabla, codigoCliente } } }));
}

if (MODO === 'resultado') {
  const plan = $('Plan asignación').first().json;
  const peticiones = $('Items asignar').all();
  return $input.all().map((it, i) => {
    const body = peticiones[i].json.body;
    const r = leerPost(it.json);
    const ok = !r.error && r.datos?.codigoCliente !== undefined;
    const anterior = ok ? String(r.datos.codigoTablaAnterior ?? '') : String(plan.anteriores[body.codigoCliente] ?? '');
    return { json: {
      cliente: body.codigoCliente, ok, anterior, error: ok ? '' : r.error || 'Respuesta inesperada de la API.',
      fila: fila({ codigo_tabla: body.codigoTabla, codigo_cliente: body.codigoCliente, producto: plan.resumen.operacion,
        operacion: plan.resumen.operacion, valor_anterior: anterior, valor_nuevo: String(body.codigoTabla),
        resultado: ok ? 'ok' : 'error', mensaje: ok ? `tabla ${anterior} → ${body.codigoTabla}` : r.error || 'Respuesta inesperada de la API.',
        peticion: JSON.stringify(body) }),
    } };
  });
}

if (MODO === 'respuesta') {
  const reg = $input.all();
  const registro = reg.some((x) => x.json.error) ? 'No se ha podido apuntar (todo o parte) en el registro de cambios.' : 'Apuntado en el registro de cambios.';
  if ($('Resultado crear').isExecuted) return [{ json: { ...$('Resultado crear').first().json.respuesta, registro } }];
  const plan = $('Plan asignación').first().json;
  const res = $('Resultado asignación').all().map((x) => x.json);
  const fallidos = res.filter((x) => !x.ok);
  return [{ json: {
    tipo: 'resultado',
    operacion: plan.resumen.operacion,
    guardado: !fallidos.length,
    que: plan.resumen.que,
    tabla: plan.resumen.tabla,
    asignados: res.length - fallidos.length,
    clientes: res.slice(0, 20).map((x) => ({ codigo: x.cliente, tabla_anterior: x.anterior, ok: x.ok, ...(x.ok ? {} : { error: x.error }) })),
    ...(fallidos.length ? { fallidos: fallidos.length } : {}),
    registro,
  } }];
}

return fallo(`Modo desconocido: ${MODO}`);
