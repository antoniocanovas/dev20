from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    mys_largo_attribute_id = fields.Many2one('product.attribute', string='Atributo de largo')
    mys_ancho_attribute_id = fields.Many2one('product.attribute', string='Atributo de ancho')
    mys_color_attribute_id = fields.Many2one('product.attribute', string='Atributo de color')
    mys_fijacion_attribute_id = fields.Many2one('product.attribute', string='Atributo de fijación')
    # El default rellena las compañías existentes solo al crear la columna (instalar o actualizar a esta
    # versión); después no se vuelve a escribir.
    mys_sobremedida_perfil = fields.Integer(
        string='Sobremedida (mm)', default=31,
        help="Milímetros que se añaden al largo y al ancho de la rejilla al cortar el perfil, para hacer el ingletado y dejar margen de error. Es el valor por defecto de los productos nuevos; cambiarlo aquí no modifica los productos que ya existen.")
