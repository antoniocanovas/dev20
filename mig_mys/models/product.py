from odoo import api, fields, models

COLORES = [('B', 'Blanco'), ('A', 'Anodizado'), ('G', 'Gris'), ('N', 'Negro')]
FIJACIONES = [('C', 'Clip'), ('P', 'Pestillo'), ('T', 'Tornillos'), ('G', 'Garras')]


class ProductProduct(models.Model):
    """Datos de la hoja de productos de venta del ERP anterior que no tienen campo en Odoo."""
    _inherit = 'product.product'

    mig_migrado = fields.Boolean('Migrado', copy=False, help="Importado de la hoja de productos del ERP anterior.")
    mig_id_familia = fields.Char('Id familia', copy=False)
    mig_id_subfamilia = fields.Char('Id subfamilia', copy=False)
    mig_comision_venta = fields.Char('Comisión de venta', help="Letra de comisión (A, B, C, D, E, H, I).")
    mig_precio_neto_especial = fields.Float('Precio neto para tarifa especial', digits='Product Price')
    mig_notas_precio = fields.Char('Notas de precio', help="Precios sin número en la hoja (p. ej. «Consultar»).")
    mig_codigo_etiqueta = fields.Char('Código de etiqueta')
    mig_fijacion = fields.Selection(FIJACIONES, 'Fijación')
    mig_color = fields.Selection(COLORES, 'Color')
    mig_garantia = fields.Integer('Garantía')
    mig_garantia_unidad = fields.Char('Unidad de garantía', help="M = meses.")
    mig_articulo_web = fields.Boolean('Artículo web')
    mig_medida_rejilla = fields.Char('Medida rejilla')
    mig_peso_plastico_embalaje = fields.Float('Peso plástico embalaje (kg)', digits=(12, 6))

    # PVP propio de la variante: la tarifa de rejillas tiene un precio por cada largo × alto, que no se puede
    # expresar con los recargos de los valores de atributo. Si tiene valor, es el precio de venta (lst_price),
    # y lo usan presupuestos, listas de precios y comercio electrónico (_price_compute parte de lst_price).
    pvp_variante = fields.Float(
        'PVP de la variante', digits='Product Price', copy=False,
        help="Precio de venta de esta variante. Vacío: el de la plantilla más los recargos de sus atributos.")

    @api.depends('list_price', 'price_extra', 'pvp_variante')
    def _compute_product_lst_price(self):
        super()._compute_product_lst_price()
        for product in self:
            if product.pvp_variante:
                product.lst_price = product.pvp_variante

    def _inverse_product_lst_price(self):
        """Cambiar el precio de venta de una variante de un producto con variantes guarda su PVP propio."""
        for product in self:
            template = product.product_tmpl_id
            if product.pvp_variante or len(template.with_context(active_test=False).product_variant_ids) > 1:
                product.pvp_variante = product.lst_price
        super()._inverse_product_lst_price()


class ProductTemplate(models.Model):
    """Los mismos campos, de solo lectura, para verlos en el formulario de producto
    (el de variante hereda la vista y usa los suyos, que sí se pueden editar)."""
    _inherit = 'product.template'

    mig_migrado = fields.Boolean(related='product_variant_ids.mig_migrado')
    mig_id_familia = fields.Char(related='product_variant_ids.mig_id_familia')
    mig_id_subfamilia = fields.Char(related='product_variant_ids.mig_id_subfamilia')
    mig_comision_venta = fields.Char(related='product_variant_ids.mig_comision_venta')
    mig_precio_neto_especial = fields.Float(related='product_variant_ids.mig_precio_neto_especial')
    mig_notas_precio = fields.Char(related='product_variant_ids.mig_notas_precio')
    mig_codigo_etiqueta = fields.Char(related='product_variant_ids.mig_codigo_etiqueta')
    mig_fijacion = fields.Selection(related='product_variant_ids.mig_fijacion')
    mig_color = fields.Selection(related='product_variant_ids.mig_color')
    mig_garantia = fields.Integer(related='product_variant_ids.mig_garantia')
    mig_garantia_unidad = fields.Char(related='product_variant_ids.mig_garantia_unidad')
    mig_articulo_web = fields.Boolean(related='product_variant_ids.mig_articulo_web')
    mig_medida_rejilla = fields.Char(related='product_variant_ids.mig_medida_rejilla')
    mig_peso_plastico_embalaje = fields.Float(related='product_variant_ids.mig_peso_plastico_embalaje')
