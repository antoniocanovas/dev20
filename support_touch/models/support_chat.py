from odoo import api, fields, models
from odoo.exceptions import UserError

# Longest message written on the chat
MAX_MESSAGE_LENGTH = 4000
# Characters of the first message used to name a conversation
CHAT_NAME_LENGTH = 60


class SupportChat(models.Model):
    """ Conversation of a user with the support system. """
    _name = 'support.chat'
    _description = "Support chat"
    _order = 'last_date desc, id desc'

    name = fields.Char(required=True, default=lambda self: self.env._("New conversation"))
    user_id = fields.Many2one('res.users', string="User", required=True, index=True, default=lambda self: self.env.user)
    partner_id = fields.Many2one(
        'res.partner', string="Customer", compute='_compute_partner_id', store=True, index=True,
        help="The customer of the user (their commercial partner).",
    )
    topic_id = fields.Many2one('support.topic', string="Topic", index=True)
    company_id = fields.Many2one(
        'res.company', string="Company", required=True, index=True,
        default=lambda self: self.env.company,
    )
    message_ids = fields.One2many('support.chat.message', 'chat_id', string="Messages")
    last_date = fields.Datetime(string="Last message", default=fields.Datetime.now, index=True)
    active = fields.Boolean(default=True)

    @api.depends('user_id')
    def _compute_partner_id(self):
        for chat in self:
            chat.partner_id = chat.user_id.sudo().partner_id.commercial_partner_id

    def action_post_message(self, body):
        """ Save a message of the user and the reply of the system. Returns the two messages. """
        self.ensure_one()
        self.check_access('write')
        body = (body or '').strip()
        if not body:
            raise UserError(self.env._("Write a message."))
        if len(body) > MAX_MESSAGE_LENGTH:
            raise UserError(self.env._("The message is too long."))
        Message = self.env['support.chat.message'].sudo()
        message = Message.create({'chat_id': self.id, 'role': 'user', 'body': body})
        reply = Message.create({'chat_id': self.id, 'role': 'system', 'body': self._get_reply(message)})
        vals = {'last_date': fields.Datetime.now()}
        if len(self.message_ids) <= 2:
            vals['name'] = body[:CHAT_NAME_LENGTH]
        self.write(vals)
        return message | reply

    def _get_reply(self, message):
        """ The reply of the system to ``message`` (a ``support.chat.message`` of the user).

        EXTENSION POINT for the future AI: the only place where the reply is made. Override it
        (``super()`` not needed) to ask a model with the conversation (``self.message_ids``),
        the topic (``self.topic_id``), the customer (``self.partner_id``) with its glossary
        and its context (``support_sector``, ``support_activity``). It must return plain text. For now it
        returns a fixed placeholder.
        """
        return self.env._("Chat in preparation: this reply is a placeholder.")


class SupportChatMessage(models.Model):
    _name = 'support.chat.message'
    _description = "Support chat message"
    _order = 'date, id'

    chat_id = fields.Many2one('support.chat', string="Conversation", required=True, index=True, ondelete='cascade')
    role = fields.Selection([('user', "User"), ('system', "System")], required=True, default='user')
    body = fields.Text(string="Text", required=True)
    date = fields.Datetime(required=True, default=fields.Datetime.now)
    user_id = fields.Many2one(related='chat_id.user_id', store=True, index=True)
    company_id = fields.Many2one(related='chat_id.company_id', store=True, index=True)
