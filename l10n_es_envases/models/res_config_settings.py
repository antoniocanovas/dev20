from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    l10n_es_envases_product_id = fields.Many2one(
        'product.product', string='Packaging contribution product', config_parameter='l10n_es_envases.product_id',
        domain="[('type', '=', 'service')]",
        help="Product of the packaging contribution lines. It is an instance setting: the same for all the companies.")
    l10n_es_envases_rpp_number = fields.Char(
        related='company_id.l10n_es_envases_rpp_number', readonly=False)
