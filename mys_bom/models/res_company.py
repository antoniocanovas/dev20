from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    mys_largo_attribute_id = fields.Many2one('product.attribute', string='Atributo de largo')
    mys_ancho_attribute_id = fields.Many2one('product.attribute', string='Atributo de ancho')
