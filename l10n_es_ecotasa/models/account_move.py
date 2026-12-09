from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from .ecotasa_mixin import skip_recompute, ecotasa_line_fields, ecotasa_total_field

CUSTOMER_TYPES = ('out_invoice', 'out_refund')


class AccountMove(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', 'l10n_es_ecotasa.mixin']

    ecotasa_amount_total = ecotasa_total_field()

    @api.depends('invoice_line_ids.ecotasa_amount')
    def _compute_ecotasa_amount_total(self):
        return super()._compute_ecotasa_amount_total()

    # Hooks of the ecotasa mixin
    def _l10n_es_ecotasa_lines_field(self):
        return 'invoice_line_ids'

    def _l10n_es_ecotasa_trigger_fields(self):
        return super()._l10n_es_ecotasa_trigger_fields() | {'invoice_line_ids', 'line_ids', 'invoice_date'}

    def _l10n_es_ecotasa_is_editable(self):
        return self.state == 'draft' and self.move_type in CUSTOMER_TYPES

    def _l10n_es_ecotasa_is_customer_document(self):
        return self.move_type in CUSTOMER_TYPES

    def _l10n_es_ecotasa_rate_date(self):
        """Invoice date (today if empty); for a refund, the date of the reversed invoice."""
        if self.move_type == 'out_refund' and self.reversed_entry_id.invoice_date:
            return self.reversed_entry_id.invoice_date
        return self.invoice_date or fields.Date.context_today(self)

    def _l10n_es_ecotasa_line_quantity(self, line):
        return line.quantity

    def _l10n_es_ecotasa_extra_key(self, line, category):
        """Ecotasa line of the sale order of the product line, for the same category (or None)."""
        order = line.sale_line_ids.order_id[:1]
        if not order:
            return None
        candidates = order.order_line.filtered(lambda l: l.is_ecotasa_line and l.ecotasa_category_id == category)
        same_taxes = candidates.filtered(lambda l: l.tax_ids == line.tax_ids)
        return (same_taxes or candidates)[:1] or None

    def _l10n_es_ecotasa_prepare_line_vals(self, vals, quantity, extra_key):
        product = self._l10n_es_ecotasa_get_product()
        vals.update({
            'quantity': quantity,
            'product_uom_id': product.uom_id.id,
            'display_type': 'product',
        })
        if extra_key:
            vals['sale_line_ids'] = [Command.set(extra_key.ids)]
        return vals

    # RII-AEE number (RD 110/2015, art. 9)
    def _l10n_es_ecotasa_check_rii_aee(self):
        """A customer invoice with WEEE delivered in Spain must carry the RII-AEE number of the company."""
        for move in self:
            if move.company_id.l10n_es_ecotasa_rii_aee or not move._l10n_es_ecotasa_applies():
                continue
            has_weee = any(
                category.flow == 'raee'
                for line in move._l10n_es_ecotasa_product_lines()
                for category in line.product_id._l10n_es_ecotasa_categories()
            )
            if has_weee:
                raise UserError(self.env._(
                    "The invoice %(invoice)s has electrical and electronic equipment and the company %(company)s "
                    "has no RII-AEE number, which RD 110/2015 (art. 9) requires on its invoices. Set it in "
                    "Invoicing > Settings > Ecotasa (RAEE).",
                    invoice=move.display_name, company=move.company_id.display_name))

    # Declaration (RD 110/2015, art. 8.4 and annex VI)
    def _l10n_es_ecotasa_destination(self):
        country = self._l10n_es_ecotasa_delivery_country()
        if not country:
            return 'unknown'
        if country.code == 'ES':
            return 'es'
        europe = self.env.ref('base.europe', raise_if_not_found=False)
        return 'eu' if europe and country in europe.country_ids else 'export'

    def _l10n_es_ecotasa_declaration_vals(self):
        """Declaration lines of a posted customer invoice or refund: one per product line and category."""
        self.ensure_one()
        if self.move_type not in CUSTOMER_TYPES or self.company_id.country_id.code != 'ES':
            return []
        destination = self._l10n_es_ecotasa_destination()
        sign = -1 if self.move_type == 'out_refund' else 1
        date = self._l10n_es_ecotasa_rate_date()
        vals_list = []
        for line in self._l10n_es_ecotasa_product_lines():
            product = line.product_id
            quantity = line.product_uom_id._compute_quantity(line.quantity, product.uom_id, round=False)
            if not quantity:
                continue
            if destination == 'es':
                data = product._l10n_es_ecotasa_breakdown(date)
            else:
                data = product._l10n_es_ecotasa_quantities()
            for category, values in data.items():
                vals_list.append({
                    'move_line_id': line.id,
                    'move_id': self.id,
                    'company_id': self.company_id.id,
                    'date': self.invoice_date,
                    'partner_id': self.commercial_partner_id.id,
                    'product_id': product.id,
                    'category_id': category.id,
                    'country_id': self._l10n_es_ecotasa_delivery_country().id,
                    'destination': destination,
                    'separate_line': destination == 'es' and self.ecotasa_separate_line,
                    'units': sign * quantity * values['units'],
                    'weight': sign * quantity * values['weight'],
                    'amount': sign * quantity * values.get('amount', 0.0),
                })
        return vals_list

    def _l10n_es_ecotasa_update_declaration(self):
        Declaration = self.env['l10n_es_ecotasa.declaration.line'].sudo()
        Declaration.search([('move_id', 'in', self.ids)]).unlink()
        vals_list = []
        for move in self.filtered(lambda m: m.state == 'posted'):
            vals_list += move._l10n_es_ecotasa_declaration_vals()
        Declaration.create(vals_list)

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        if not skip_recompute(self.env):
            moves._l10n_es_ecotasa_recompute()
        return moves

    def write(self, vals):
        result = super().write(vals)
        if self._l10n_es_ecotasa_must_recompute(vals):
            self._l10n_es_ecotasa_recompute()
        return result

    def _post(self, soft=True):
        # Never post a customer invoice with an outdated ecotasa, nor without the RII-AEE number.
        to_check = self.filtered(lambda m: m._l10n_es_ecotasa_is_editable())
        to_check._l10n_es_ecotasa_recompute()
        to_check._l10n_es_ecotasa_check_rii_aee()
        posted = super()._post(soft=soft)
        posted.filtered(lambda m: m.move_type in CUSTOMER_TYPES)._l10n_es_ecotasa_update_declaration()
        return posted

    def button_draft(self):
        result = super().button_draft()
        self.env['l10n_es_ecotasa.declaration.line'].sudo().search([('move_id', 'in', self.ids)]).unlink()
        return result


class AccountMoveLine(models.Model):
    _name = 'account.move.line'
    _inherit = ['account.move.line', 'l10n_es_ecotasa.line.mixin']

    ecotasa_amount_unit, ecotasa_amount = ecotasa_line_fields()

    def _l10n_es_ecotasa_document(self):
        return self.move_id

    def _l10n_es_ecotasa_is_product_line(self):
        return self.display_type == 'product' and bool(self.product_id) \
            and not any(self.sale_line_ids.mapped('is_downpayment'))

    @api.depends('product_id', 'product_uom_id', 'quantity', 'display_type', 'is_ecotasa_line',
                 'move_id.move_type', 'move_id.invoice_date', 'move_id.reversed_entry_id.invoice_date',
                 'move_id.currency_id', 'move_id.company_id',
                 'move_id.partner_id.country_id', 'move_id.partner_shipping_id.country_id')
    def _compute_ecotasa_amount(self):
        return super()._compute_ecotasa_amount()
