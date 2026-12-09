from odoo import api, fields, models
from odoo.exceptions import AccessError

CONSULTANT_GROUP = 'support_touch.group_support_consultant'
CONTENT_STATES = [('draft', "Draft"), ('validated', "Published")]


class SupportContentMixin(models.AbstractModel):
    """ What the content of the portal has in common: cards, exams, videos and podcasts.

    Content is common to every customer (no ``partner_id``) or of one customer. New content of
    a customer that validates automatically (``res.partner.support_auto_validate``) is born
    validated; any other is born in draft. The users of the portal only see the validated content,
    common or of their customer (see security/ir.access.csv); the consultants see and manage it all.
    """
    _name = 'support.content.mixin'
    _description = "Support content"
    _check_company_auto = True

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    topic_id = fields.Many2one('support.topic', string="Topic", index=True, check_company=True)
    partner_id = fields.Many2one(
        'res.partner', string="Customer", index=True, ondelete='cascade',
        domain=[('is_company', '=', True)],
        help="The customer this content is for. Empty: common to every customer.",
    )
    company_id = fields.Many2one(
        'res.company', string="Company", required=True, index=True,
        default=lambda self: self.env.company,
    )
    active = fields.Boolean(default=True)
    state = fields.Selection(CONTENT_STATES, string="State", default='draft', required=True, copy=False, index=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'state' not in vals:
                customer = self.env['res.partner'].browse(vals.get('partner_id')).sudo().commercial_partner_id
                vals['state'] = 'validated' if customer.support_auto_validate else 'draft'
        return super().create(vals_list)

    def _check_consultant(self):
        if not self.env.su and not self.env.user.has_group(CONSULTANT_GROUP):
            raise AccessError(self.env._("Only the support consultants can publish content."))

    def action_validate(self):
        self._check_consultant()
        self.write({'state': 'validated'})
        return True

    def action_draft(self):
        self._check_consultant()
        self.write({'state': 'draft'})
        return True
