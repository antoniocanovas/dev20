from odoo import Command, api, fields, models

from .ecotasa_mixin import skip_recompute, ecotasa_line_fields, ecotasa_total_field


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'l10n_es_ecotasa.mixin']

    ecotasa_amount_total = ecotasa_total_field()

    @api.depends('order_line.ecotasa_amount')
    def _compute_ecotasa_amount_total(self):
        return super()._compute_ecotasa_amount_total()

    # Hooks of the ecotasa mixin
    def _l10n_es_ecotasa_lines_field(self):
        return 'order_line'

    def _l10n_es_ecotasa_trigger_fields(self):
        return super()._l10n_es_ecotasa_trigger_fields() | {'order_line', 'date_order'}

    def _l10n_es_ecotasa_is_editable(self):
        """Quotations, and confirmed orders that are not locked (lines may still be added)."""
        return self.state in ('draft', 'sent') or (self.state == 'sale' and not self.locked)

    def _l10n_es_ecotasa_rate_date(self):
        return fields.Date.context_today(self, self.date_order) if self.date_order else fields.Date.context_today(self)

    def _l10n_es_ecotasa_line_quantity(self, line):
        return line.product_uom_qty

    def _l10n_es_ecotasa_prepare_line_vals(self, vals, quantity, extra_key):
        product = self._l10n_es_ecotasa_get_product()
        vals.update({
            'product_uom_qty': quantity,
            'product_uom_id': product.uom_id.id,
            # Same as price_unit: the price is not taken as a manual price.
            'technical_price_unit': vals['price_unit'],
        })
        return vals

    @staticmethod
    def _l10n_es_ecotasa_line_key(product_id, category_id, tax_ids):
        return product_id, category_id, tuple(sorted(tax_ids))

    def _l10n_es_ecotasa_line_commands(self, old_lines, vals_list):
        """Update the ecotasa lines in place, matched by (product, category, taxes).

        The invoices link their ecotasa lines to these ones (qty_invoiced), so a confirmed order must keep
        them: a line that is no longer needed is deleted if Odoo allows it, or left with quantity 0.
        """
        old_by_key = {}
        for line in old_lines:
            key = self._l10n_es_ecotasa_line_key(line.product_id.id, line.ecotasa_category_id.id, line.tax_ids.ids)
            old_by_key.setdefault(key, self.env['sale.order.line'])
            old_by_key[key] |= line
        commands = []
        for vals in vals_list:
            key = self._l10n_es_ecotasa_line_key(vals['product_id'], vals['ecotasa_category_id'], vals['tax_ids'][0][2])
            candidates = old_by_key.get(key)
            if not candidates:
                commands.append(Command.create(vals))
                continue
            line = candidates[0]
            old_by_key[key] = candidates[1:]
            update = {field: vals[field] for field in (
                'name', 'sequence', 'product_uom_qty', 'discount', 'ecotasa_units', 'ecotasa_weight')}
            if not line.qty_invoiced:
                update.update(price_unit=vals['price_unit'], technical_price_unit=vals['technical_price_unit'])
            commands.append(Command.update(line.id, update))
        for lines in old_by_key.values():
            for line in lines:
                if line._check_line_unlink():
                    commands.append(Command.update(line.id, {'product_uom_qty': 0.0, 'ecotasa_units': 0.0,
                                                             'ecotasa_weight': 0.0}))
                else:
                    commands.append(Command.delete(line.id))
        return commands

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        if not skip_recompute(self.env):
            orders._l10n_es_ecotasa_recompute()
        return orders

    def write(self, vals):
        result = super().write(vals)
        if self._l10n_es_ecotasa_must_recompute(vals):
            self._l10n_es_ecotasa_recompute()
        return result

    # Invoicing: the invoice computes its own ecotasa from its product lines.
    def _get_invoiceable_lines(self, final=False):
        return super()._get_invoiceable_lines(final=final).filtered(lambda line: not line.is_ecotasa_line)

    def _get_update_prices_lines(self):
        return super()._get_update_prices_lines().filtered(lambda line: not line.is_ecotasa_line)


class SaleOrderLine(models.Model):
    _name = 'sale.order.line'
    _inherit = ['sale.order.line', 'l10n_es_ecotasa.line.mixin']

    ecotasa_amount_unit, ecotasa_amount = ecotasa_line_fields()

    def _l10n_es_ecotasa_document(self):
        return self.order_id

    def _l10n_es_ecotasa_is_product_line(self):
        return not self.display_type and not self.is_downpayment and bool(self.product_id)

    @api.depends('product_id', 'product_uom_id', 'product_uom_qty', 'display_type', 'is_ecotasa_line',
                 'order_id.date_order', 'order_id.currency_id', 'order_id.company_id',
                 'order_id.partner_id.country_id', 'order_id.partner_shipping_id.country_id')
    def _compute_ecotasa_amount(self):
        return super()._compute_ecotasa_amount()
