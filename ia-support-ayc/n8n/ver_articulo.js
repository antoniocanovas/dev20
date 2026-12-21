// Código del nodo "Ver artículo" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo copia en el JSON, precedido
// de comun.js). Al consultar una tabla filtrando por un artículo, decide si hay que buscarlo en las demás tablas
// (nodo API artículo: listarProductos de precios especiales sin tabla) para saber su grupo, prefamilia, marca y familia. Solo hace falta
// si el artículo no tiene línea propia en la tabla y la tabla tiene líneas de marca, de grupo o generales.
// Devuelve { buscar, base, codigo }: con un código numérico se busca solo ese artículo; con palabras, todas las
// líneas (3,5 MB, unos 3 s), y Normalizar condiciones / Normalizar surtido filtran por las palabras.
// Se busca siempre en precios especiales: la marca y el grupo son del artículo, y es la que más líneas tiene (9141 el
// 18/11/2026; el 14403, p. ej., no tiene ninguna línea de descuentos). Surtidos no sirve: exige tabla.
const e = $('Entrada').first().json;
const tipo = TIPOS[e.accion];
const b = t(e.articulo);
const no = [{ json: { buscar: false } }];
if (!b || !tipo) return no;

const { datos: lista, error } = leerApi($input.first().json, tipo.que, true);
if (error) return no;
const { palabras, aciertos } = buscador(b);
const porCodigo = /^\d+$/.test(b);
const conArticulo = lista.filter((p) => /^\d+$/.test(t(p.codigoArticulo)));
const esta = conArticulo.some((p) => (porCodigo ? sinCeros(p.codigoArticulo) === sinCeros(b)
  : aciertos(`${t(p.codigoArticulo)} ${sp(p.descripcion)} ${sp(p.descripcionMarca)} ${sp(p.descripcionGrupo)}`) === palabras.length));
// Líneas que pueden incluir el artículo: de agrupación (grupo, prefamilia, marca o familia; en surtidos, sin las marcas
// especiales "avisos", que llevan un código no numérico en codigoArticulo); en precios y descuentos, también las generales.
const otras = lista.filter((p) => !t(p.codigoArticulo)
  && (t(p.codigoMarca) || t(p.codigoGrupo) || t(p.codigoPreFamilia) || t(p.codigoFamilia) || tipo.campo));
if (esta || !otras.length) return no;
return [{ json: { buscar: true, base: 'preciosEspeciales', codigo: porCodigo ? b : '' } }];
