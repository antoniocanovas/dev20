from odoo import api, fields, models

TICKET_STATES = [('new', "New"), ('in_progress', "In progress"), ('closed', "Closed")]


class SupportTicket(models.Model):
    """ Minimal support ticket, decoupled from the screen (it only creates and lists them), to
    be replaced later by a helpdesk module (OCA helpdesk_mgmt, for instance). """
    _name = 'support.ticket'
    _description = "Support ticket"
    _inherit = ['mail.thread']
    _order = 'id desc'
    # The user who opened it writes on it without being allowed to change it
    _mail_post_access = 'read'

    name = fields.Char(string="Subject", required=True, tracking=True)
    description = fields.Html()
    state = fields.Selection(TICKET_STATES, string="State", default='new', required=True, tracking=True, index=True)
    user_id = fields.Many2one('res.users', string="User", required=True, index=True, default=lambda self: self.env.user, tracking=True)
    consultant_id = fields.Many2one(
        'res.users', string="Consultant", index=True, tracking=True,
        domain=lambda self: [('all_group_ids', 'in', self.env.ref('support_touch.group_support_consultant').ids)],
    )
    partner_id = fields.Many2one(
        'res.partner', string="Customer", compute='_compute_partner_id', store=True, index=True,
        help="The customer of the user who opened it (their commercial partner).",
    )
    topic_id = fields.Many2one('support.topic', string="Topic", index=True)
    company_id = fields.Many2one(
        'res.company', string="Company", required=True, index=True,
        default=lambda self: self.env.company,
    )
    active = fields.Boolean(default=True)

    @api.depends('user_id')
    def _compute_partner_id(self):
        for ticket in self:
            ticket.partner_id = ticket.user_id.sudo().partner_id.commercial_partner_id

    def action_start(self):
        self.write({'state': 'in_progress'})

    def action_close(self):
        self.write({'state': 'closed'})

    def action_reopen(self):
        self.write({'state': 'new'})
