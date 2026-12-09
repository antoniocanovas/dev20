from odoo import fields, models


class SupportCard(models.Model):
    """ Self-assessment card: a question, and its answer shown on demand. """
    _name = 'support.card'
    _description = "Self-assessment card"
    _inherit = ['support.content.mixin']
    _order = 'sequence, id'

    question = fields.Html(required=True, sanitize=True)
    answer = fields.Html(required=True, sanitize=True)
