DEMO_USERS = ('user_client_a', 'user_client_b', 'user_consultant')


def post_init_hook(env):
    """ The demo is shown in Spanish: activate it (Odoo loads then the translations of the
    modules installed) and give it to the demo users and the administrator.

    The data of this module is demo data: in a database without demo data nothing is loaded,
    and the hook does nothing. """
    users = env['res.users']
    for xmlid in DEMO_USERS:
        users |= env.ref(f'support_touch_demo.{xmlid}', raise_if_not_found=False) or env['res.users']
    if not users:
        return
    if not env['res.lang']._activate_and_install_lang('es_ES'):
        return
    users |= env.ref('base.user_admin')
    users.write({'lang': 'es_ES'})
