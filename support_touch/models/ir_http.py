from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _get_translation_frontend_modules_name(cls):
        # The touch screen also runs in the portal: its texts translated there too
        return super()._get_translation_frontend_modules_name() + ['support_touch']
