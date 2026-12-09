from odoo import Command, api, fields, models

from .envases_mixin import skip_recompute, envases_line_fields, envases_total_field


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'l10n_es_envases.mixin']

    envases_amount_total = envases_total_field()

    @api.depends('order_line.envases_amount')
    def _compute_envases_amount_total(self):
        return super()._compute_envases_amount_total()

    # Hooks of the envases mixin
    def _l10n_es_envases_lines_field(self):
        return 'order_line'

    def _l10n_es_envases_trigger_fields(self):
        return super()._l10n_es_envases_trigger_fields() | {'order_line', 'date_order'}

    def _l10n_es_envases_is_editable(self):
        """Quotations, and confirmed orders that are not locked (lines may still be added)."""
        return self.state in ('draft', 'sent') or (self.state == 'sale' and not self.locked)

    def _l10n_es_envases_rate_date(self):
        return fields.Date.context_today(self, self.date_order) if self.date_order else fields.Date.context_today(self)

    def _l10n_es_envases_line_quantity(self, line):
        return line.product_uom_qty

    def _l10n_es_envases_prepare_line_vals(self, vals, quantity, extra_key):
        product = self._l10n_es_envases_get_product()
        vals.update({
            'product_uom_qty': quantity,
            'product_uom_id': product.uom_id.id,
            # Same as price_unit: the price is not taken as a manual price.
            'technical_price_unit': vals['price_unit'],
        })
        return vals

    @staticmethod
    def _l10n_es_envases_line_key(product_id, category_id, tax_ids):
        return product_id, category_id, tuple(sorted(tax_ids))

    def _l10n_es_envases_line_commands(self, old_lines, vals_list):
        """Update the envases lines in place, matched by (product, category, taxes).

        The invoices link their envases lines to these ones (qty_invoiced), so a confirmed order must keep
        them: a line that is no longer needed is deleted if Odoo allows it, or left with quantity 0.
        """
        old_by_key = {}
        for line in old_lines:
            key = self._l10n_es_envases_line_key(line.product_id.id, line.envases_category_id.id, line.tax_ids.ids)
            old_by_key.setdefault(key, self.env['sale.order.line'])
            old_by_key[key] |= line
        commands = []
        for vals in vals_list:
            key = self._l10n_es_envases_line_key(vals['product_id'], vals['envases_category_id'], vals['tax_ids'][0][2])
            candidates = old_by_key.get(key)
            if not candidates:
                commands.append(Command.create(vals))
                continue
            line = candidates[0]
            old_by_key[key] = candidates[1:]
            update = {field: vals[field] for field in (
                'name', 'sequence', 'product_uom_qty', 'discount', 'envases_units', 'envases_weight')}
            if not line.qty_invoiced:
                update.update(price_unit=vals['price_unit'], technical_price_unit=vals['technical_price_unit'])
            commands.append(Command.update(line.id, update))
        for lines in old_by_key.values():
            for line in lines:
                if line._check_line_unlink():
                    commands.append(Command.update(line.id, {'product_uom_qty': 0.0, 'envases_units': 0.0,
                                                             'envases_weight': 0.0}))
                else:
                    commands.append(Command.delete(line.id))
        return commands

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        if not skip_recompute(self.env):
            orders._l10n_es_envases_recompute()
        return orders

    def write(self, vals):
        result = super().write(vals)
        if self._l10n_es_envases_must_recompute(vals):
            self._l10n_es_envases_recompute()
        return result

    # Invoicing: the invoice computes its own envases from its product lines.
    def _get_invoiceable_lines(self, final=False):
        return super()._get_invoiceable_lines(final=final).filtered(lambda line: not line.is_envases_line)

    def _get_update_prices_lines(self):
        return super()._get_update_prices_lines().filtered(lambda line: not line.is_envases_line)


class SaleOrderLine(models.Model):
    _name = 'sale.order.line'
    _inherit = ['sale.order.line', 'l10n_es_envases.line.mixin']

    envases_amount_unit, envases_amount = envases_line_fields()

    def _l10n_es_envases_document(self):
        return self.order_id

    def _l10n_es_envases_is_product_line(self):
        return not self.display_type and not self.is_downpayment and bool(self.product_id)

    @api.depends('product_id', 'product_uom_id', 'product_uom_qty', 'display_type', 'is_envases_line',
                 'order_id.date_order', 'order_id.currency_id', 'order_id.company_id',
                 'order_id.partner_id.country_id', 'order_id.partner_shipping_id.country_id')
    def _compute_envases_amount(self):
        return super()._compute_envases_amount()
