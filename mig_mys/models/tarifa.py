import base64
import re

from odoo import _, api, models
from odoo.exceptions import AccessError
from odoo.tools.binary import BinaryBytes

# letra de la tarifa -> (comienzos de nombre aceptados, nombre si hay que crear el valor)
COLOR = {'A': (('anodiz', 'anoniz'), 'Anodizado'), 'B': (('blanc',), 'Blanco'),
         'G': (('gris',), 'Gris'), 'N': (('negr',), 'Negro'), 'PT': (('plata',), 'Plata')}
FIJACION = {'C': (('clip',), 'Clip'), 'P': (('pestill',), 'Pestillo'), 'T': (('tornill',), 'Tornillos'),
            'G': (('garra',), 'Garras')}
FLOTANTES = {'standard_price', 'mig_precio_neto_especial', 'mig_peso_plastico_embalaje'}
BOOLEANOS = {'mig_migrado', 'mig_articulo_web'}


class MigMysTarifa(models.AbstractModel):
    """Carga de las rejillas de la Tarifa MYSAIR (tarifa_rejillas.json de preparar_tarifa_mysair.py).

    Se llama un producto cada vez, por RPC desde el navegador (importar_tarifa_mysair_navegador.js)
    o desde odoo shell (cargar_tarifa_odoo_shell.py). Relanzable: el producto se busca por su id externo
    mysair_import.tmpl_<modelo>, se añaden los valores de atributo que falten y se reescriben las variantes.
    """
    _name = 'mig_mys.tarifa'
    _description = 'Carga de la Tarifa MYSAIR'

    def _comprobar_permiso(self):
        if not self.env.is_superuser() and not self.env.user.has_group('base.group_system'):
            raise AccessError(_("Solo un administrador puede cargar la tarifa."))

    @api.model
    def cargar_categorias(self, filas):
        """filas: las de 1_categorias.csv con su cabecera (id, name, parent_id/id)."""
        self._comprobar_permiso()
        res = self.env['product.category'].load(filas[0], filas[1:])
        errores = [m['message'] for m in res['messages'] if m.get('type') == 'error']
        if errores:
            raise ValueError('\n'.join(errores))
        return len(filas) - 1

    # --- atributos ---
    def _atributo(self, nombre, campo_compania=None):
        company = self.env.company
        if campo_compania and campo_compania in company._fields and company[campo_compania]:
            return company[campo_compania]
        attr = self.env['product.attribute'].search([('name', '=ilike', nombre)], limit=1)
        return attr or self.env['product.attribute'].create({'name': nombre, 'create_variant': 'always'})

    def _atributos(self):
        return {
            'largo': self._atributo('Largo', 'mys_largo_attribute_id'),
            'alto': self._atributo('Alto', 'mys_ancho_attribute_id'),
            'color': self._atributo('Color'),
            'fijacion': self._atributo('Fijación'),
        }

    def _valor(self, attr, clave, letras=None, cache=None):
        k = (attr.id, str(clave))
        if cache is not None and k in cache:
            return cache[k]
        if letras:
            empieza, nombre = letras[clave]
            val = attr.value_ids.filtered(lambda v: v.name.strip().lower().startswith(empieza))[:1]
        else:
            nombre = str(clave)
            val = attr.value_ids.filtered(lambda v: v.name.strip() == nombre)[:1]
        if not val:
            val = self.env['product.attribute.value'].create({'attribute_id': attr.id, 'name': nombre})
        elif letras and val.name.strip() != nombre and val.name.strip().lower().startswith('anoniz'):
            for lang in ('en_US', 'es_ES'):  # «Anonizado» estaba mal escrito: se corrige (02/12/2026)
                val.with_context(lang=lang).name = nombre
        if cache is not None:
            cache[k] = val
        return val

    @staticmethod
    def _datos_variante(v):
        vals = {'active': v['activa'], 'mig_migrado': True}
        if v.get('list_price'):
            vals['pvp_variante'] = float(v['list_price'])
        if v.get('default_code'):
            vals['default_code'] = v['default_code']
        for k, x in v.items():
            if not (k.startswith('mig_') or k == 'standard_price'):
                continue
            if k in FLOTANTES:
                vals[k] = float(x) if x else 0.0
            elif k == 'mig_garantia':
                vals[k] = int(x) if x else 0
            elif k in BOOLEANOS:
                vals[k] = x == '1'
            else:
                vals[k] = x or False
        return vals

    @api.model
    def cargar_producto(self, p, imagenes):
        """p: un producto de tarifa_rejillas.json. imagenes: {fichero: contenido en base64} de su foto y medios.
        Devuelve un resumen (activas, archivadas, avisos)."""
        self._comprobar_permiso()
        env = self.with_context(tracking_disable=True, mail_create_nolog=True, mail_notrack=True,
                                active_test=False).env
        self = self.with_env(env)
        IMD = env['ir.model.data'].sudo()
        A = self._atributos()
        cache = {}

        def valor(campo, clave):
            letras = {'color': COLOR, 'fijacion': FIJACION}.get(campo)
            return self._valor(A[campo], clave, letras, cache)

        def imagen(nombre):
            return BinaryBytes(base64.b64decode(imagenes[nombre]))

        fijaciones = [f for f in p['fijaciones'] if f]
        lineas = [('largo', p['largos']), ('alto', p['altos']), ('color', p['colores'])]
        if fijaciones:
            lineas.append(('fijacion', fijaciones))
        xid = 'tmpl_' + p['nombre'].lower()
        tmpl = env.ref('mysair_import.' + xid, raise_if_not_found=False)
        precios = [float(v['list_price']) for v in p['variantes'] if v['activa'] and v.get('list_price')]
        categ = env.ref(p['categoria'], raise_if_not_found=False) if p.get('categoria') else False
        vals_t = {
            'name': p['nombre'], 'description_sale': p.get('descripcion') or False, 'type': 'consu',
            'is_storable': True, 'sale_ok': True, 'purchase_ok': True,
            'list_price': min(precios) if precios else 0.0,
            'categ_id': (categ or env.ref('product.product_category_goods')).id,
        }
        if 'description_ecommerce' in env['product.template']._fields:
            vals_t['description_ecommerce'] = p.get('description_ecommerce') or False
        if not tmpl:
            vals_t['attribute_line_ids'] = [
                (0, 0, {'attribute_id': A[c].id, 'value_ids': [(6, 0, [valor(c, x).id for x in xs])]})
                for c, xs in lineas]
            tmpl = env['product.template'].create(vals_t)
            IMD.create({'module': 'mysair_import', 'name': xid, 'model': 'product.template',
                        'res_id': tmpl.id, 'noupdate': True})
        else:
            tmpl.write(vals_t)
            for c, xs in lineas:
                ids = [valor(c, x).id for x in xs]
                linea = tmpl.attribute_line_ids.filtered(lambda l: l.attribute_id == A[c])
                if linea:
                    linea.write({'value_ids': [(4, i) for i in ids]})
                else:
                    tmpl.write({'attribute_line_ids': [(0, 0, {'attribute_id': A[c].id, 'value_ids': [(6, 0, ids)]})]})

        # Galería del comercio electrónico (se rehace). En Odoo 20 la imagen principal es la primera de la
        # galería (website_sale la copia al crearla): primero la foto de la rejilla y después los medios.
        if 'product_template_image_ids' in tmpl._fields:
            tmpl.product_template_image_ids.unlink()
            galeria = ([p['foto']] if p.get('foto') else []) + [m[0] for m in p.get('medios', [])]
            for i, nombre in enumerate(galeria, 1):
                env['product.image'].create({'name': f"{p['nombre']} {i}", 'image_1920': imagen(nombre),
                                             'product_tmpl_id': tmpl.id, 'sequence': i})
        if p.get('foto'):
            tmpl.with_context(from_extra_image=True).image_1920 = imagen(p['foto'])

        # Variantes, por combinación de valores
        por_comb = {frozenset(var.product_template_attribute_value_ids.product_attribute_value_id.ids): var
                    for var in tmpl.product_variant_ids}
        res = {'producto': p['nombre'], 'activas': 0, 'archivadas': 0, 'sin_variante': 0, 'otras_archivadas': 0}
        escritas = set()
        for v in p['variantes']:
            comb = {valor('largo', v['largo']).id, valor('alto', v['alto']).id, valor('color', v['color']).id}
            if v['fijacion']:
                comb.add(valor('fijacion', v['fijacion']).id)
            var = por_comb.get(frozenset(comb))
            if not var:
                res['sin_variante'] += 1
                continue
            var.write(self._datos_variante(v))
            escritas.add(var.id)
            res['activas' if v['activa'] else 'archivadas'] += 1
            if v.get('id'):  # id externo de 2_productos -> esta variante (la carga general no la duplica)
                modulo, nombre = v['id'].split('.', 1)
                if not IMD.search_count([('module', '=', modulo), ('name', '=', nombre)]):
                    IMD.create({'module': modulo, 'name': nombre, 'model': 'product.product',
                                'res_id': var.id, 'noupdate': True})
        # variantes de otras combinaciones (valores que ya tenía y no están en la tarifa): archivadas
        sobran = tmpl.product_variant_ids.filtered(lambda x: x.id not in escritas and x.active)
        sobran.write({'active': False})
        res['otras_archivadas'] = len(sobran)
        res['medios'] = len(p.get('medios', []))
        return res

    @api.model
    def cargar_producto_variantes(self, p, imagenes):
        """Producto con variantes de atributos cualesquiera (hojas 1-8 de la Tarifa MYSAIR: rejillas motorizadas
        MR/MZ, AIRKIT), de variantes.json de preparar_tarifa_hojas.py:
          p['atributos'] = [[clave, nombre del atributo, letras ('color'/'fijacion') o None, [valores]], …]
          p['variantes'] = [{'valores': {clave: valor}, 'activa', 'id', 'default_code', 'list_price', mig_*…}]
        Largo y Alto son los atributos de mys_bom (los de la compañía). Las combinaciones que no vienen se archivan.
        Relanzable: el producto se busca por mysair_import.tmpl_<nombre>."""
        self._comprobar_permiso()
        env = self.with_context(tracking_disable=True, mail_create_nolog=True, mail_notrack=True,
                                active_test=False).env
        self = self.with_env(env)
        IMD = env['ir.model.data'].sudo()
        cache = {}
        compania = {'largo': ('Largo', 'mys_largo_attribute_id'), 'alto': ('Alto', 'mys_ancho_attribute_id')}
        A, letras = {}, {}
        for clave, nombre, tipo, _valores in p['atributos']:
            A[clave] = self._atributo(*compania[clave]) if clave in compania else self._atributo(nombre)
            letras[clave] = {'color': COLOR, 'fijacion': FIJACION}.get(tipo)

        def valor(clave, x):
            return self._valor(A[clave], x, letras[clave], cache)

        xid = 'tmpl_' + re.sub(r'[^a-z0-9]+', '_', p['nombre'].lower()).strip('_')
        tmpl = env.ref('mysair_import.' + xid, raise_if_not_found=False)
        precios = [float(v['list_price']) for v in p['variantes'] if v['activa'] and v.get('list_price')]
        categ = env.ref(p['categoria'], raise_if_not_found=False) if p.get('categoria') else False
        vals_t = {
            'name': p['nombre'], 'description_sale': p.get('descripcion') or False, 'type': 'consu',
            'is_storable': True, 'sale_ok': True, 'purchase_ok': True,
            'list_price': min(precios) if precios else 0.0,
            'categ_id': (categ or env.ref('product.product_category_goods')).id,
        }
        if 'description_ecommerce' in env['product.template']._fields:
            vals_t['description_ecommerce'] = p.get('description_ecommerce') or False
        lineas = [(clave, [valor(clave, x).id for x in valores]) for clave, _n, _t, valores in p['atributos']]
        if not tmpl:
            vals_t['attribute_line_ids'] = [(0, 0, {'attribute_id': A[c].id, 'value_ids': [(6, 0, ids)]})
                                            for c, ids in lineas]
            tmpl = env['product.template'].create(vals_t)
            IMD.create({'module': 'mysair_import', 'name': xid, 'model': 'product.template',
                        'res_id': tmpl.id, 'noupdate': True})
        else:
            tmpl.write(vals_t)
            for c, ids in lineas:
                linea = tmpl.attribute_line_ids.filtered(lambda l: l.attribute_id == A[c])
                if linea:
                    linea.write({'value_ids': [(4, i) for i in ids]})
                else:
                    tmpl.write({'attribute_line_ids': [(0, 0, {'attribute_id': A[c].id, 'value_ids': [(6, 0, ids)]})]})

        galeria = ([p['foto']] if p.get('foto') else []) + [m[0] for m in p.get('medios', [])]
        if galeria and 'product_template_image_ids' in tmpl._fields:
            tmpl.product_template_image_ids.unlink()
            for i, nombre in enumerate(galeria, 1):
                env['product.image'].create({'name': f"{p['nombre']} {i}", 'sequence': i, 'product_tmpl_id': tmpl.id,
                                             'image_1920': BinaryBytes(base64.b64decode(imagenes[nombre]))})
        if p.get('foto'):
            tmpl.with_context(from_extra_image=True).image_1920 = BinaryBytes(base64.b64decode(imagenes[p['foto']]))

        por_comb = {frozenset(var.product_template_attribute_value_ids.product_attribute_value_id.ids): var
                    for var in tmpl.product_variant_ids}
        res = {'producto': p['nombre'], 'activas': 0, 'archivadas': 0, 'sin_variante': 0, 'otras_archivadas': 0}
        escritas = set()
        for v in p['variantes']:
            var = por_comb.get(frozenset(valor(c, x).id for c, x in v['valores'].items()))
            if not var:
                res['sin_variante'] += 1
                continue
            var.write(self._datos_variante(v))
            escritas.add(var.id)
            res['activas' if v['activa'] else 'archivadas'] += 1
            if v.get('id'):
                modulo, nombre = v['id'].split('.', 1)
                if not IMD.search_count([('module', '=', modulo), ('name', '=', nombre)]):
                    IMD.create({'module': modulo, 'name': nombre, 'model': 'product.product',
                                'res_id': var.id, 'noupdate': True})
        sobran = tmpl.product_variant_ids.filtered(lambda x: x.id not in escritas and x.active)
        sobran.write({'active': False})
        res['otras_archivadas'] = len(sobran)
        res['medios'] = len(p.get('medios', []))
        return res

    # --- tarifas de artículos (una fila = un producto, sin variantes) ---
    @api.model
    def _empaquetado(self, nombre, cantidad):
        """Unidad «Palet de 260» = 260 Unidades (se crea si no existe)."""
        unidad = self.env.ref('uom.product_uom_unit')
        uom = self.env['uom.uom'].search([('relative_uom_id', '=', unidad.id), ('relative_factor', '=', float(cantidad)),
                                          ('name', '=', nombre)], limit=1)
        return uom or self.env['uom.uom'].create({'name': nombre, 'relative_factor': float(cantidad),
                                                  'relative_uom_id': unidad.id})

    def _caja(self, nombre_producto, caja):
        """Caja propia del producto (amortiguadores): unidad «Caja de 50 (A-35C)» = 50 Unidades y, si está
        Inventario, su tipo de paquete «Caja A-35C» con las medidas (mm) y el peso de la caja llena (kg, en
        «Peso máx.»). Ids externos mysair_import.uom_caja_<producto> / ptype_caja_<producto>: relanzar actualiza."""
        env, IMD = self.env, self.env['ir.model.data'].sudo()
        slug = re.sub(r'[^a-z0-9]+', '_', nombre_producto.lower()).strip('_')

        def guardar(modelo, xid, vals):
            rec = env.ref('mysair_import.' + xid, raise_if_not_found=False)
            if rec:
                rec.write(vals)
                return rec
            rec = env[modelo].create(vals)
            IMD.create({'module': 'mysair_import', 'name': xid, 'model': modelo, 'res_id': rec.id, 'noupdate': True})
            return rec

        tipo_caja = caja.get('tipo') or 'Caja'
        vals_u = {'name': f"{tipo_caja} de {caja['cantidad']} ({nombre_producto})", 'relative_factor': float(caja['cantidad']),
                  'relative_uom_id': env.ref('uom.product_uom_unit').id}
        if 'package_type_id' in env['uom.uom']._fields:
            # medidas y peso solo si la tarifa los trae: así no se borra lo que se haya puesto a mano
            vals_t = {'name': f'{tipo_caja} {nombre_producto}'}
            if caja.get('medidas'):
                vals_t.update(zip(('packaging_length', 'width', 'height'), caja['medidas']))
            if caja.get('peso_kg'):
                vals_t['max_weight'] = caja['peso_kg']
            tipo = guardar('stock.package.type', 'ptype_caja_' + slug, vals_t)
            vals_u['package_type_id'] = tipo.id
        return guardar('uom.uom', 'uom_caja_' + slug, vals_u)

    @api.model
    def cargar_articulo(self, p, imagenes):
        """p: un producto de articulos.json (preparar_tarifa_articulos.py). imagenes: {fichero: base64}.
        Busca por su id externo (el de 2_productos, mysair_import.prod_<código>; o tmpl_<nombre> si no tiene
        código): relanzar actualiza. Devuelve un resumen."""
        self._comprobar_permiso()
        env = self.with_context(tracking_disable=True, mail_create_nolog=True, mail_notrack=True,
                                active_test=False).env
        self = self.with_env(env)
        IMD = env['ir.model.data'].sudo()

        def imagen(nombre):
            return BinaryBytes(base64.b64decode(imagenes[nombre]))

        xid_t = 'tmpl_' + re.sub(r'[^a-z0-9]+', '_', p['nombre'].lower()).strip('_')
        tmpl = env.ref('mysair_import.' + xid_t, raise_if_not_found=False)
        if not tmpl and p.get('id'):
            var = env.ref(p['id'], raise_if_not_found=False)
            tmpl = var.product_tmpl_id if var else tmpl
        if not tmpl and p.get('default_code'):
            # ya existe con esa referencia (p. ej. los B0xxx de la tarifa de seguridad): se actualiza, no se duplica
            var = env['product.product'].search([('default_code', '=', p['default_code'])])
            tmpl = var.product_tmpl_id if len(var) == 1 else tmpl
        if not tmpl and not p.get('default_code'):
            # sin código (BDT-109…): el que ya exista con ese nombre y sin referencia (tarifa de seguridad)
            ex = env['product.template'].search([('name', '=', p['nombre']), ('default_code', '=', False)])
            tmpl = ex if len(ex) == 1 else tmpl
        categ = env.ref(p['categoria'], raise_if_not_found=False) if p.get('categoria') else False
        vals_t = {
            'name': p['nombre'], 'type': 'consu', 'is_storable': True, 'sale_ok': True, 'purchase_ok': True,
            'list_price': p['list_price'] or 0.0,
            'description': p.get('description') or False,
        }
        if p.get('description_sale'):  # si no está en 2_productos se deja la que tenga
            vals_t['description_sale'] = p['description_sale']
        if p.get('weight'):  # amortiguadores: la tarifa no trae el peso de la unidad
            vals_t['weight'] = p['weight']
        if categ:
            vals_t['categ_id'] = categ.id
        if 'description_ecommerce' in env['product.template']._fields:
            vals_t['description_ecommerce'] = p.get('description_ecommerce') or False
        uoms = [self._empaquetado(n, c) for n, c in p.get('empaquetados', [])]
        if p.get('caja'):
            uoms.append(self._caja(p['nombre'], p['caja']))
        if not tmpl:
            if not categ:
                vals_t['categ_id'] = env.ref('product.product_category_goods').id
            tmpl = env['product.template'].create(vals_t)
        else:
            tmpl.write(vals_t)
        if not IMD.search_count([('module', '=', 'mysair_import'), ('name', '=', xid_t)]):
            IMD.create({'module': 'mysair_import', 'name': xid_t, 'model': 'product.template',
                        'res_id': tmpl.id, 'noupdate': True})
        if uoms:
            tmpl.uom_ids = [(4, u.id) for u in uoms]
        var = tmpl.product_variant_ids[:1]
        vals_v = self._datos_variante(dict(p.get('variante', {}), activa=True))
        vals_v['default_code'] = p.get('default_code') or False
        vals_v.pop('pvp_variante', None)
        var.write(vals_v)
        if p.get('id'):
            modulo, nombre = p['id'].split('.', 1)
            if not IMD.search_count([('module', '=', modulo), ('name', '=', nombre)]):
                IMD.create({'module': modulo, 'name': nombre, 'model': 'product.product', 'res_id': var.id,
                            'noupdate': True})
        # galería: primero la foto principal (Odoo 20 la toma de la primera), después los medios
        # sin fotos en la tarifa se deja lo que tenga (p. ej. la foto de la tarifa de seguridad)
        galeria = ([p['foto']] if p.get('foto') else []) + [m[0] for m in p.get('medios', [])]
        if galeria and 'product_template_image_ids' in tmpl._fields:
            tmpl.product_template_image_ids.unlink()
            for i, nombre in enumerate(galeria, 1):
                env['product.image'].create({'name': f"{p['nombre']} {i}", 'image_1920': imagen(nombre),
                                             'product_tmpl_id': tmpl.id, 'sequence': i})
        if p.get('foto'):
            tmpl.with_context(from_extra_image=True).image_1920 = imagen(p['foto'])
        return {'producto': p['nombre'], 'referencia': var.default_code, 'empaquetados': [u.name for u in uoms],
                'medios': len(p.get('medios', []))}

    @api.model
    def verificar(self):
        """Resumen de lo cargado: productos de la tarifa, variantes activas y archivadas, sin foto."""
        IMD = self.env['ir.model.data'].sudo()
        ids = IMD.search([('module', '=', 'mysair_import'), ('model', '=', 'product.template'),
                          ('name', '=like', 'tmpl_%')]).mapped('res_id')
        T = self.env['product.template'].with_context(active_test=False).browse(ids).exists()
        P = self.env['product.product'].with_context(active_test=False)
        con_variantes = T.filtered(lambda t: len(t.with_context(active_test=False).product_variant_ids) > 1)
        return {
            'productos': len(T),
            'con_variantes': len(con_variantes),
            'articulos': len(T - con_variantes),
            'con_empaquetados': len(T.filtered('uom_ids')),
            'variantes': P.search_count([('product_tmpl_id', 'in', T.ids)]),
            'activas': P.search_count([('product_tmpl_id', 'in', T.ids), ('active', '=', True)]),
            'sin_foto': T.filtered(lambda t: not t.image_1920).mapped('name'),
            'ejemplo': [{'ref': v.default_code, 'nombre': v.display_name, 'pvp': v.lst_price}
                        for v in P.search([('default_code', 'in', ['MA01300X150CB', 'MA01300X150PB', 'MA01X300X150CA'])])],
        }
