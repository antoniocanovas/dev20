from odoo import api, fields, models
from odoo.exceptions import ValidationError

TIPOS_COMPONENTE = [
    ('perfil', 'Perfil'),
    ('perfil_h', 'Perfil horizontal'),
    ('perfil_v', 'Perfil vertical'),
    ('guia_h', 'Guía lamas horizontales'),
    ('guia_v', 'Guía lamas verticales'),
    ('lama_h', 'Lamas horizontales'),
    ('lama_v', 'Lamas verticales'),
    ('angulo', 'Ángulos (4)'),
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
    fijacion_value_id = fields.Many2one(
        'product.attribute.value', string='Tipo de fijación', ondelete='restrict',
        help="Solo en las fijaciones: tipo de fijación de las variantes que la llevan. "
             "Vacío = para los tipos que no tengan una línea propia.")
    distribucion = fields.Selection(DISTRIBUCIONES, string='Distribución', default='escalonada',
                                    help="Solo para las fijaciones: cuántas lleva según el largo.")

    @api.depends('tipo')
    def _compute_tipo_id(self):
        por_codigo = {t.code: t for t in self.env['mys.bom.tipo.componente'].search([])}
        for linea in self:
            linea.tipo_id = por_codigo.get(linea.tipo) if linea.tipo != 'fijacion' else False

    def _inverse_tipo_id(self):
        for linea in self.filtered('tipo_id'):
            linea.tipo = linea.tipo_id.code

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('tipo_id'):   # antes de comprobar repetidos
                vals['tipo'] = self.env['mys.bom.tipo.componente'].browse(vals['tipo_id']).code
            if not vals.get('sequence'):
                vals['sequence'] = ORDEN_TIPO.get(vals.get('tipo'), 100)
        return super().create(vals_list)

    @api.constrains('product_tmpl_id', 'tipo', 'color_value_id')
    def _check_unico(self):
        """Perfiles, guías, lamas y ángulo: un solo producto por color.
        Las fijaciones sí pueden ser varias (p. ej. pestillo y tornillo)."""
        for linea in self.filtered(lambda l: l.tipo != 'fijacion'):
            if self.search_count([
                ('id', '!=', linea.id),
                ('product_tmpl_id', '=', linea.product_tmpl_id.id),
                ('tipo', '=', linea.tipo),
                ('color_value_id', '=', linea.color_value_id.id),
            ]):
                raise ValidationError(self.env._(
                    "%(tipo)s está repetido para el color «%(color)s».",
                    tipo=dict(self._fields['tipo']._description_selection(self.env))[linea.tipo],
                    color=linea.color_value_id.name or self.env._("todos")))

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

    def _concrecion(self):
        """Cuánto concreta la línea: gana la más concreta (con color y fijación > con uno > ninguno)."""
        self.ensure_one()
        return bool(self.color_value_id) + bool(self._fijacion())

    def _cantidad(self, largo):
        """Unidades de fijación para una rejilla de `largo` mm."""
        self.ensure_one()
        if self.distribucion == 'fija' or largo <= 500:
            return 4
        return 4 + 2 * -(-(largo - 500) // 200)  # +2 por cada tramo de 200 mm empezado
