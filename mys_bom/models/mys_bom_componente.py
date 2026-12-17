from odoo import api, fields, models
from odoo.exceptions import ValidationError

TIPOS_COMPONENTE = [
    ('perfil', 'Perfil'),
    ('perfil_lateral_oculto', 'Perfil lateral'),
    ('perfil_intermedio', 'Perfil lineal intermedio'),
    ('lama', 'Lama'),
    ('lama_ajuste', 'Lama de ajuste'),
    ('guia', 'Guía'),
    ('guia_ajuste', 'Guía de ajuste'),
    ('tubo', 'Tubo rejilla lineal'),
    ('puente_montaje', 'Puente de montaje'),
    ('compuerta', 'Compuerta'),
    ('regulacion', 'Regulación'),
    ('rueda_inicio', 'Rueda inicio compuerta'),
    ('rueda_lama_grande', 'Rueda compuerta lama grande'),
    ('tope_lama_compuerta', 'Tope lama grande compuerta'),
    ('final_rueda_dcha', 'Final media rueda compuerta derecha'),
    ('final_rueda_izda', 'Final media rueda compuerta izquierda'),
    ('tope_final_lama_fina', 'Tope final lama fina compuerta'),
    ('otros', 'Otros'),
    ('fijacion', 'Fijación'),
]
ORDEN_TIPO = {tipo: (i + 1) * 10 for i, (tipo, _nombre) in enumerate(TIPOS_COMPONENTE)}

DISTRIBUCIONES = [
    ('escalonada', '4 hasta longitud 500, +2 por cada 200 mm adicionales'),
    ('fija', 'Siempre 4, habitualmente para tornillos'),
]


class MysBomTipoComponente(models.Model):
    """Tipos de componente como registros (datos del módulo), para poder filtrarlos con un dominio
    según el tipo de rejilla (ver product.template._mys_tipos_componente)."""
    _name = 'mys.bom.tipo.componente'
    _description = 'Tipo de componente de rejilla'
    _order = 'sequence, id'

    name = fields.Char(string='Nombre', required=True, translate=True)
    code = fields.Selection(TIPOS_COMPONENTE, string='Código', required=True)
    sequence = fields.Integer(default=10)

    _code_uniq = models.Constraint('UNIQUE(code)', "Ya existe ese tipo de componente.")


class MysBomComponente(models.Model):
    _name = 'mys.bom.componente'
    _description = 'Componente de rejilla'
    _order = 'sequence, id'

    product_tmpl_id = fields.Many2one('product.template', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer()
    tipo = fields.Selection(TIPOS_COMPONENTE, string='Tipo', required=True)
    # El tipo como registro, para la lista Componentes: su dominio deja solo los tipos
    # que admite el tipo de rejilla (sin «Fijación», que tiene su lista).
    tipo_id = fields.Many2one(
        'mys.bom.tipo.componente', string='Tipo de componente',
        compute='_compute_tipo_id', inverse='_inverse_tipo_id')
    product_id = fields.Many2one(
        'product.product', string='Producto', required=True, domain=[('type', '=', 'consu')])
    color_value_id = fields.Many2one(
        'product.attribute.value', string='Color', ondelete='restrict',
        help="Color de las variantes de la rejilla que llevan este componente. "
             "Vacío = para los colores que no tengan una línea propia.")
    vias_value_id = fields.Many2one(
        'product.attribute.value', string='Vía', ondelete='restrict',
        help="Solo en el puente de montaje (difusión): vías de las variantes que llevan este puente. "
             "Hace falta una línea por cada número de vías que tenga la rejilla.")
    regulacion_value_id = fields.Many2one(
        'product.attribute.value', string='Regulación', ondelete='restrict',
        help="Solo en la regulación (compuerta): regulación de las variantes que llevan este producto "
             "(p. ej. Palanca, Tornillo). Hace falta una línea por cada regulación que tenga la rejilla.")
    fijacion_value_id = fields.Many2one(
        'product.attribute.value', string='Tipo de fijación', ondelete='restrict',
        help="Solo en las fijaciones: tipo de fijación de las variantes que la llevan. "
             "Vacío = va en todas las variantes, tengan el tipo de fijación que tengan.")
    cantidad = fields.Float(
        string='Cantidad', digits='Product Unit',
        help="Solo en «Otros» y «Regulación»: cantidad fija (en la unidad del producto) que va en la LdM de cada "
             "variante. El resto de tipos se calculan.")
    distribucion = fields.Selection(DISTRIBUCIONES, string='Distribución', default='escalonada',
                                    help="Solo para las fijaciones: cuántas lleva según el largo.")

    @api.depends('tipo')
    def _compute_tipo_id(self):
        por_codigo = {t.code: t for t in self.env['mys.bom.tipo.componente'].search([])}
        for linea in self:
            linea.tipo_id = por_codigo.get(linea.tipo) if linea.tipo != 'fijacion' else False

    @api.onchange('tipo_id')
    def _onchange_tipo_id(self):
        # Para que la columna Cantidad se habilite al momento al elegir «Otros».
        for linea in self.filtered('tipo_id'):
            linea.tipo = linea.tipo_id.code
            if linea.tipo == 'regulacion' and not linea.cantidad:
                linea.cantidad = 1

    def _inverse_tipo_id(self):
        for linea in self.filtered('tipo_id'):
            linea.tipo = linea.tipo_id.code

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('tipo_id'):   # antes de comprobar repetidos
                vals['tipo'] = self.env['mys.bom.tipo.componente'].browse(vals['tipo_id']).code
            if vals.get('tipo') == 'regulacion' and not vals.get('cantidad'):
                vals['cantidad'] = 1
            if not vals.get('sequence'):
                vals['sequence'] = ORDEN_TIPO.get(vals.get('tipo'), 100)
        return super().create(vals_list)

    @api.constrains('product_tmpl_id', 'tipo', 'color_value_id', 'vias_value_id', 'regulacion_value_id')
    def _check_unico(self):
        """Componentes: un solo producto por tipo y color (y vía en el puente de montaje, y regulación en la
        regulación).
        Las fijaciones y «Otros» sí pueden ser varios (p. ej. pestillo y tornillo)."""
        lineas = self.filtered(lambda l: l.tipo not in ('fijacion', 'otros'))
        if not lineas:
            return

        def clave(l):
            return l.product_tmpl_id.id, l.tipo, l.color_value_id.id, l.vias_value_id.id, l.regulacion_value_id.id

        # Una sola búsqueda: todas las líneas de esas rejillas y tipos.
        vistas = {}
        for otra in self.search([('product_tmpl_id', 'in', lineas.product_tmpl_id.ids),
                                 ('tipo', 'in', list(set(lineas.mapped('tipo'))))]):
            vistas[clave(otra)] = vistas.get(clave(otra), 0) + 1
        for linea in lineas:
            if vistas.get(clave(linea), 0) > 1:
                raise ValidationError(self.env._(
                    "%(tipo)s está repetido para el color «%(color)s»%(via)s%(regulacion)s.",
                    tipo=dict(self._fields['tipo']._description_selection(self.env))[linea.tipo],
                    color=linea.color_value_id.name or self.env._("todos"),
                    via=self.env._(" y la vía «%s»", linea.vias_value_id.name) if linea.vias_value_id else "",
                    regulacion=self.env._(" y la regulación «%s»", linea.regulacion_value_id.name)
                    if linea.regulacion_value_id else ""))

    def _fijacion(self):
        """Tipo de fijación de la línea: solo cuenta en las fijaciones; los componentes no dependen de él."""
        self.ensure_one()
        return self.fijacion_value_id if self.tipo == 'fijacion' else self.fijacion_value_id.browse()

    def _aplica_fijacion(self, fijacion):
        return not self._fijacion() or self._fijacion() == fijacion

    def _aplica(self, color, fijacion):
        """La línea vale para una variante de ese color y fijación (vacío en la línea = comodín)."""
        self.ensure_one()
        return (not self.color_value_id or self.color_value_id == color) and self._aplica_fijacion(fijacion)

    def _cantidad(self, largo):
        """Unidades de fijación para una rejilla de `largo` mm."""
        self.ensure_one()
        if self.distribucion == 'fija' or largo <= 500:
            return 4
        return 4 + 2 * -(-(largo - 500) // 200)  # +2 por cada tramo de 200 mm empezado
