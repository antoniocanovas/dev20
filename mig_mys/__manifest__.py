{
    'name': 'Mysair: datos de migración de contactos y productos',
    'version': '20.0.1.9.0',
    'summary': "Campos con los datos del ERP anterior (contactos y productos) en la pestaña Migración",
    'author': 'Antonio Cánovas',
    'license': 'LGPL-3',
    'category': 'Hidden',
    'depends': ['contacts', 'account', 'l10n_es', 'product'],
    'data': [
        'data/account_payment_term_data.xml',
        'views/res_partner_views.xml',
        'views/product_views.xml',
    ],
}
