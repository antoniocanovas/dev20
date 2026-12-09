from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    l10n_es_ecotasa_rii_aee = fields.Char(
        string='RII-AEE number',
        help="Producer identification number in the Registro Integrado Industrial of producers of electrical "
             "and electronic equipment. RD 110/2015 art. 9 requires it on the invoices of the company: it is "
             "printed on quotations and invoices, and a customer invoice with WEEE delivered in Spain cannot "
             "be posted without it.")
