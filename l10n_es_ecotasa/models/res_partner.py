from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    l10n_es_ecotasa_invoice_mode = fields.Selection(
        selection=[
            ('auto', 'Automatic (by VAT number)'),
            ('line', 'Separate line'),
            ('included', 'Included in the price'),
        ],
        string='Ecotasa on documents', required=True, default='auto',
        help="How the ecotasa appears on the quotations and invoices of this customer:\n"
             "- Automatic: separate line if the customer has a VAT number; included in the price if not "
             "(final buyers, RD 110/2015 art. 7.4).\n"
             "- Separate line: always as ECOTASA lines at the end of the document.\n"
             "- Included in the price: no ECOTASA lines nor ecotasa per unit in the PDF; the price of the "
             "product must already include it. The units are declared all the same.")

    def _commercial_fields(self):
        return super()._commercial_fields() + ['l10n_es_ecotasa_invoice_mode']
