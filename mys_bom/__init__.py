from . import models


def _asignar_si_existe(env, campo, nombres):
    """Asigna en las compañías que no lo tengan el primer atributo que exista con uno de esos nombres; no se crea."""
    Attribute = env['product.attribute']
    for nombre in nombres:
        attr = Attribute.search([('name', '=ilike', nombre)], limit=1)
        if attr:
            env['res.company'].search([(campo, '=', False)]).write({campo: attr.id})
            return


def asignar_vias(env):
    _asignar_si_existe(env, 'mys_vias_attribute_id', ('Vías de difusión', 'Vias de difusion', 'Vías', 'Vias'))


def asignar_regulacion(env):
    _asignar_si_existe(env, 'mys_regulacion_attribute_id', (
        'Regulación difusión', 'Regulacion difusion', 'Regulación de difusión', 'Regulacion de difusion'))


def asignar_regulacion_compuerta(env):
    _asignar_si_existe(env, 'mys_regulacion_compuerta_attribute_id', (
        'Regulación compuerta', 'Regulacion compuerta', 'Regulación', 'Regulacion'))


def post_init_hook(env):
    """Asigna (o crea) los atributos de largo y ancho, y asigna color, fijación, vías y regulación si existen, en todas las compañías."""
    Attribute = env['product.attribute']

    def buscar(*nombres):
        for nombre in nombres:
            attr = Attribute.search([('name', '=ilike', nombre)], limit=1)
            if attr:
                return attr
        return Attribute.create({'name': nombres[0], 'display_type': 'select', 'create_variant': 'always'})

    largo = buscar('Largo')
    ancho = buscar('Ancho', 'Alto')
    color = Attribute.search([('name', '=ilike', 'Color')], limit=1)
    fijacion = Attribute.search(['|', ('name', '=ilike', 'Fijación'), ('name', '=ilike', 'Fijacion')], limit=1)
    for company in env['res.company'].search([]):
        vals = {}
        if not company.mys_largo_attribute_id:
            vals['mys_largo_attribute_id'] = largo.id
        if not company.mys_ancho_attribute_id:
            vals['mys_ancho_attribute_id'] = ancho.id
        if not company.mys_color_attribute_id and color:
            vals['mys_color_attribute_id'] = color.id
        if not company.mys_fijacion_attribute_id and fijacion:
            vals['mys_fijacion_attribute_id'] = fijacion.id
        if vals:
            company.write(vals)
    asignar_vias(env)
    asignar_regulacion(env)
    asignar_regulacion_compuerta(env)
