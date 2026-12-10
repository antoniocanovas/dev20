from odoo import api, fields, models
from odoo.exceptions import ValidationError


class L10nEsEnvasesType(models.Model):
    """Packaging that several products share (e.g. "Small downlight box"): its elements, by category.

    Each product chooses one type, and a variant may choose its own, as with the ecotasa types.
    """
    _name = 'l10n_es_envases.type'
    _description = 'Packaging type'
    _order = 'code, name'

    name = fields.Char(string='Name', required=True, translate=True)
    code = fields.Char(string='Code')
    active = fields.Boolean(default=True)
    line_ids = fields.One2many('l10n_es_envases.type.line', 'type_id', string='Elements', copy=True)
    weight = fields.Float(string='Total kg', digits='Stock Weight', compute='_compute_weight',
                          help="Kg of packaging per unit of product.")
    product_count = fields.Integer(string='Products', compute='_compute_product_count')

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for packaging in self:
            packaging.display_name = f"[{packaging.code}] {packaging.name}" if packaging.code else packaging.name

    @api.depends('line_ids.weight')
    def _compute_weight(self):
        for packaging in self:
            packaging.weight = sum(packaging.line_ids.mapped('weight'))

    def _compute_product_count(self):
        Template = self.env['product.template'].with_context(active_test=False)
        counts = dict(Template._read_group([('envases_type_id', 'in', self.ids)], ['envases_type_id'], ['__count']))
        for packaging in self:
            packaging.product_count = counts.get(packaging, 0)

    def action_view_products(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.display_name,
            'res_model': 'product.template',
            'view_mode': 'list,form',
            'domain': [('envases_type_id', '=', self.id)],
            'context': {'default_envases_type_id': self.id},
        }


class L10nEsEnvasesTypeLine(models.Model):
    """One element of a packaging type: category (material and class), kg and units per product unit."""
    _name = 'l10n_es_envases.type.line'
    _description = 'Packaging type element'
    _order = 'type_id, sequence, id'

    sequence = fields.Integer(default=10)
    type_id = fields.Many2one('l10n_es_envases.type', string='Packaging type', required=True, ondelete='cascade',
                              index=True)
    category_id = fields.Many2one('l10n_es_envases.category', string='Packaging category', required=True,
                                  ondelete='restrict')
    material = fields.Selection(related='category_id.material')
    name = fields.Char(string='Element', help="Box, bag, pallet wrap, filling... (informative).")
    weight = fields.Float(
        string='Kg per unit', digits='Stock Weight',
        help="Kg of this packaging element per unit of the product (in its unit of measure). For packaging shared "
             "by several units (an outer box of 10), divide its weight by the units it holds.")
    units = fields.Float(
        string='Packaging units per unit', digits='Product Unit', default=1.0,
        help="Packaging units of this element per unit of the product (0.1 for an outer box of 10). "
             "Used in per unit categories and in the declaration.")
    recycled_pct = fields.Float(
        string='Recycled plastic %', digits=(5, 2),
        help="Percentage of recycled plastic of this element, for the plastic tax (Ley 7/2022). Only plastic.")

    @api.constrains('weight', 'units', 'recycled_pct', 'category_id')
    def _check_values(self):
        for line in self:
            if line.weight < 0 or line.units < 0:
                raise ValidationError(self.env._("The packaging weights and units cannot be negative."))
            if not 0 <= line.recycled_pct <= 100:
                raise ValidationError(self.env._("The recycled plastic percentage must be between 0 and 100."))
            if line.category_id.calc_type == 'weight' and line.weight <= 0:
                raise ValidationError(self.env._(
                    "The packaging category %(category)s is per kg: set the kg per unit.",
                    category=line.category_id.display_name))


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    envases_type_id = fields.Many2one(
        'l10n_es_envases.type', string='Packaging type', ondelete='restrict',
        help="Packaging that each unit of the product carries (Invoicing > Configuration > Packaging > Packaging "
             "types). It is used to manage the packaging SCRAP: the contribution lines added to sales orders and "
             "invoices and the annual declaration of the packaging placed on the market. A variant may have its own "
             "type.")


class ProductProduct(models.Model):
    _inherit = 'product.product'

    envases_variant_type_id = fields.Many2one(
        'l10n_es_envases.type', string='Packaging type of the variant', ondelete='restrict',
        help="Packaging type of this variant. Empty: the one of the product.")

    def _l10n_es_envases_type(self):
        """Packaging type of the variant: its own or, if it is empty, the one of the template.

        Only goods carry packaging: services and combos never do, even if they kept a type from before.
        """
        self.ensure_one()
        product = self.sudo()
        if product.type != 'consu':
            return self.env['l10n_es_envases.type']
        return (product.envases_variant_type_id or product.product_tmpl_id.envases_type_id).sudo(False)

    def _l10n_es_envases_lines(self):
        """Packaging elements of the variant (those of its type)."""
        self.ensure_one()
        return self._l10n_es_envases_type().sudo().line_ids.sudo(False)

    def _l10n_es_envases_quantities(self):
        """Packaging of ONE unit of the product (in its unit of measure), by category, without rates.

        :return: {category: {'units', 'weight', 'plastic_virgin'}} (plastic_virgin: kg of non-recycled plastic)
        """
        self.ensure_one()
        result = {}
        for line in self._l10n_es_envases_lines().sudo():
            values = result.setdefault(line.category_id, {'units': 0.0, 'weight': 0.0, 'plastic_virgin': 0.0})
            values['units'] += line.units
            values['weight'] += line.weight
            if line.category_id.material == 'plastic':
                values['plastic_virgin'] += line.weight * (100.0 - line.recycled_pct) / 100.0
        return result

    def _l10n_es_envases_breakdown(self, date):
        """Packaging contribution of ONE unit of the product, by category.

        :return: {category: {'units', 'weight', 'plastic_virgin', 'amount' (EUR)}}, empty without packaging
        :raise UserError: if a category has no rate in force on ``date``.
        """
        self.ensure_one()
        result = {}
        for category, values in self._l10n_es_envases_quantities().items():
            rate = category._get_rate(date)
            base = values['weight'] if category.calc_type == 'weight' else values['units']
            result[category] = dict(values, amount=rate * base)
        return result
