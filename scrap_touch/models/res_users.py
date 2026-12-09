from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    scrap_touch_numpad = fields.Selection(
        selection=[
            ('auto', "Automatic"),
            ('show', "Show"),
            ('hide', "Hide"),
        ],
        string="CAT Screen Keypad",
        default='auto',
        required=True,
        user_writeable=True,
        help="Keypad and calculator on the CAT screen. Automatic: shown on a touch screen, hidden "
             "with a mouse and a keyboard.",
    )
