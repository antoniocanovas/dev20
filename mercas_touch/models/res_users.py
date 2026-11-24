from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    # Odoo 20: user_writeable (instead of SELF_READABLE/WRITEABLE_FIELDS) lets each user
    # change it in their own preferences
    mercas_touch_numpad = fields.Selection(
        selection=[
            ('auto', "Automatic"),
            ('show', "Show"),
            ('hide', "Hide"),
        ],
        string="Market Counter Keypad",
        default='auto',
        required=True,
        user_writeable=True,
        help="Keypad and calculator on the screen of the Market Counter. Automatic: shown on a "
             "touch screen, hidden with a mouse and a keyboard.",
    )
