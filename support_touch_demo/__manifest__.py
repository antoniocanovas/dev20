{
    'name': 'Support Touch Demo',
    'version': '20.0.1.0.0',
    'summary': "Datos de demostración del portal de autoformación (support_touch)",
    'description': "Clientes, usuarios de portal y contenido de ejemplo del portal de autoformación. Ver README.md.",
    'author': 'Inforges - Verticales (I+D)',
    'license': 'LGPL-3',
    'category': 'Services',
    'icon': '/support_touch_demo/static/description/icon.png',
    'depends': ['support_touch'],
    'data': [
        'data/support_demo_users.xml',
        'data/support_demo_common.xml',
        'data/support_demo_customer_a.xml',
        'data/support_demo_customer_b.xml',
    ],
    'post_init_hook': 'post_init_hook',
}
