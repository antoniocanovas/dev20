from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from .envases_mixin import skip_recompute, envases_line_fields, envases_total_field

CUSTOMER_TYPES = ('out_invoice', 'out_refund')


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', 'l10n_es_envases.mixin']

    envases_amount_total = envases_total_field()

    @api.depends('invoice_line_ids.envases_amount')
    def _compute_envases_amount_total(self):
        return super()._compute_envases_amount_total()

    # Hooks of the packaging mixin
    def _l10n_es_envases_lines_field(self):
        return 'invoice_line_ids'

    def _l10n_es_envases_trigger_fields(self):
        return super()._l10n_es_envases_trigger_fields() | {'invoice_line_ids', 'line_ids', 'invoice_date'}

    def _l10n_es_envases_is_editable(self):
        return self.state == 'draft' and self.move_type in CUSTOMER_TYPES

    def _l10n_es_envases_is_customer_document(self):
        return self.move_type in CUSTOMER_TYPES

    def _l10n_es_envases_rate_date(self):
        """Invoice date (today if empty); for a refund, the date of the reversed invoice."""
        if self.move_type == 'out_refund' and self.reversed_entry_id.invoice_date:
            return self.reversed_entry_id.invoice_date
        return self.invoice_date or fields.Date.context_today(self)

    def _l10n_es_envases_line_quantity(self, line):
        return line.quantity

    def _l10n_es_envases_extra_key(self, line, category):
        """Packaging line of the sale order of the product line, for the same category (or None)."""
        order = line.sale_line_ids.order_id[:1]
        if not order:
            return None
        candidates = order.order_line.filtered(lambda l: l.is_envases_line and l.envases_category_id == category)
        same_taxes = candidates.filtered(lambda l: l.tax_ids == line.tax_ids)
        return (same_taxes or candidates)[:1] or None

    def _l10n_es_envases_prepare_line_vals(self, vals, quantity, extra_key):
        product = self._l10n_es_envases_get_product()
        vals.update({
            'quantity': quantity,
            'product_uom_id': product.uom_id.id,
            'display_type': 'product',
        })
        if extra_key:
            vals['sale_line_ids'] = [Command.set(extra_key.ids)]
        return vals

    # Number of the Registro de Productores de Producto (RD 1055/2022, art. 15.3)
    def _l10n_es_envases_check_rpp(self):
        """A customer invoice with packaging contribution must carry the RPP number of the company."""
        for move in self:
            if move.company_id.l10n_es_envases_rpp_number or not move._l10n_es_envases_applies():
                continue
            if move._l10n_es_envases_product_lines():
                raise UserError(self.env._(
                    "The invoice %(invoice)s has packaged products and the company %(company)s has no number in the "
                    "Registro de Productores de Producto (packaging), which RD 1055/2022 (art. 15.3) requires on its "
                    "invoices. Set it in Invoicing > Settings > Packaging.",
                    invoice=move.display_name, company=move.company_id.display_name))

    # Declaration (RD 1055/2022, art. 16 and annex IV)
    def _l10n_es_envases_destination(self):
        country = self._l10n_es_envases_delivery_country()
        if not country:
            return 'unknown'
        if country.code == 'ES':
            return 'es'
        europe = self.env.ref('base.europe', raise_if_not_found=False)
        return 'eu' if europe and country in europe.country_ids else 'export'

    def _l10n_es_envases_declaration_vals(self):
        """Declaration lines of a posted customer invoice or refund: one per product line and category."""
        self.ensure_one()
        if self.move_type not in CUSTOMER_TYPES or self.company_id.country_id.code != 'ES':
            return []
        destination = self._l10n_es_envases_destination()
        sign = -1 if self.move_type == 'out_refund' else 1
        date = self._l10n_es_envases_rate_date()
        vals_list = []
        for line in self._l10n_es_envases_product_lines():
            product = line.product_id
            quantity = line.product_uom_id._compute_quantity(line.quantity, product.uom_id, round=False)
            if not quantity:
                continue
            if destination == 'es':
                data = product._l10n_es_envases_breakdown(date)
            else:
                data = product._l10n_es_envases_quantities()
            for category, values in data.items():
                vals_list.append({
                    'move_line_id': line.id,
                    'move_id': self.id,
                    'company_id': self.company_id.id,
                    'date': self.invoice_date,
                    'partner_id': self.commercial_partner_id.id,
                    'product_id': product.id,
                    'envases_type_id': product._l10n_es_envases_type().id,
                    'category_id': category.id,
                    'country_id': self._l10n_es_envases_delivery_country().id,
                    'destination': destination,
                    'units': sign * quantity * values['units'],
                    'weight': sign * quantity * values['weight'],
                    'plastic_virgin_weight': sign * quantity * values['plastic_virgin'],
                    'amount': sign * quantity * values.get('amount', 0.0),
                })
        return vals_list

    def _l10n_es_envases_update_declaration(self):
        Declaration = self.env['l10n_es_envases.declaration.line'].sudo()
        Declaration.search([('move_id', 'in', self.ids)]).unlink()
        vals_list = []
        for move in self.filtered(lambda m: m.state == 'posted'):
            vals_list += move._l10n_es_envases_declaration_vals()
        Declaration.create(vals_list)

    def action_l10n_es_envases_update_declaration(self):
        """Regenerate the packaging declaration of posted customer invoices (after completing compositions)."""
        self.filtered(lambda m: m.move_type in CUSTOMER_TYPES)._l10n_es_envases_update_declaration()
        return True

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        if not skip_recompute(self.env):
            moves._l10n_es_envases_recompute()
        return moves

    def write(self, vals):
        result = super().write(vals)
        if self._l10n_es_envases_must_recompute(vals):
            self._l10n_es_envases_recompute()
        return result

    def _post(self, soft=True):
        # Never post a customer invoice with an outdated packaging contribution, nor without the RPP number.
        to_check = self.filtered(lambda m: m._l10n_es_envases_is_editable())
        to_check._l10n_es_envases_recompute()
        to_check._l10n_es_envases_check_rpp()
        posted = super()._post(soft=soft)
        posted.filtered(lambda m: m.move_type in CUSTOMER_TYPES)._l10n_es_envases_update_declaration()
        return posted

    def button_draft(self):
        result = super().button_draft()
        self.env['l10n_es_envases.declaration.line'].sudo().search([('move_id', 'in', self.ids)]).unlink()
        return result


class AccountMoveLine(models.Model):
    _name = 'account.move.line'
    _inherit = ['account.move.line', 'l10n_es_envases.line.mixin']

    envases_amount_unit, envases_amount = envases_line_fields()

    def _l10n_es_envases_document(self):
        return self.move_id

    def _l10n_es_envases_is_product_line(self):
        return self.display_type == 'product' and bool(self.product_id) \
            and not any(self.sale_line_ids.mapped('is_downpayment'))

    @api.depends('product_id', 'product_uom_id', 'quantity', 'display_type', 'is_envases_line',
                 'move_id.move_type', 'move_id.invoice_date', 'move_id.reversed_entry_id.invoice_date',
                 'move_id.currency_id', 'move_id.company_id',
                 'move_id.partner_id.country_id', 'move_id.partner_shipping_id.country_id')
    def _compute_envases_amount(self):
        return super()._compute_envases_amount()
