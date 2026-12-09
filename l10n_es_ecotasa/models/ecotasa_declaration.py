from odoo import fields, models

DESTINATIONS = [
    ('es', 'Spanish market'),
    ('eu', 'Delivery to the EU'),
    ('export', 'Export'),
    ('unknown', 'No country'),
]


class L10nEsEcotasaDeclarationLine(models.Model):
    """Declarable units and kg of a product line of a posted customer invoice or refund, by category.

    They are written when the invoice is posted and deleted when it is reset to draft. They come from the
    product lines, not from the ECOTASA lines, so they also cover the customers whose ecotasa is included in
    the price and the deliveries outside Spain (declared as exported in the quarterly declaration, RD 110/2015
    art. 8.4 and annex VI).
    """
    _name = 'l10n_es_ecotasa.declaration.line'
    _description = 'Ecotasa declaration line'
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
    category_id = fields.Many2one('l10n_es_ecotasa.category', string='Ecotasa category', required=True,
                                  readonly=True, ondelete='restrict', index=True)
    flow = fields.Selection(related='category_id.flow', store=True, string='Flow')
    channel = fields.Selection(related='category_id.channel', store=True, string='Channel')
    country_id = fields.Many2one('res.country', string='Delivery country', readonly=True)
    destination = fields.Selection(DESTINATIONS, string='Destination', required=True, readonly=True,
                                   help="Spanish market: put on the market in Spain, with ecotasa. EU and export: "
                                        "out of the Spanish market, without ecotasa (declared as exported).")
    separate_line = fields.Boolean(string='Separate ecotasa line', readonly=True,
                                   help="The ecotasa went as separate lines; if not, it was included in the price.")
    units = fields.Float(string='Declared units', digits='Product Unit', readonly=True,
                         help="Declarable units, negative in refunds.")
    weight = fields.Float(string='Declared kg', digits='Stock Weight', readonly=True,
                          help="Declarable kg, negative in refunds.")
    amount = fields.Monetary(string='Ecotasa amount', currency_field='company_currency_id', readonly=True,
                             help="Ecotasa in EUR at the rate of the invoice, only in the Spanish market; "
                                  "negative in refunds.")
