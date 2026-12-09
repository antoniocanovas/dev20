"""Datos de ejemplo de mys_bom.

Se crean por código (no XML) para usar los atributos de largo, ancho, color y fijación que tenga
la compañía en Ajustes > Fabricación > Rejillas. Cada registro queda con su xmlid mys_bom_demo.*,
así que al desinstalar el módulo se borra.
"""
from odoo import Command

LARGOS = ['300', '400', '500', '600', '800']
ANCHOS = ['100', '150', '200']

MATERIAS_PRIMAS = [
    # xmlid, nombre, referencia, unidad (m / ud), coste
    ('mp_perfil_25', 'Perfil marco aluminio 25 mm blanco', 'MP-PER25', 'm', 3.20),
    ('mp_perfil_25_negro', 'Perfil marco aluminio 25 mm negro', 'MP-PER25N', 'm', 3.60),
    ('mp_perfil_slim', 'Perfil marco slim 15 mm blanco', 'MP-PER15', 'm', 2.60),
    ('mp_guia_20', 'Guía plástica lamas paso 20 mm', 'MP-GUI20', 'm', 0.90),
    ('mp_guia_40', 'Guía plástica lamas paso 40 mm', 'MP-GUI40', 'm', 0.95),
    ('mp_lama_20', 'Lama aluminio 20 mm blanca', 'MP-LAM20', 'm', 1.10),
    ('mp_lama_20_negra', 'Lama aluminio 20 mm negra', 'MP-LAM20N', 'm', 1.30),
    ('mp_lama_40', 'Lama ancha aluminio 40 mm blanca', 'MP-LAM40', 'm', 1.80),
    ('mp_angulo', 'Ángulo de fijación (escuadra)', 'MP-ANG', 'ud', 0.15),
    ('mp_pestillo', 'Pestillo de fijación', 'MP-PEST', 'ud', 0.25),
    ('mp_pestillo_negro', 'Pestillo de fijación negro', 'MP-PESTN', 'ud', 0.30),
    ('mp_clip', 'Clip de fijación', 'MP-CLIP', 'ud', 0.12),
    ('mp_tornillo', 'Tornillo con taco', 'MP-TORN', 'ud', 0.08),
]

# Componentes: (tipo, materia prima, color, fijación); color/fijación None = para el resto.
# Fijaciones: (materia prima, distribución, fijación, color).
REJILLAS = [
    {
        'xmlid': 'rejilla_estandar',
        'name': 'Rejilla estándar doble deflexión',
        'default_code': 'REJ-STD',
        'list_price': 45.0,
        'tipo_rejilla': 'estandar',
        'mys_guia_h_espaciado': 20, 'mys_guia_v_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia_h', 'mp_guia_20', None, None), ('guia_v', 'mp_guia_20', None, None),
            ('lama_h', 'mp_lama_20', None, None), ('lama_v', 'mp_lama_20', None, None),
            ('angulo', 'mp_angulo', None, None),
        ],
        'fijaciones': [('mp_pestillo', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_slim',
        'name': 'Rejilla estándar slim simple deflexión',
        'default_code': 'REJ-SLIM',
        'list_price': 38.0,
        'tipo_rejilla': 'estandar_slim',
        'mys_guia_h_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_slim', None, None),
            ('guia_h', 'mp_guia_20', None, None), ('lama_h', 'mp_lama_20', None, None),
            ('angulo', 'mp_angulo', None, None),
        ],
        'fijaciones': [('mp_clip', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_lama_ancha',
        'name': 'Rejilla lama ancha',
        'default_code': 'REJ-LAN',
        'list_price': 52.0,
        'tipo_rejilla': 'lama_ancha',
        'mys_guia_h_espaciado': 40,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia_h', 'mp_guia_40', None, None), ('lama_h', 'mp_lama_40', None, None),
            ('angulo', 'mp_angulo', None, None),
        ],
        'fijaciones': [('mp_tornillo', 'fija', None, None)],
    },
    {
        # Variantes de color y fijación: 3 largos x 2 anchos x 2 colores x 2 fijaciones = 24.
        'xmlid': 'rejilla_colores',
        'name': 'Rejilla estándar en colores',
        'default_code': 'REJ-COL',
        'list_price': 49.0,
        'tipo_rejilla': 'estandar',
        'largos': ['300', '500', '800'],
        'anchos': ['100', '200'],
        'colores': ['Blanco', 'Negro'],
        'tipos_fijacion': ['Pestillo', 'Tornillo'],
        'mys_guia_h_espaciado': 20,
        'componentes': [
            # Perfil blanco sin color: para todos los colores salvo el negro, que tiene el suyo.
            ('perfil', 'mp_perfil_25', None, None), ('perfil', 'mp_perfil_25_negro', 'Negro', None),
            # Guía sin color: la misma para todas.
            ('guia_h', 'mp_guia_20', None, None),
            # Lamas: una por color, sin comodín.
            ('lama_h', 'mp_lama_20', 'Blanco', None), ('lama_h', 'mp_lama_20_negra', 'Negro', None),
            ('angulo', 'mp_angulo', None, None),
        ],
        'fijaciones': [
            ('mp_pestillo', 'escalonada', 'Pestillo', None),
            ('mp_pestillo_negro', 'escalonada', 'Pestillo', 'Negro'),   # sustituye al general en las negras
            ('mp_tornillo', 'fija', 'Tornillo', None),
        ],
    },
    {
        # Sin componentes: para probar la pestaña desde cero.
        'xmlid': 'compuerta',
        'name': 'Compuerta de regulación',
        'default_code': 'REJ-CMP',
        'list_price': 60.0,
        'tipo_rejilla': 'compuertas',
    },
]


class _Demo:
    """Utilidades comunes: registrar xmlids, valores de atributo y rutas."""

    def __init__(self, env):
        if env['res.lang']._get_data(code='es_ES'):
            env = env(context=dict(env.context, lang='es_ES'))
        self.env = env
        self.xmlids = []
        self.metro = env.ref('uom.product_uom_meter')
        self.unidad = env.ref('uom.product_uom_unit')
        # Solo si la ruta se puede elegir en el producto (depende de la configuración del almacén).
        compra = env.ref('purchase_stock.route_warehouse0_buy', raise_if_not_found=False)
        self.compra = compra and compra.filtered('product_selectable')
        fabricar = env.ref('mrp.route_warehouse0_manufacture', raise_if_not_found=False)
        self.fabricar = fabricar and fabricar.filtered('product_selectable')

    def registrar(self, nombre, record):
        self.xmlids.append({'xml_id': f'mys_bom_demo.{nombre}', 'record': record, 'noupdate': True})
        return record

    def valores(self, attribute, nombres, prefijo):
        res = self.env['product.attribute.value']
        for nombre in nombres:
            valor = attribute.value_ids.filtered(lambda v: v.name == nombre)
            if not valor:
                valor = self.registrar(f'{prefijo}_{nombre.lower()}', self.env['product.attribute.value'].create(
                    {'attribute_id': attribute.id, 'name': nombre}))
            res |= valor
        return res

    def atributo(self, campo, nombre, prefijo):
        """Atributo de la compañía (Ajustes > Fabricación > Rejillas); si no hay, se busca o crea y se asigna."""
        company = self.env.company
        attr = company[campo] or self.env['product.attribute'].search([('name', '=ilike', nombre)], limit=1)
        if not attr:
            attr = self.registrar(f'atributo_{prefijo}', self.env['product.attribute'].create(
                {'name': nombre, 'display_type': 'select', 'create_variant': 'always'}))
        if not company[campo]:
            company[campo] = attr
        return attr

    def materia_prima(self, nombre, ref, uom, coste, **extra):
        return self.env['product.template'].create({
            'name': nombre,
            'default_code': ref,
            'type': 'consu',
            'is_storable': True,
            'uom_id': (self.metro if uom == 'm' else self.unidad).id,
            'standard_price': coste,
            'sale_ok': False,
            'purchase_ok': True,
            'route_ids': [Command.set(self.compra.ids)] if self.compra else [],
            **extra,
        })

    def rejilla(self, xmlid, vals):
        vals = dict(vals, type='consu', is_storable=True,
                    route_ids=[Command.set(self.fabricar.ids)] if self.fabricar else [])
        tmpl = self.registrar(xmlid, self.env['product.template'].create(vals))
        if not (tmpl.mys_componente_ids or tmpl.mys_fijacion_ids):
            return tmpl
        tmpl.action_mys_update_bom()
        for bom in self.env['mrp.bom'].search([('product_tmpl_id', '=', tmpl.id), ('mys_auto', '=', True)]):
            self.registrar(f"bom_{xmlid}_{bom.product_id.id}", bom)
        return tmpl

    def guardar(self):
        self.env['ir.model.data']._update_xmlids(self.xmlids)
        self.xmlids = []


def post_init_hook(env):
    demo = _Demo(env)
    company = demo.env.company
    largo, ancho = company.mys_largo_attribute_id, company.mys_ancho_attribute_id
    color = demo.atributo('mys_color_attribute_id', 'Color', 'color')
    fijacion = demo.atributo('mys_fijacion_attribute_id', 'Fijación', 'fijacion')

    mp = {}
    for xmlid, nombre, ref, uom, coste in MATERIAS_PRIMAS:
        mp[xmlid] = demo.registrar(xmlid, demo.materia_prima(nombre, ref, uom, coste)).product_variant_id

    def valor(attribute, nombre, prefijo):
        return demo.valores(attribute, [nombre], prefijo).id if nombre else False

    for datos in REJILLAS:
        atributos = [
            (largo, demo.valores(largo, datos.get('largos', LARGOS), 'largo')),
            (ancho, demo.valores(ancho, datos.get('anchos', ANCHOS), 'ancho')),
        ]
        if datos.get('colores'):
            atributos.append((color, demo.valores(color, datos['colores'], 'color')))
        if datos.get('tipos_fijacion'):
            atributos.append((fijacion, demo.valores(fijacion, datos['tipos_fijacion'], 'fijacion')))
        vals = {
            campo: datos[campo]
            for campo in ('name', 'default_code', 'list_price', 'tipo_rejilla',
                          'mys_guia_h_espaciado', 'mys_guia_v_espaciado')
            if campo in datos
        }
        vals['attribute_line_ids'] = [
            Command.create({'attribute_id': attr.id, 'value_ids': [Command.set(valores.ids)]})
            for attr, valores in atributos
        ]
        vals['mys_componente_ids'] = [
            Command.create({'tipo': tipo, 'product_id': mp[ref].id,
                            'color_value_id': valor(color, c, 'color'),
                            'fijacion_value_id': valor(fijacion, f, 'fijacion')})
            for tipo, ref, c, f in datos.get('componentes', [])
        ]
        vals['mys_fijacion_ids'] = [
            Command.create({'product_id': mp[ref].id, 'distribucion': dist,
                            'fijacion_value_id': valor(fijacion, f, 'fijacion'),
                            'color_value_id': valor(color, c, 'color')})
            for ref, dist, f, c in datos.get('fijaciones', [])
        ]
        demo.rejilla(datos['xmlid'], vals)
    demo.guardar()
