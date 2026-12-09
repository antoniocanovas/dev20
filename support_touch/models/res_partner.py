from odoo import fields, models


class ResPartner(models.Model):
    """ The customer of the portal is a company (commercial partner); its people get into the
    portal as portal users. The settings of the support content are on the customer. """
    _inherit = 'res.partner'

    support_auto_validate = fields.Boolean(
        string="Publish support content automatically",
        help="New support content of this customer (cards, exams, videos and podcasts) is "
             "created published, visible to their users. If not set, it is created in draft and "
             "only the consultants see it until they publish it.",
    )
    support_sector = fields.Char(string="Sector", help="Sector of the customer, context for the support content.")
    support_activity = fields.Char(string="Activity", help="Activity of the customer, context for the support content.")
