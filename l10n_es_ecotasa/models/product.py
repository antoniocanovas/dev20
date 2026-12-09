from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

# Flow of the ecotasa categories → (field of the template, field of the variant)
FLOW_FIELDS = {
    'raee': ('ecotasa_category_id', 'ecotasa_variant_category_id'),
    'batteries': ('ecotasa_battery_category_id', 'ecotasa_variant_battery_category_id'),
}
# Declaration data of the variant, shown and edited on the template like the weight.
VARIANT_DATA_FIELDS = ('ecotasa_net_weight', 'ecotasa_battery_qty', 'ecotasa_battery_weight')

NET_WEIGHT_HELP = ("Weight in kg of the equipment as declared to the register: without packaging, instructions, "
                   "accessories not needed to use it nor removable batteries (RD 110/2015, art. 3 s). "
                   "Empty: the weight of the product.")
BATTERY_QTY_HELP = "Batteries or accumulators that each unit carries. Empty: 1."
BATTERY_WEIGHT_HELP = ("Weight in kg of each battery, for the batteries declaration. "
                       "Empty: the weight of the product.")


def _check_flow(records, field_names):
    for record in records:
        for flow, names in FLOW_FIELDS.items():
            for name in names:
                if name in field_names and record[name] and record[name].flow != flow:
                    raise ValidationError(record.env._(
                        "The ecotasa type %(category)s is not of the flow of the field %(field)s.",
                        category=record[name].display_name, field=record._fields[name].get_description(
                            record.env)['string']))


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    ecotasa_category_id = fields.Many2one(
        'l10n_es_ecotasa.category', string='WEEE ecotasa type', ondelete='restrict', domain=[('flow', '=', 'raee')],
        help="WEEE (RAEE) ecotasa category of the product: each unit sold is one declarable unit (or its weight, "
             "for per kg categories). A variant may have its own type.")
    ecotasa_battery_category_id = fields.Many2one(
        'l10n_es_ecotasa.category', string='Battery ecotasa type', ondelete='restrict',
        domain=[('flow', '=', 'batteries')],
        help="Batteries ecotasa category, for products that carry batteries (emergency or solar luminaires, "
             "remote controls, alarms...). A variant may have its own type.")
    ecotasa_net_weight = fields.Float(
        string='Net WEEE weight', digits='Stock Weight', help=NET_WEIGHT_HELP,
        compute='_compute_ecotasa_variant_data', inverse='_inverse_ecotasa_net_weight', store=True)
    ecotasa_battery_qty = fields.Integer(
        string='Batteries per unit', help=BATTERY_QTY_HELP,
        compute='_compute_ecotasa_variant_data', inverse='_inverse_ecotasa_battery_qty', store=True)
    ecotasa_battery_weight = fields.Float(
        string='Weight per battery', digits='Stock Weight', help=BATTERY_WEIGHT_HELP,
        compute='_compute_ecotasa_variant_data', inverse='_inverse_ecotasa_battery_weight', store=True)

    @api.depends('product_variant_ids.ecotasa_net_weight', 'product_variant_ids.ecotasa_battery_qty',
                 'product_variant_ids.ecotasa_battery_weight')
    def _compute_ecotasa_variant_data(self):
        for fname in VARIANT_DATA_FIELDS:
            self._compute_template_field_from_variant_field(fname, multi_variant=True)

    def _inverse_ecotasa_net_weight(self):
        self._set_product_variant_field('ecotasa_net_weight', update_all_variants=True)

    def _inverse_ecotasa_battery_qty(self):
        self._set_product_variant_field('ecotasa_battery_qty', update_all_variants=True)

    def _inverse_ecotasa_battery_weight(self):
        self._set_product_variant_field('ecotasa_battery_weight', update_all_variants=True)

    def _get_related_fields_variant_template(self):
        # Values given when creating the template are written on its first variant after creation.
        return super()._get_related_fields_variant_template() + list(VARIANT_DATA_FIELDS)

    @api.constrains('ecotasa_category_id', 'ecotasa_battery_category_id')
    def _check_ecotasa(self):
        _check_flow(self, {'ecotasa_category_id', 'ecotasa_battery_category_id'})
        self.product_variant_ids._check_ecotasa()


class ProductProduct(models.Model):
    _inherit = 'product.product'

    ecotasa_variant_category_id = fields.Many2one(
        'l10n_es_ecotasa.category', string='WEEE ecotasa type of the variant', ondelete='restrict',
        domain=[('flow', '=', 'raee')], help="WEEE ecotasa type of this variant. Empty: the one of the product.")
    ecotasa_variant_battery_category_id = fields.Many2one(
        'l10n_es_ecotasa.category', string='Battery ecotasa type of the variant', ondelete='restrict',
        domain=[('flow', '=', 'batteries')],
        help="Batteries ecotasa type of this variant. Empty: the one of the product.")
    ecotasa_net_weight = fields.Float(string='Net WEEE weight', digits='Stock Weight', help=NET_WEIGHT_HELP)
    ecotasa_battery_qty = fields.Integer(string='Batteries per unit', help=BATTERY_QTY_HELP)
    ecotasa_battery_weight = fields.Float(string='Weight per battery', digits='Stock Weight', help=BATTERY_WEIGHT_HELP)

    def _l10n_es_ecotasa_categories(self):
        """Ecotasa categories of the variant, one per flow: its own or, if it is empty, the one of the template.

        Only goods carry ecotasa: services and combos never do, even if they kept a type from before.
        """
        self.ensure_one()
        product = self.sudo()
        categories = self.env['l10n_es_ecotasa.category']
        if product.type != 'consu':
            return categories
        for template_field, variant_field in FLOW_FIELDS.values():
            categories |= product[variant_field] or product.product_tmpl_id[template_field]
        return categories.sudo(False)

    def _l10n_es_ecotasa_weight_error(self, category):
        return self.env._(
            "The ecotasa type %(category)s is per kg: set the weight of the product %(product)s.",
            category=category.display_name, product=self.display_name)

    @api.constrains('ecotasa_variant_category_id', 'ecotasa_variant_battery_category_id', 'weight',
                    'ecotasa_net_weight', 'ecotasa_battery_qty', 'ecotasa_battery_weight')
    def _check_ecotasa(self):
        _check_flow(self, {'ecotasa_variant_category_id', 'ecotasa_variant_battery_category_id'})
        for product in self:
            if product.ecotasa_battery_qty < 0 or product.ecotasa_net_weight < 0 or product.ecotasa_battery_weight < 0:
                raise ValidationError(self.env._("The ecotasa weights and number of batteries cannot be negative."))
            for category, values in product._l10n_es_ecotasa_quantities().items():
                if category.calc_type == 'weight' and values['weight'] <= 0:
                    raise ValidationError(product._l10n_es_ecotasa_weight_error(category))

    def _l10n_es_ecotasa_quantities(self):
        """Declarable units and kg of ONE unit of the product (in its unit of measure), by category.

        - WEEE: 1 unit, with the net WEEE weight (or the weight of the product).
        - Batteries: the batteries per unit (1 if empty), with their weight (weight per battery × batteries,
          or the weight of the product if the weight per battery is empty).

        :return: {category: {'units', 'weight'}}, empty without ecotasa
        """
        self.ensure_one()
        product = self.sudo()
        result = {}
        for category in self._l10n_es_ecotasa_categories().sudo():
            if category.flow == 'batteries':
                units = product.ecotasa_battery_qty or 1
                weight = product.ecotasa_battery_weight * units if product.ecotasa_battery_weight else product.weight
            else:
                units = 1.0
                weight = product.ecotasa_net_weight or product.weight
            result[category] = {'units': float(units), 'weight': weight}
        return result

    def _l10n_es_ecotasa_breakdown(self, date):
        """Ecotasa of ONE unit of the product (in its unit of measure), by category (one per flow).

        :return: {category: {'units': declarable units, 'weight': kg, 'amount': EUR}}, empty without ecotasa
        :raise UserError: if a category has no rate in force on ``date`` or, per kg, the product has no weight.
        """
        self.ensure_one()
        result = {}
        for category, values in self._l10n_es_ecotasa_quantities().items():
            by_weight = category.calc_type == 'weight'
            if by_weight and values['weight'] <= 0:
                raise UserError(self._l10n_es_ecotasa_weight_error(category))
            rate = category._get_rate(date)
            result[category] = dict(values, amount=rate * (values['weight'] if by_weight else values['units']))
        return result
