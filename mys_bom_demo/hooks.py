"""Datos de ejemplo de mys_bom.

Se crean por código (no XML) para usar los atributos de largo y ancho que tenga la
compañía en Ajustes > Fabricación > Rejillas. Cada registro queda con su xmlid
mys_bom_demo.*, así que al desinstalar el módulo se borra.
"""
from odoo import Command

LARGOS = ['300', '400', '500', '600', '800']
ANCHOS = ['100', '150', '200']

MATERIAS_PRIMAS = [
    # xmlid, nombre, referencia, unidad (m / ud), coste
    ('mp_perfil_25', 'Perfil marco aluminio 25 mm blanco', 'MP-PER25', 'm', 3.20),
    ('mp_perfil_slim', 'Perfil marco slim 15 mm blanco', 'MP-PER15', 'm', 2.60),
    ('mp_guia_20', 'Guía plástica lamas paso 20 mm', 'MP-GUI20', 'm', 0.90),
    ('mp_guia_40', 'Guía plástica lamas paso 40 mm', 'MP-GUI40', 'm', 0.95),
    ('mp_lama_20', 'Lama aluminio 20 mm blanca', 'MP-LAM20', 'm', 1.10),
    ('mp_lama_40', 'Lama ancha aluminio 40 mm blanca', 'MP-LAM40', 'm', 1.80),
    ('mp_angulo', 'Ángulo de fijación (escuadra)', 'MP-ANG', 'ud', 0.15),
    ('mp_pestillo', 'Pestillo de fijación', 'MP-PEST', 'ud', 0.25),
    ('mp_clip', 'Clip de fijación', 'MP-CLIP', 'ud', 0.12),
    ('mp_tornillo', 'Tornillo con taco', 'MP-TORN', 'ud', 0.08),
]

REJILLAS = [
    {
        'xmlid': 'rejilla_estandar',
        'name': 'Rejilla estándar doble deflexión',
        'default_code': 'REJ-STD',
        'list_price': 45.0,
        'tipo_rejilla': 'estandar',
        'componentes': {
            'mys_perfil_h_id': 'mp_perfil_25', 'mys_perfil_v_id': 'mp_perfil_25',
            'mys_guia_h_id': 'mp_guia_20', 'mys_guia_v_id': 'mp_guia_20',
            'mys_lama_h_id': 'mp_lama_20', 'mys_lama_v_id': 'mp_lama_20',
            'mys_angulo_id': 'mp_angulo',
        },
        'mys_guia_h_espaciado': 20, 'mys_guia_v_espaciado': 20,
        'mys_fijacion_tipo': 'pestillo',
        'fijaciones': [('mp_pestillo', 'escalonada')],
    },
    {
        'xmlid': 'rejilla_slim',
        'name': 'Rejilla estándar slim simple deflexión',
        'default_code': 'REJ-SLIM',
        'list_price': 38.0,
        'tipo_rejilla': 'estandar_slim',
        'componentes': {
            'mys_perfil_h_id': 'mp_perfil_slim', 'mys_perfil_v_id': 'mp_perfil_slim',
            'mys_guia_h_id': 'mp_guia_20', 'mys_lama_h_id': 'mp_lama_20',
            'mys_angulo_id': 'mp_angulo',
        },
        'mys_guia_h_espaciado': 20,
        'mys_fijacion_tipo': 'click',
        'fijaciones': [('mp_clip', 'escalonada')],
    },
    {
        'xmlid': 'rejilla_lama_ancha',
        'name': 'Rejilla lama ancha',
        'default_code': 'REJ-LAN',
        'list_price': 52.0,
        'tipo_rejilla': 'lama_ancha',
        'componentes': {
            'mys_perfil_h_id': 'mp_perfil_25', 'mys_perfil_v_id': 'mp_perfil_25',
            'mys_guia_h_id': 'mp_guia_40', 'mys_lama_h_id': 'mp_lama_40',
            'mys_angulo_id': 'mp_angulo',
        },
        'mys_guia_h_espaciado': 40,
        'mys_fijacion_tipo': 'taladro',
        'fijaciones': [('mp_tornillo', 'fija')],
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


def post_init_hook(env):
    if env['res.lang']._get_data(code='es_ES'):
        env = env(context=dict(env.context, lang='es_ES'))
    IMD = env['ir.model.data']
    xmlids = []

    def registrar(nombre, record):
        xmlids.append({'xml_id': f'mys_bom_demo.{nombre}', 'record': record, 'noupdate': True})
        return record

    def valores(attribute, nombres, prefijo):
        res = env['product.attribute.value']
        for nombre in nombres:
            valor = attribute.value_ids.filtered(lambda v: v.name == nombre)
            if not valor:
                valor = registrar(f'{prefijo}_{nombre}', env['product.attribute.value'].create(
                    {'attribute_id': attribute.id, 'name': nombre}))
            res |= valor
        return res

    company = env.company
    largo, ancho = company.mys_largo_attribute_id, company.mys_ancho_attribute_id
    largos = valores(largo, LARGOS, 'largo')
    anchos = valores(ancho, ANCHOS, 'ancho')

    metro = env.ref('uom.product_uom_meter')
    unidad = env.ref('uom.product_uom_unit')
    # Solo si la ruta se puede elegir en el producto (depende de la configuración del almacén).
    compra = env.ref('purchase_stock.route_warehouse0_buy', raise_if_not_found=False)
    compra = compra and compra.filtered('product_selectable')
    fabricar = env.ref('mrp.route_warehouse0_manufacture', raise_if_not_found=False)
    fabricar = fabricar and fabricar.filtered('product_selectable')

    mp = {}
    for xmlid, nombre, ref, uom, coste in MATERIAS_PRIMAS:
        tmpl = env['product.template'].create({
            'name': nombre,
            'default_code': ref,
            'type': 'consu',
            'is_storable': True,
            'uom_id': (metro if uom == 'm' else unidad).id,
            'standard_price': coste,
            'sale_ok': False,
            'purchase_ok': True,
            'route_ids': [Command.set(compra.ids)] if compra else [],
        })
        registrar(xmlid, tmpl)
        mp[xmlid] = tmpl.product_variant_id

    for datos in REJILLAS:
        vals = {
            'name': datos['name'],
            'default_code': datos['default_code'],
            'type': 'consu',
            'is_storable': True,
            'list_price': datos['list_price'],
            'tipo_rejilla': datos['tipo_rejilla'],
            'route_ids': [Command.set(fabricar.ids)] if fabricar else [],
            'attribute_line_ids': [
                Command.create({'attribute_id': largo.id, 'value_ids': [Command.set(largos.ids)]}),
                Command.create({'attribute_id': ancho.id, 'value_ids': [Command.set(anchos.ids)]}),
            ],
        }
        vals.update({campo: mp[ref].id for campo, ref in datos.get('componentes', {}).items()})
        for campo in ('mys_guia_h_espaciado', 'mys_guia_v_espaciado', 'mys_fijacion_tipo'):
            if campo in datos:
                vals[campo] = datos[campo]
        vals['mys_fijacion_ids'] = [
            Command.create({'product_id': mp[ref].id, 'distribucion': dist})
            for ref, dist in datos.get('fijaciones', [])
        ]
        tmpl = registrar(datos['xmlid'], env['product.template'].create(vals))
        if datos.get('componentes'):
            tmpl.action_mys_update_bom()
            for bom in env['mrp.bom'].search([('product_tmpl_id', '=', tmpl.id), ('mys_auto', '=', True)]):
                registrar(f"bom_{datos['xmlid']}_{bom.product_id.id}", bom)

    IMD._update_xmlids(xmlids)
