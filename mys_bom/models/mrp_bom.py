from odoo import fields, models


class MrpBom(models.Model):
    _inherit = 'mrp.bom'

    mys_auto = fields.Boolean(
        string='Generada por rejilla', copy=False,
        help="LdM creada desde la pestaña Rejilla del producto; se reescribe al pulsar Actualizar LdM.")
