from odoo import fields, models


DESTINATIONS = [
    ('es', 'Spanish market'),
    ('eu', 'Delivery to the EU'),
    ('export', 'Export'),
    ('unknown', 'No country'),
]


class L10nEsEnvasesDeclarationLine(models.Model):
    """Packaging of a product line of a posted customer invoice or refund, by category.

    Written when the invoice is posted and deleted when it is reset to draft. They come from the product lines and
    the packaging composition of the products, so they also show the packaging sent outside Spain (not put on the
    Spanish market).
    """
    _name = 'l10n_es_envases.declaration.line'
    _description = 'Packaging declaration line'
    _order = 'date desc, id desc'

    move_line_id = fields.Many2one('account.move.line', string='Invoice line', required=True, readonly=True,
                                   ondelete='cascade', index=True)
    move_id = fields.Many2one('account.move', string='Invoice', required=True, readonly=True, ondelete='cascade',
                              index=True)
    move_type = fields.Selection(related='move_id.move_type', string='Type')
    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True)
    company_currency_id = fields.Many2one(related='company_id.currency_id', string='Company currency')
    date = fields.Date(string='Invoice date', readonly=True, index=True)
    partner_id = fields.Many2one('res.partner', string='Customer', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True)
    envases_type_id = fields.Many2one('l10n_es_envases.type', string='Packaging type', readonly=True,
                                      ondelete='set null', help="Packaging type of the product when it was invoiced.")
    category_id = fields.Many2one('l10n_es_envases.category', string='Packaging category', required=True,
                                  readonly=True, ondelete='restrict', index=True)
    material = fields.Selection(related='category_id.material', store=True, string='Material')
    packaging_class = fields.Selection(related='category_id.packaging_class', store=True,
                                      string='Packaging class')
    reusable = fields.Boolean(related='category_id.reusable', store=True, string='Reusable')
    scrap_partner_id = fields.Many2one(related='category_id.scrap_partner_id', store=True, string='SCRAP')
    country_id = fields.Many2one('res.country', string='Delivery country', readonly=True)
    destination = fields.Selection(DESTINATIONS, string='Destination', required=True, readonly=True,
                                   help="Spanish market: put on the market in Spain, with contribution. EU and "
                                        "export: out of the Spanish market, without contribution.")
    units = fields.Float(string='Packaging units', digits='Product Unit', readonly=True,
                         help="Packaging units, negative in refunds.")
    weight = fields.Float(string='Packaging kg', digits='Stock Weight', readonly=True,
                          help="Kg of packaging, negative in refunds.")
    plastic_virgin_weight = fields.Float(
        string='Non-recycled plastic kg', digits='Stock Weight', readonly=True,
        help="Kg of non-recycled plastic (base of the plastic tax, Ley 7/2022), negative in refunds.")
    amount = fields.Monetary(string='Contribution', currency_field='company_currency_id', readonly=True,
                             help="Packaging contribution in EUR at the rate of the invoice, only in the Spanish "
                                  "market; negative in refunds.")
