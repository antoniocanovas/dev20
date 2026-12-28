// Código del nodo "Ver artículo" del flujo chat-ia-clientes-ayc.json (build_workflow.py lo copia en el JSON, precedido
// de comun.js). Al consultar una tabla filtrando por un artículo, decide si hay que buscar su grupo, prefamilia, marca y
// familia (nodo API artículo). Solo hace falta si el artículo no tiene línea propia en la tabla y la tabla tiene líneas
// de agrupación o generales. Devuelve { buscar, base, codigo }:
// - con un código numérico, API artículo llama a articulos/listar?codigoArticulo= (23/12/2026): las agrupaciones del
//   ERP aunque el artículo no tenga ninguna línea (antes, sus líneas en todas las tablas de precios especiales);
// - con palabras, articulos/buscar?dato= con la palabra más larga (28/12/2026; antes, todas las líneas de precios
//   especiales, 3,5 MB): la API busca el texto tal cual, en orden ("poker vainilla" no da nada), así que se le pide una
//   palabra y Normalizar condiciones / Normalizar surtido filtran por todas. No devuelve los bloqueados.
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
if (porCodigo) return [{ json: { buscar: true, codigo: b } }];
const larga = palabras.reduce((m, w) => (w.length > m.length ? w : m), '');
return larga ? [{ json: { buscar: true, codigo: '', dato: larga } }] : no;
