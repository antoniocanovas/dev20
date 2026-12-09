from odoo import fields, models

DISTRIBUCIONES = [
    ('escalonada', '4 hasta longitud 500, +2 por cada 200 mm adicionales'),
    ('fija', 'Siempre 4, habitualmente para tornillos'),
]


class MysBomFijacion(models.Model):
    _name = 'mys.bom.fijacion'
    _description = 'Fijación de rejilla'
    _order = 'sequence, id'

    product_tmpl_id = fields.Many2one('product.template', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one(
        'product.product', string='Producto', required=True, domain=[('type', '=', 'consu')])
    distribucion = fields.Selection(DISTRIBUCIONES, string='Distribución', required=True, default='escalonada')

    def _cantidad(self, largo):
        """Unidades de fijación para una rejilla de `largo` mm."""
        self.ensure_one()
        if self.distribucion == 'fija' or largo <= 500:
            return 4
        return 4 + 2 * -(-(largo - 500) // 200)  # +2 por cada tramo de 200 mm empezado
