from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request

USER_GROUPS = 'support_touch.group_support_user,support_touch.group_support_consultant'


class SupportTouchPortal(http.Controller):

    @http.route('/my/soporte', type='http', auth='user', methods=['GET'])
    def portal_support_touch(self, **kwargs):
        """ The touch screen for the customers (portal users), in the layout of the portal. """
        if not request.env.user.has_groups(USER_GROUPS):
            raise NotFound()
        return request.render('support_touch.portal_support_touch', {'page_name': 'support_touch'})
