from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    l10n_es_envases_rpp_number = fields.Char(
        string='RPP packaging number',
        help="Number of the company in the Registro de Productores de Producto, packaging section (format "
             "ENV/year/number). RD 1055/2022 art. 15.3 requires it on the invoices: it is printed on quotations and "
             "invoices, and a customer invoice with packaging contribution cannot be posted without it.")
