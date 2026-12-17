"""Datos de ejemplo de mys_bom.

Se crean por código (no XML) para usar los atributos de largo, ancho, color, fijación y vías que tenga
la compañía en Ajustes > Fabricación > Rejillas. Cada registro queda con su xmlid mys_bom_demo.*,
así que al desinstalar el módulo se borra.
"""
import re
import unicodedata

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
    ('mp_garra', 'Garra de fijación', 'MP-GARR', 'ud', 0.20),
    ('mp_tubo', 'Tubo rejilla lineal', 'MP-TUBO', 'm', 1.20),
    # Difusión lineal
    ('mp_perfil_intermedio', 'Perfil lineal intermedio difusión', 'MP-PINT', 'm', 2.10),
    ('mp_perfil_lateral', 'Perfil lateral', 'MP-PLAT', 'm', 2.40),
    ('mp_guia_difusion', 'Guía difusión lineal (pieza)', 'MP-GUID', 'ud', 0.10),
    ('mp_puente', 'Puente de montaje difusión', 'MP-PUEN', 'ud', 0.90),   # con variantes de vías
    # Compuerta regulación
    ('mp_lama_ajuste', 'Lama de ajuste compuerta', 'MP-LAJU', 'm', 1.90),
    ('mp_reg_palanca', 'Regulación compuerta palanca', 'MP-RPAL', 'ud', 3.50),
    ('mp_reg_tornillo', 'Regulación compuerta tornillo', 'MP-RTOR', 'ud', 2.80),
    ('mp_rueda_inicio', 'Rueda inicio compuerta', 'MP-RINI', 'ud', 0.40),
    ('mp_rueda_lama', 'Rueda compuerta lama grande', 'MP-RLAM', 'ud', 0.35),
    ('mp_tope_lama', 'Tope lama grande compuerta', 'MP-TLAM', 'ud', 0.20),
    ('mp_final_dcha', 'Final media rueda compuerta derecha', 'MP-FMRD', 'ud', 0.30),
    ('mp_final_izda', 'Final media rueda compuerta izquierda', 'MP-FMRI', 'ud', 0.30),
    ('mp_tope_fina', 'Tope final lama fina compuerta', 'MP-TLFI', 'ud', 0.15),
]
# Materias primas con variantes de vías (una por número de vías).
CON_VIAS = {'mp_puente'}
VIAS = ['1 vía', '2 vías', '3 vías']
REGULACIONES = ['Palanca', 'Tornillo']

# Componentes: (tipo, materia prima, color, cantidad fija en «Otros» y «Regulación»[, extra]); extra:
# {'via': ...} en el puente, {'regulacion': ...} en la regulación. Materia prima «rej:<xmlid>» = una rejilla de
# la demo (la compuerta integrada de las Q). Color None = para el resto. Nombres como los de mys: «_STD <tipo> ...».
# Fijaciones: (materia prima, distribución, fijación, color).
REJILLAS = [
    {
        'xmlid': 'rejilla_estandar',
        'name': '_STD Estándar doble',
        'default_code': 'REJ-STD',
        'list_price': 45.0,
        'tipo_rejilla': 'estandar_doble',
        'mys_guia_h_espaciado': 20, 'mys_guia_v_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia', 'mp_guia_20', None, None), ('lama', 'mp_lama_20', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_pestillo', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_slim',
        'name': '_STD Estándar H perfil slim',
        'default_code': 'REJ-SLIM',
        'list_price': 38.0,
        'tipo_rejilla': 'estandar_h',
        'mys_guia_h_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_slim', None, None),
            ('guia', 'mp_guia_20', None, None), ('lama', 'mp_lama_20', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_clip', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_lama_ancha',
        'name': '_STD Lineal V con marco lama ancha',
        'default_code': 'REJ-LAN',
        'list_price': 52.0,
        'tipo_rejilla': 'lineales_v',
        'mys_guia_v_espaciado': 40,
        'componentes': [
            # Lineal: sin guías; tubos en horizontal (2 x largo), uno cada 400 mm de lama, mínimo 2.
            ('perfil', 'mp_perfil_25', None, None),
            ('tubo', 'mp_tubo', None, None), ('lama', 'mp_lama_40', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_tornillo', 'fija', None, None)],
    },
    {
        # Variantes de color y fijación: 3 largos x 2 anchos x 2 colores x 2 fijaciones = 24.
        'xmlid': 'rejilla_colores',
        'name': '_STD Estándar H en colores',
        'default_code': 'REJ-COL',
        'list_price': 49.0,
        'tipo_rejilla': 'estandar_h',
        'largos': ['300', '500', '800'],
        'anchos': ['100', '200'],
        'colores': ['Blanco', 'Negro'],
        'tipos_fijacion': ['Pestillo', 'Tornillo'],
        'mys_guia_h_espaciado': 20,
        'componentes': [
            # Perfil blanco sin color: para todos los colores salvo el negro, que tiene el suyo.
            ('perfil', 'mp_perfil_25', None, None), ('perfil', 'mp_perfil_25_negro', 'Negro', None),
            # Guía sin color: la misma para todas.
            ('guia', 'mp_guia_20', None, None),
            # Lamas: una por color, sin comodín.
            ('lama', 'mp_lama_20', 'Blanco', None), ('lama', 'mp_lama_20_negra', 'Negro', None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [
            ('mp_pestillo', 'escalonada', 'Pestillo', None),
            ('mp_pestillo_negro', 'escalonada', 'Pestillo', 'Negro'),   # sustituye al general en las negras
            ('mp_tornillo', 'fija', 'Tornillo', None),
        ],
    },
    {
        # Estándar vertical: lamas de alto, una cada 25 mm a lo largo; guías arriba y abajo (2 x largo).
        # Hasta 1000 de largo para ver el salto de fijaciones (2 / 4 / 6 / 8).
        'xmlid': 'rejilla_vertical',
        'name': '_STD Estándar V',
        'default_code': 'REJ-STV',
        'list_price': 47.0,
        'tipo_rejilla': 'estandar_v',
        'largos': ['400', '600', '1000'],
        'anchos': ['200', '600', '800'],
        'mys_guia_v_espaciado': 25,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia', 'mp_guia_20', None, None), ('lama', 'mp_lama_20', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_tornillo', 'fija', None, None)],
    },
    {
        # Estándar doble: lamas horizontales y verticales con la misma guía y lama,
        # espaciado H 20 y V 25; fijación con garras.
        'xmlid': 'rejilla_doble',
        'name': '_STD Estándar doble con garras',
        'default_code': 'REJ-DBL',
        'list_price': 55.0,
        'tipo_rejilla': 'estandar_doble',
        'largos': ['500', '1000'],
        'anchos': ['200', '600', '800'],
        'mys_guia_h_espaciado': 20, 'mys_guia_v_espaciado': 25,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia', 'mp_guia_20', None, None), ('lama', 'mp_lama_20', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_garra', 'fija', None, None)],
    },
    {
        # Lineal horizontal con marco: sin guías; tubos en vertical (2 x alto), uno cada 400 mm de lama
        # y mínimo 2 (1200 -> 3 tubos).
        'xmlid': 'rejilla_lineal_h',
        'name': '_STD Lineal H con marco',
        'default_code': 'REJ-LINH',
        'list_price': 50.0,
        'tipo_rejilla': 'lineales_h',
        'largos': ['400', '800', '1200'],
        'mys_guia_h_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('tubo', 'mp_tubo', None, None), ('lama', 'mp_lama_20', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_clip', 'escalonada', None, None)],
    },
    {
        # Lineal sin marco: lo mismo que la lineal, pero sin perfil (ni sobremedida).
        'xmlid': 'rejilla_lineal_h_sin_marco',
        'name': '_STD Lineal H sin marco',
        'default_code': 'REJ-LSMH',
        'list_price': 42.0,
        'tipo_rejilla': 'lineal_sin_marco_h',
        'largos': ['400', '800', '1200'],
        'mys_guia_h_espaciado': 20,
        'componentes': [
            ('tubo', 'mp_tubo', None, None), ('lama', 'mp_lama_20', None, None),
        ],
        'fijaciones': [('mp_clip', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_lineal_v_sin_marco',
        'name': '_STD Lineal V sin marco',
        'default_code': 'REJ-LSMV',
        'list_price': 42.0,
        'tipo_rejilla': 'lineal_sin_marco_v',
        'largos': ['400', '800'],
        'anchos': ['400', '800', '1200'],
        'mys_guia_v_espaciado': 20,
        'componentes': [
            ('tubo', 'mp_tubo', None, None), ('lama', 'mp_lama_20', None, None),
        ],
        'fijaciones': [('mp_clip', 'escalonada', None, None)],
    },
    {
        # Difusión lineal: sin atributo de alto (alto = altura vía 50 x vías); 2 lamas por vía del largo;
        # guías en piezas, por lama, en los extremos de cada tramo de 500 mm; perfil intermedio entre vías;
        # puentes (mínimo 2, uno más cada 500 mm) con una línea por vía.
        'xmlid': 'difusion_lineal',
        'name': '_STD Difusión Lineal con marco',
        'default_code': 'REJ-DIFL',
        'list_price': 65.0,
        'tipo_rejilla': 'difusion_lineal',
        'largos': ['400', '600', '1000', '1200'],
        'anchos': None,
        'vias': VIAS,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('perfil_intermedio', 'mp_perfil_intermedio', None, None),
            ('guia', 'mp_guia_difusion', None, None), ('lama', 'mp_lama_20', None, None),
            ('otros', 'mp_angulo', None, 4),
        ] + [('puente_montaje', 'mp_puente', None, None, {'via': via}) for via in VIAS],
        'fijaciones': [('mp_tornillo', 'fija', None, None)],
    },
    {
        # Difusión oculta: altura vía 100; 1 lama por vía; perfil solo horizontal sin sobremedida y
        # perfil lateral 2 x alto.
        'xmlid': 'difusion_lineal_oculto',
        'name': '_STD Difusión Lineal oculto',
        'default_code': 'REJ-DIFO',
        'list_price': 70.0,
        'tipo_rejilla': 'difusion_lineal_oculto',
        'largos': ['400', '600', '1000', '1200'],
        'anchos': None,
        'vias': VIAS,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('perfil_lateral_oculto', 'mp_perfil_lateral', None, None),
            ('perfil_intermedio', 'mp_perfil_intermedio', None, None),
            ('guia', 'mp_guia_difusion', None, None), ('lama', 'mp_lama_20', None, None),
            ('otros', 'mp_angulo', None, 4),
        ] + [('puente_montaje', 'mp_puente', None, None, {'via': via}) for via in VIAS],
        'fijaciones': [('mp_tornillo', 'fija', None, None)],
    },
    {
        # Sin componentes: para probar la pestaña desde cero (la compuerta aún no tiene fórmula).
        'xmlid': 'difusor_lineal',
        'name': '_STD Compuerta regulación (sin componentes)',
        'default_code': 'REJ-DIF',
        'list_price': 60.0,
        'tipo_rejilla': 'compuerta_regulacion',
    },
    {
        # Compuerta regulación suelta: lamas horizontales (alto / 20 - 2) + lama de ajuste; perfil y perfil
        # lateral sin sobremedida; regulación por variante; ruedas y topes; 8 tornillos en vez de ángulos.
        # Medidas que cubren las Q (600 x 200) y las Q mitad (la mitad del largo: 200, 300).
        'xmlid': 'compuerta_regulacion',
        'name': '_STD Compuerta regulación',
        'default_code': 'REJ-COMP',
        'list_price': 30.0,
        'tipo_rejilla': 'compuerta_regulacion',
        'largos': ['200', '300', '400', '600'],
        'regulaciones': REGULACIONES,
        'mys_guia_h_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('perfil_lateral_oculto', 'mp_perfil_lateral', None, None),
            ('lama', 'mp_lama_40', None, None), ('lama_ajuste', 'mp_lama_ajuste', None, None),
            ('regulacion', 'mp_reg_palanca', None, 1, {'regulacion': 'Palanca'}),
            ('regulacion', 'mp_reg_tornillo', None, 1, {'regulacion': 'Tornillo'}),
            ('rueda_inicio', 'mp_rueda_inicio', None, None),
            ('rueda_lama_grande', 'mp_rueda_lama', None, None),
            ('tope_lama_compuerta', 'mp_tope_lama', None, None),
            ('final_rueda_dcha', 'mp_final_dcha', None, None),
            ('final_rueda_izda', 'mp_final_izda', None, None),
            ('tope_final_lama_fina', 'mp_tope_fina', None, None),
            ('otros', 'mp_tornillo', None, 8),
        ],
    },
    {
        # Estándar H Q: la de siempre más la compuerta de su medida (la primera regulación, Palanca).
        'xmlid': 'rejilla_h_q',
        'name': '_STD Estándar H Q',
        'default_code': 'REJ-STHQ',
        'list_price': 70.0,
        'tipo_rejilla': 'estandar_h_q',
        'largos': ['400', '600'],
        'mys_guia_h_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia', 'mp_guia_20', None, None), ('lama', 'mp_lama_20', None, None),
            ('compuerta', 'rej:compuerta_regulacion', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_pestillo', 'escalonada', None, None)],
    },
    {
        # Estándar doble Q mitad: la compuerta de la mitad del largo (400 -> 200, 600 -> 300).
        'xmlid': 'rejilla_doble_q_mitad',
        'name': '_STD Estándar doble Q mitad',
        'default_code': 'REJ-SDQM',
        'list_price': 72.0,
        'tipo_rejilla': 'estandar_doble_q_mitad',
        'largos': ['400', '600'],
        'mys_guia_h_espaciado': 20, 'mys_guia_v_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia', 'mp_guia_20', None, None), ('lama', 'mp_lama_20', None, None),
            ('compuerta', 'rej:compuerta_regulacion', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_pestillo', 'escalonada', None, None)],
    },
    # Resto de tipos con compuerta integrada (uno de cada, para tener ejemplo de todos los tipos de rejilla).
    {
        'xmlid': 'rejilla_v_q',
        'name': '_STD Estándar V Q',
        'default_code': 'REJ-STVQ',
        'list_price': 70.0,
        'tipo_rejilla': 'estandar_v_q',
        'largos': ['400', '600'],
        'mys_guia_v_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia', 'mp_guia_20', None, None), ('lama', 'mp_lama_20', None, None),
            ('compuerta', 'rej:compuerta_regulacion', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_pestillo', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_doble_q',
        'name': '_STD Estándar doble Q',
        'default_code': 'REJ-SDQ',
        'list_price': 75.0,
        'tipo_rejilla': 'estandar_doble_q',
        'largos': ['400', '600'],
        'mys_guia_h_espaciado': 20, 'mys_guia_v_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('guia', 'mp_guia_20', None, None), ('lama', 'mp_lama_20', None, None),
            ('compuerta', 'rej:compuerta_regulacion', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_pestillo', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_lineal_h_q',
        'name': '_STD Lineal H Q con marco',
        'default_code': 'REJ-LINHQ',
        'list_price': 72.0,
        'tipo_rejilla': 'lineales_h_q',
        'largos': ['400', '600'],
        'mys_guia_h_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('tubo', 'mp_tubo', None, None), ('lama', 'mp_lama_20', None, None),
            ('compuerta', 'rej:compuerta_regulacion', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_clip', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_lineal_v_q',
        'name': '_STD Lineal V Q con marco',
        'default_code': 'REJ-LINVQ',
        'list_price': 72.0,
        'tipo_rejilla': 'lineales_v_q',
        'largos': ['400', '600'],
        'mys_guia_v_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('tubo', 'mp_tubo', None, None), ('lama', 'mp_lama_20', None, None),
            ('compuerta', 'rej:compuerta_regulacion', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_clip', 'escalonada', None, None)],
    },
    {
        'xmlid': 'rejilla_lineal_v_q_mitad',
        'name': '_STD Lineal V Q mitad con marco',
        'default_code': 'REJ-LVQM',
        'list_price': 70.0,
        'tipo_rejilla': 'lineales_v_q_mitad',
        'largos': ['400', '600'],
        'mys_guia_v_espaciado': 20,
        'componentes': [
            ('perfil', 'mp_perfil_25', None, None),
            ('tubo', 'mp_tubo', None, None), ('lama', 'mp_lama_20', None, None),
            ('compuerta', 'rej:compuerta_regulacion', None, None),
            ('otros', 'mp_angulo', None, 4),
        ],
        'fijaciones': [('mp_clip', 'escalonada', None, None)],
    },
]


def _slug(texto):
    """Texto apto para un xmlid: sin tildes ni espacios («2 vías» -> «2_vias»)."""
    texto = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '_', texto.lower()).strip('_')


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
                valor = self.registrar(f'{prefijo}_{_slug(nombre)}', self.env['product.attribute.value'].create(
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
    cargar(env)


def cargar(env):
    """Crea las materias primas y las rejillas de la demo, con sus LdM."""
    demo = _Demo(env)
    company = demo.env.company
    largo, ancho = company.mys_largo_attribute_id, company.mys_ancho_attribute_id
    color = demo.atributo('mys_color_attribute_id', 'Color', 'color')
    fijacion = demo.atributo('mys_fijacion_attribute_id', 'Fijación', 'fijacion')
    vias = demo.atributo('mys_vias_attribute_id', 'Vías', 'vias')
    regulacion = demo.atributo('mys_regulacion_compuerta_attribute_id', 'Regulación', 'regulacion')

    mp = {}
    for xmlid, nombre, ref, uom, coste in MATERIAS_PRIMAS:
        extra = {}
        if xmlid in CON_VIAS:
            extra['attribute_line_ids'] = [Command.create({
                'attribute_id': vias.id, 'value_ids': [Command.set(demo.valores(vias, VIAS, 'vias').ids)]})]
        tmpl = demo.registrar(xmlid, demo.materia_prima(nombre, ref, uom, coste, **extra))
        if xmlid in CON_VIAS:
            # Con varias variantes Odoo no copia la referencia a cada una: MP-PUEN-1, MP-PUEN-2...
            for var in tmpl.product_variant_ids.filtered(lambda v: not v.default_code):
                numero = var.product_template_attribute_value_ids.product_attribute_value_id.name.split()[0]
                var.default_code = f'{ref}-{numero}'
        mp[xmlid] = tmpl

    def valor(attribute, nombre, prefijo):
        return demo.valores(attribute, [nombre], prefijo).id if nombre else False

    def variante(ref, via=None):
        """Variante de la materia prima: la de esa vía si la tiene, si no la única; «rej:<xmlid>», la primera
        variante de esa rejilla de la demo (la compuerta integrada: se elige la de cada medida al calcular)."""
        if ref.startswith('rej:'):
            return rejillas[ref[4:]].product_variant_ids[:1]
        if not via:
            return mp[ref].product_variant_id
        return mp[ref].product_variant_ids.filtered(
            lambda v: v.product_template_attribute_value_ids.product_attribute_value_id.name == via)

    rejillas = {}   # las xmlid se guardan al final: las rejillas ya creadas, para la compuerta de las Q
    for datos in REJILLAS:
        atributos = [(largo, demo.valores(largo, datos.get('largos', LARGOS), 'largo'))]
        if datos.get('anchos', ANCHOS):   # difusión: sin alto (altura vía x vías)
            atributos.append((ancho, demo.valores(ancho, datos.get('anchos', ANCHOS), 'ancho')))
        if datos.get('vias'):
            atributos.append((vias, demo.valores(vias, datos['vias'], 'vias')))
        if datos.get('regulaciones'):
            atributos.append((regulacion, demo.valores(regulacion, datos['regulaciones'], 'regulacion')))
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
            Command.create({'tipo': tipo, 'product_id': variante(ref, extra.get('via')).id,
                            'color_value_id': valor(color, c, 'color'),
                            'vias_value_id': valor(vias, extra.get('via'), 'vias'),
                            'regulacion_value_id': valor(regulacion, extra.get('regulacion'), 'regulacion'),
                            'cantidad': cantidad or 0.0})
            for tipo, ref, c, cantidad, *resto in datos.get('componentes', [])
            for extra in [resto[0] if resto else {}]
        ]
        vals['mys_fijacion_ids'] = [
            Command.create({'product_id': mp[ref].product_variant_id.id, 'distribucion': dist,
                            'fijacion_value_id': valor(fijacion, f, 'fijacion'),
                            'color_value_id': valor(color, c, 'color')})
            for ref, dist, f, c in datos.get('fijaciones', [])
        ]
        rejillas[datos['xmlid']] = demo.rejilla(datos['xmlid'], vals)
    demo.guardar()
