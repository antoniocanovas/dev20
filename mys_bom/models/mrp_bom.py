from odoo import fields, models


class MrpBom(models.Model):
    _inherit = 'mrp.bom'

    mys_auto = fields.Boolean(
        string='Generada por rejilla', copy=False,
        help="LdM creada desde la pestaña Rejilla del producto; se reescribe al pulsar Actualizar LdM.")

    # Datos de la rejilla del producto, solo para verlos en la LdM (se cambian en el producto).
    mys_tipo_rejilla = fields.Selection(related='product_tmpl_id.tipo_rejilla', string='Tipo de rejilla')
    mys_orientacion = fields.Selection(related='product_tmpl_id.mys_orientacion')
    mys_sobremedida_perfil = fields.Integer(related='product_tmpl_id.mys_sobremedida_perfil', string='Sobremedida (mm)')
    mys_guia_h_espaciado = fields.Float(related='product_tmpl_id.mys_guia_h_espaciado', string='Espaciado H (mm)')
    mys_guia_v_espaciado = fields.Float(related='product_tmpl_id.mys_guia_v_espaciado', string='Espaciado V (mm)')
    mys_es_lineal = fields.Boolean(related='product_tmpl_id.mys_es_lineal')
    mys_sin_sobremedida = fields.Boolean(related='product_tmpl_id.mys_sin_sobremedida')
    mys_es_difusion = fields.Boolean(related='product_tmpl_id.mys_es_difusion')
    mys_altura_via = fields.Float(related='product_tmpl_id.mys_altura_via', string='Altura vía (mm)')
    mys_tubo_espaciado = fields.Float(related='product_tmpl_id.mys_tubo_espaciado', string='Espacio tubos (mm)')

    def _mys_quitar(self):
        """Borra las LdM; las que ya usa alguna orden de fabricación solo se archivan."""
        usadas = self.env['mrp.production'].sudo().with_context(active_test=False).search(
            [('bom_id', 'in', self.ids)]).bom_id
        usadas.write({'active': False})
        (self - usadas).unlink()
