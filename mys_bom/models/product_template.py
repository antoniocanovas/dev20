import re

from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from .mys_bom_componente import TIPOS_COMPONENTE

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
    ('lineal_sin_marco', 'Lineal sin marco'),
]
# Rejillas con el mismo perfil en horizontal y vertical: un solo tipo «Perfil».
PERFIL_UNICO = {'estandar', 'estandar_slim', 'curvas', 'lama_ancha', 'lineales', 'lineales_slim'}
def _numero(texto):
    """Primer número de un valor de atributo ('500', '500 mm', '12,5') o None."""
    m = re.search(r'\d+(?:[.,]\d+)?', texto or '')
    return float(m.group().replace(',', '.')) if m else None


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    tipo_rejilla = fields.Selection(TIPOS_REJILLA, string='Tipo de rejilla')

    mys_guia_h_espaciado = fields.Float(string='Espaciado lamas horizontales (mm)')
    mys_guia_v_espaciado = fields.Float(string='Espaciado lamas verticales (mm)')
    # Se copia de la empresa al crear el producto y a partir de ahí es independiente.
    mys_sobremedida_perfil = fields.Integer(
        string='Sobremedida (mm)',
        default=lambda self: self.env.company.mys_sobremedida_perfil,
        help="Milímetros que se añaden al largo y al ancho de la rejilla al cortar el perfil, para hacer el ingletado y dejar margen de error. Se toma por defecto de la empresa y se puede cambiar en este producto si hace falta.")
    # Las dos listas son el mismo modelo (mys.bom.componente), separadas por el tipo.
    mys_componente_ids = fields.One2many(
        'mys.bom.componente', 'product_tmpl_id', string='Componentes', copy=True,
        domain=[('tipo', '!=', 'fijacion')])
    mys_fijacion_ids = fields.One2many(
        'mys.bom.componente', 'product_tmpl_id', string='Fijaciones', copy=True,
        domain=[('tipo', '=', 'fijacion')], context={'default_tipo': 'fijacion'})

    mys_tipo_componente_ids = fields.Many2many(
        'mys.bom.tipo.componente', compute='_compute_mys_tipo_componente_ids',
        help="Tipos de componente que admite el tipo de rejilla (dominio de la lista Componentes).")
    mys_largo_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_ancho_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_color_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_fijacion_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_largo_desde_id = fields.Many2one('product.attribute.value', string='Desde largo')
    mys_largo_hasta_id = fields.Many2one('product.attribute.value', string='Hasta largo')
    mys_ancho_desde_id = fields.Many2one('product.attribute.value', string='Desde ancho')
    mys_ancho_hasta_id = fields.Many2one('product.attribute.value', string='Hasta ancho')

    @api.depends_context('company')
    def _compute_mys_attributes(self):
        for tmpl in self:
            tmpl.mys_largo_attribute_id = self.env.company.mys_largo_attribute_id
            tmpl.mys_ancho_attribute_id = self.env.company.mys_ancho_attribute_id
            tmpl.mys_color_attribute_id = self.env.company.mys_color_attribute_id
            tmpl.mys_fijacion_attribute_id = self.env.company.mys_fijacion_attribute_id

    # ------------------------------------------------------------------ tipos de componente

    def _mys_tipos_componente(self):
        """Códigos de los tipos de componente (sin fijación) que admite el tipo de rejilla.
        Aquí van los filtros por tipo de rejilla."""
        self.ensure_one()
        tipos = [codigo for codigo, _nombre in TIPOS_COMPONENTE if codigo != 'fijacion']
        if not self.tipo_rejilla:
            return tipos
        if self.tipo_rejilla in PERFIL_UNICO:
            quitar = {'perfil_h', 'perfil_v'}
        else:
            quitar = {'perfil'}
        return [t for t in tipos if t not in quitar]

    @api.depends('tipo_rejilla')
    def _compute_mys_tipo_componente_ids(self):
        Tipo = self.env['mys.bom.tipo.componente']
        for tmpl in self:
            tmpl.mys_tipo_componente_ids = Tipo.search([('code', 'in', tmpl._mys_tipos_componente())])

    # ------------------------------------------------------------------ cálculo

    def _mys_valor(self, variant, attribute):
        """Valor (product.attribute.value) de `attribute` en una variante; vacío si no lo tiene."""
        if not attribute:
            return self.env['product.attribute.value']
        ptav = variant.product_template_attribute_value_ids.filtered(lambda v: v.attribute_id == attribute)
        return ptav[:1].product_attribute_value_id

    def _mys_medida(self, variant, attribute):
        return _numero(self._mys_valor(variant, attribute).name)

    def _mys_elegir(self, tipo, color, fijacion):
        """Líneas de componentes de `tipo` para una variante de ese color y fijación.

        Vale una línea si su color coincide con el de la variante o está vacío (y, solo en las
        fijaciones, lo mismo con el tipo de fijación); de las que valen se quedan las más concretas
        (las vacías son para lo que no tenga línea propia).
        Perfiles, guías, lamas y ángulo: dependen solo del color y tiene que quedar una.
        Fijaciones: pueden ser varias. Si una línea del tipo vale por la fijación pero ninguna por
        el color, falta ese color: error. Si ninguna fijación vale para su tipo, no lleva fijaciones."""
        lineas = (self.mys_componente_ids | self.mys_fijacion_ids).filtered(lambda l: l.tipo == tipo)
        validas = lineas.filtered(lambda l: l._aplica(color, fijacion))
        if not validas:
            if lineas.filtered(lambda l: l._aplica_fijacion(fijacion)):
                raise UserError(self.env._(
                    "%(tipo)s: no hay línea para el color %(color)s (ni una sin color).",
                    tipo=self._mys_nombre_tipo(tipo), color=color.name or self.env._("(sin color)")))
            return validas
        maxima = max(validas.mapped(lambda l: l._concrecion()))
        elegidas = validas.filtered(lambda l: l._concrecion() == maxima)
        if tipo != 'fijacion' and len(elegidas) > 1:
            raise UserError(self.env._(
                "%(tipo)s: para el color %(color)s valen a la vez %(lineas)s.",
                tipo=self._mys_nombre_tipo(tipo), color=color.name or self.env._("(sin color)"),
                lineas=", ".join(elegidas.product_id.mapped('display_name'))))
        return elegidas

    def _mys_nombre_tipo(self, tipo):
        return dict(self.env['mys.bom.componente']._fields['tipo']._description_selection(self.env))[tipo]

    def _mys_cantidad(self, product, piezas, mm_por_pieza):
        """Cantidad en la unidad del componente: longitud total si se mide en
        longitud (m, mm...), o número de piezas si va por unidades."""
        mm = self.env.ref('uom.product_uom_millimeter')
        if product.uom_id._has_common_reference(mm):
            return mm._compute_quantity(piezas * mm_por_pieza, product.uom_id, round=False)
        return piezas

    def _mys_lineas(self, largo, ancho, color=None, fijacion=None):
        """[(producto, cantidad)] de una variante de `largo` x `ancho` mm, del `color`
        y tipo de `fijacion` dados (valores de atributo; vacíos si la rejilla no los tiene)."""
        self.ensure_one()
        Value = self.env['product.attribute.value']
        color, fijacion = color or Value, fijacion or Value
        lineas = []

        def producto(tipo):
            return self._mys_elegir(tipo, color, fijacion).product_id

        def add(product, piezas, mm_por_pieza=0.0):
            if product and piezas:
                qty = self._mys_cantidad(product, piezas, mm_por_pieza) if mm_por_pieza else piezas
                lineas.append((product, qty))

        no_admitidas = self.mys_componente_ids.filtered(lambda l: l.tipo not in self._mys_tipos_componente())
        if no_admitidas:
            raise UserError(self.env._(
                "Una rejilla %(rejilla)s no admite: %(tipos)s. Cambia o borra esas líneas.",
                rejilla=dict(self._fields['tipo_rejilla']._description_selection(self.env))[self.tipo_rejilla],
                tipos=", ".join(sorted({self._mys_nombre_tipo(t) for t in no_admitidas.mapped('tipo')}))))

        # Cada pieza de perfil se corta con la sobremedida (una vez por medida) para el inglete.
        extra = self.mys_sobremedida_perfil
        perfil = producto('perfil')   # el mismo en horizontal y vertical
        add(perfil, 2, largo + extra)
        add(perfil, 2, ancho + extra)
        add(producto('perfil_h'), 2, largo + extra)
        add(producto('perfil_v'), 2, ancho + extra)
        # Las guías sujetan las lamas, pegadas al marco interior: las de las lamas
        # horizontales van en los laterales (a lo ancho) y las de las verticales arriba y abajo.
        add(producto('guia_h'), 2, ancho)
        add(producto('guia_v'), 2, largo)
        for tipo, espaciado, cubre, mide, nombre in (
            ('lama_h', self.mys_guia_h_espaciado, ancho, largo, 'horizontales'),
            ('lama_v', self.mys_guia_v_espaciado, largo, ancho, 'verticales'),
        ):
            lama = producto(tipo)
            if lama:
                if espaciado <= 0:
                    raise UserError(self.env._(
                        "Indica el espaciado de las lamas %(nombre)s para calcular cuántas lleva.", nombre=nombre))
                # Lamas = huecos - 1 (en principio; dependerá del tipo de rejilla).
                add(lama, max(int(cubre // espaciado) - 1, 0), mide)
        add(producto('angulo'), 4)
        for linea in self._mys_elegir('fijacion', color, fijacion):
            add(linea.product_id, linea._cantidad(largo))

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
            lineas = self._mys_lineas(
                largo, ancho,
                color=self._mys_valor(variant, company.mys_color_attribute_id),
                fijacion=self._mys_valor(variant, company.mys_fijacion_attribute_id))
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
