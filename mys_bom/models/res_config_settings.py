from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    mys_largo_attribute_id = fields.Many2one(related='company_id.mys_largo_attribute_id', readonly=False)
    mys_ancho_attribute_id = fields.Many2one(related='company_id.mys_ancho_attribute_id', readonly=False)
    mys_color_attribute_id = fields.Many2one(related='company_id.mys_color_attribute_id', readonly=False)
    mys_fijacion_attribute_id = fields.Many2one(related='company_id.mys_fijacion_attribute_id', readonly=False)
    mys_vias_attribute_id = fields.Many2one(related='company_id.mys_vias_attribute_id', readonly=False)
    mys_regulacion_attribute_id = fields.Many2one(related='company_id.mys_regulacion_attribute_id', readonly=False)
    mys_regulacion_compuerta_attribute_id = fields.Many2one(
        related='company_id.mys_regulacion_compuerta_attribute_id', readonly=False)
    mys_altura_difusor_lineal = fields.Float(related='company_id.mys_altura_difusor_lineal', readonly=False)
    mys_altura_difusor_oculto = fields.Float(related='company_id.mys_altura_difusor_oculto', readonly=False)
    mys_sobremedida_perfil = fields.Integer(related='company_id.mys_sobremedida_perfil', readonly=False)
