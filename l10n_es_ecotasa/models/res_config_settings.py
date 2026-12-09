from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    l10n_es_ecotasa_product_id = fields.Many2one(
        'product.product', string='Ecotasa product', config_parameter='l10n_es_ecotasa.product_id',
        domain="[('type', '=', 'service')]",
        help="Product of the ecotasa lines. It is an instance setting: the same for all the companies.")
    l10n_es_ecotasa_rii_aee = fields.Char(
        related='company_id.l10n_es_ecotasa_rii_aee', readonly=False)
