from . import models


def post_init_hook(env):
    """Asigna (o crea) los atributos de largo y ancho en todas las compañías."""
    Attribute = env['product.attribute']

    def buscar(*nombres):
        for nombre in nombres:
            attr = Attribute.search([('name', '=ilike', nombre)], limit=1)
            if attr:
                return attr
        return Attribute.create({'name': nombres[0], 'display_type': 'select', 'create_variant': 'always'})

    largo = buscar('Largo')
    ancho = buscar('Ancho', 'Alto')
    for company in env['res.company'].search([]):
        vals = {}
        if not company.mys_largo_attribute_id:
            vals['mys_largo_attribute_id'] = largo.id
        if not company.mys_ancho_attribute_id:
            vals['mys_ancho_attribute_id'] = ancho.id
        if vals:
            company.write(vals)
