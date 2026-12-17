{
    'name': 'Mysair: listas de materiales de rejillas',
    'version': '20.0.1.0.0',
    'summary': "Crea y actualiza las LdM de las variantes de rejillas según su tipo, largo y ancho",
    'description': "Ver README.md.",
    'author': 'Antonio Cánovas',
    'license': 'LGPL-3',
    'category': 'Manufacturing',
    'depends': ['mrp'],
    'data': [
        'security/ir.access.csv',
        'data/mys_bom_tipo_componente_data.xml',
        'views/product_template_views.xml',
        'views/product_search_views.xml',
        'views/mrp_bom_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'post_init_hook': 'post_init_hook',
}
