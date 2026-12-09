import re

from odoo import Command, api, fields, models
from odoo.exceptions import UserError

TIPOS_REJILLA = [
    ('estandar', 'Estándar'),
    ('estandar_slim', 'Estándar slim'),
    ('curvas', 'Curvas'),
    ('lama_ancha', 'Lama ancha'),
    ('lineales', 'Lineales'),
    ('lineales_slim', 'Lineales slim'),
    ('difusion_lineal', 'Difusión lineal'),
    ('difusores_ocultos', 'Difusores ocultos'),
    ('compuertas', 'Compuertas'),
    ('difusores_rotacionales', 'Difusores rotacionales'),
    ('difusores_radiales', 'Difusores radiales'),
]
TIPOS_FIJACION = [('pestillo', 'Pestillo'), ('click', 'Click'), ('taladro', 'Taladro')]
COMPONENTE = {'comodel_name': 'product.product', 'domain': [('type', '=', 'consu')]}


def _numero(texto):
    """Primer número de un valor de atributo ('500', '500 mm', '12,5') o None."""
    m = re.search(r'\d+(?:[.,]\d+)?', texto or '')
    return float(m.group().replace(',', '.')) if m else None


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    tipo_rejilla = fields.Selection(TIPOS_REJILLA, string='Tipo de rejilla')

    mys_perfil_h_id = fields.Many2one(**COMPONENTE, string='Perfil del marco horizontal')
    mys_perfil_v_id = fields.Many2one(**COMPONENTE, string='Perfil del marco vertical')
    mys_guia_h_id = fields.Many2one(**COMPONENTE, string='Plástico guía de lamas horizontales')
    mys_guia_h_espaciado = fields.Float(string='Espaciado lamas horizontales (mm)')
    mys_guia_v_id = fields.Many2one(**COMPONENTE, string='Plástico guía de lamas verticales')
    mys_guia_v_espaciado = fields.Float(string='Espaciado lamas verticales (mm)')
    mys_lama_h_id = fields.Many2one(**COMPONENTE, string='Lamas horizontales')
    mys_lama_v_id = fields.Many2one(**COMPONENTE, string='Lamas verticales')
    mys_angulo_id = fields.Many2one(**COMPONENTE, string='Ángulos de fijación')
    mys_fijacion_tipo = fields.Selection(TIPOS_FIJACION, string='Tipo de fijación')
    mys_fijacion_ids = fields.One2many('mys.bom.fijacion', 'product_tmpl_id', string='Fijaciones')

    mys_largo_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_ancho_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_largo_desde_id = fields.Many2one('product.attribute.value', string='Desde largo')
    mys_largo_hasta_id = fields.Many2one('product.attribute.value', string='Hasta largo')
    mys_ancho_desde_id = fields.Many2one('product.attribute.value', string='Desde ancho')
    mys_ancho_hasta_id = fields.Many2one('product.attribute.value', string='Hasta ancho')

    @api.depends_context('company')
    def _compute_mys_attributes(self):
        for tmpl in self:
            tmpl.mys_largo_attribute_id = self.env.company.mys_largo_attribute_id
            tmpl.mys_ancho_attribute_id = self.env.company.mys_ancho_attribute_id

    # ------------------------------------------------------------------ cálculo

    def _mys_medida(self, variant, attribute):
        ptav = variant.product_template_attribute_value_ids.filtered(lambda v: v.attribute_id == attribute)
        return _numero(ptav[:1].product_attribute_value_id.name)

    def _mys_cantidad(self, product, piezas, mm_por_pieza):
        """Cantidad en la unidad del componente: longitud total si se mide en
        longitud (m, mm...), o número de piezas si va por unidades."""
        mm = self.env.ref('uom.product_uom_millimeter')
        if product.uom_id._has_common_reference(mm):
            return mm._compute_quantity(piezas * mm_por_pieza, product.uom_id, round=False)
        return piezas

    def _mys_lineas(self, largo, ancho):
        """[(producto, cantidad)] de una variante de `largo` x `ancho` mm."""
        self.ensure_one()
        lineas = []

        def add(product, piezas, mm_por_pieza=0.0):
            if product and piezas:
                qty = self._mys_cantidad(product, piezas, mm_por_pieza) if mm_por_pieza else piezas
                lineas.append((product, qty))

        add(self.mys_perfil_h_id, 2, largo)
        add(self.mys_perfil_v_id, 2, ancho)
        # Las guías sujetan las lamas, pegadas al marco interior: las de las lamas
        # horizontales van en los laterales (a lo ancho) y las de las verticales arriba y abajo.
        add(self.mys_guia_h_id, 2, ancho)
        add(self.mys_guia_v_id, 2, largo)
        for lama, espaciado, cubre, mide, nombre in (
            (self.mys_lama_h_id, self.mys_guia_h_espaciado, ancho, largo, 'horizontales'),
            (self.mys_lama_v_id, self.mys_guia_v_espaciado, largo, ancho, 'verticales'),
        ):
            if lama:
                if espaciado <= 0:
                    raise UserError(self.env._(
                        "Indica el espaciado de las lamas %(nombre)s para calcular cuántas lleva.", nombre=nombre))
                # Lamas = huecos - 1 (en principio; dependerá del tipo de rejilla).
                add(lama, max(int(cubre // espaciado) - 1, 0), mide)
        add(self.mys_angulo_id, 4)
        for fijacion in self.mys_fijacion_ids:
            add(fijacion.product_id, fijacion._cantidad(largo))

        # Un mismo producto en varios papeles (p. ej. la misma lama) va en una sola línea.
        total = {}
        for product, qty in lineas:
            total[product] = total.get(product, 0.0) + qty
        return list(total.items())

    def _mys_en_rango(self, valor, desde, hasta):
        bajo, alto = _numero(desde.name) if desde else None, _numero(hasta.name) if hasta else None
        return (bajo is None or valor >= bajo) and (alto is None or valor <= alto)

    # ------------------------------------------------------------------ acción

    def action_mys_update_bom(self):
        self.ensure_one()
        company = self.env.company
        largo_attr, ancho_attr = company.mys_largo_attribute_id, company.mys_ancho_attribute_id
        if not (largo_attr and ancho_attr):
            raise UserError(self.env._("Configura los atributos de largo y ancho en Ajustes > Fabricación."))
        usados = self.attribute_line_ids.attribute_id
        if largo_attr not in usados or ancho_attr not in usados:
            raise UserError(self.env._(
                "El producto debe tener los atributos %(largo)s y %(ancho)s.",
                largo=largo_attr.name, ancho=ancho_attr.name))

        Bom = self.env['mrp.bom']
        creadas = actualizadas = 0
        sin_medida = []
        for variant in self.product_variant_ids:
            largo = self._mys_medida(variant, largo_attr)
            ancho = self._mys_medida(variant, ancho_attr)
            if largo is None or ancho is None:
                sin_medida.append(variant.display_name)
                continue
            if not (self._mys_en_rango(largo, self.mys_largo_desde_id, self.mys_largo_hasta_id)
                    and self._mys_en_rango(ancho, self.mys_ancho_desde_id, self.mys_ancho_hasta_id)):
                continue
            lineas = self._mys_lineas(largo, ancho)
            if not lineas:
                raise UserError(self.env._("Indica al menos un componente en la pestaña Rejilla."))
            vals_lineas = [Command.clear()] + [
                Command.create({'product_id': p.id, 'product_qty': qty, 'uom_id': p.uom_id.id})
                for p, qty in lineas
            ]
            bom = Bom.search([('product_id', '=', variant.id), ('mys_auto', '=', True)], limit=1)
            if bom:
                bom.bom_line_ids = vals_lineas
                actualizadas += 1
            else:
                Bom.create({
                    'product_tmpl_id': self.id,
                    'product_id': variant.id,
                    'product_qty': 1.0,
                    'type': 'normal',
                    'mys_auto': True,
                    'bom_line_ids': vals_lineas,
                })
                creadas += 1

        mensaje = self.env._("LdM creadas: %(c)s, actualizadas: %(a)s.", c=creadas, a=actualizadas)
        if sin_medida:
            mensaje += " " + self.env._("Sin largo o ancho numérico: %(n)s variantes.", n=len(sin_medida))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': self.env._("Listas de materiales"),
                'message': mensaje,
                'type': 'warning' if sin_medida or not (creadas or actualizadas) else 'success',
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def action_mys_update_bom(self):
        """The 'Rejilla' page of the template form is also in the variant form: the button acts on the template."""
        return self.product_tmpl_id.action_mys_update_bom()
