from odoo import fields, models


class SupportGlossary(models.Model):
    """ Dictionary of the terms of a customer: how they call things. """
    _name = 'support.glossary'
    _description = "Support glossary"
    _order = 'term, id'
    _rec_name = 'term'

    term = fields.Char(required=True)
    meaning = fields.Text(required=True)
    partner_id = fields.Many2one(
        'res.partner', string="Customer", required=True, index=True, ondelete='cascade',
        domain=[('is_company', '=', True)],
    )
    company_id = fields.Many2one(
        'res.company', string="Company", required=True, index=True,
        default=lambda self: self.env.company,
    )
    active = fields.Boolean(default=True)

    _term_customer_uniq = models.Constraint(
        'UNIQUE(term, partner_id)',
        "The term already exists in the glossary of the customer.",
    )
