from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    mys_largo_attribute_id = fields.Many2one('product.attribute', string='Atributo de largo')
    mys_ancho_attribute_id = fields.Many2one('product.attribute', string='Atributo de ancho')
    mys_color_attribute_id = fields.Many2one('product.attribute', string='Atributo de color')
    mys_fijacion_attribute_id = fields.Many2one('product.attribute', string='Atributo de fijación')
    mys_vias_attribute_id = fields.Many2one(
        'product.attribute', string='Atributo de vías de difusión',
        help="Atributo de variante con el número de vías de los difusores (1 vía, más de una vía...).")
    mys_altura_difusor_lineal = fields.Float(
        string='Altura difusor lineal (mm)', default=50,
        help="Altura de cada vía en los difusores lineales: valor por defecto de «Altura vía» en el producto.")
    mys_altura_difusor_oculto = fields.Float(
        string='Altura difusor oculto (mm)', default=100,
        help="Altura de cada vía en los difusores ocultos: valor por defecto de «Altura vía» en el producto.")
    mys_regulacion_attribute_id = fields.Many2one(
        'product.attribute', string='Atributo de regulación de difusión',
        help="Atributo de variante con la regulación de los difusores.")
    mys_regulacion_compuerta_attribute_id = fields.Many2one(
        'product.attribute', string='Atributo de regulación de compuerta',
        help="Atributo de variante con la regulación de las compuertas (p. ej. Palanca, Tornillo).")
    # El default rellena las compañías al instalar; después no se vuelve a escribir.
    mys_sobremedida_perfil = fields.Integer(
        string='Sobremedida (mm)', default=31,
        help="Milímetros que se añaden al largo y al ancho de la rejilla al cortar el perfil, para hacer el ingletado y dejar margen de error. Es el valor por defecto de los productos nuevos; cambiarlo aquí no modifica los productos que ya existen.")
