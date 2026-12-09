from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    mys_largo_attribute_id = fields.Many2one(related='company_id.mys_largo_attribute_id', readonly=False)
    mys_ancho_attribute_id = fields.Many2one(related='company_id.mys_ancho_attribute_id', readonly=False)
