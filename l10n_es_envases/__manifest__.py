{
    'name': 'Spain - Packaging contribution (RAP envases)',
    'version': '20.0.1.0.0',
    'summary': "Contribución a los SCRAP de envases (RD 1055/2022): composición del envase por producto, líneas "
               "diferenciadas en pedidos y facturas y declaración anual",
    'description': "Contribución de envases (RD 1055/2022, art. 23.5) como líneas de producto en pedidos y facturas. "
                   "Ver README.md.",
    'author': 'Antonio Cánovas',
    'license': 'LGPL-3',
    'category': 'Accounting/Localizations',
    'depends': ['sale', 'account'],
    'data': [
        'security/ir.access.csv',
        'data/product_data.xml',
        'views/envases_category_views.xml',
        'views/envases_type_views.xml',
        'views/product_views.xml',
        'views/sale_order_views.xml',
        'views/account_move_views.xml',
        'views/res_config_settings_views.xml',
        'views/report_templates.xml',
        'views/envases_report_views.xml',
        'views/menus.xml',
    ],
    'post_init_hook': 'post_init_hook',
}
