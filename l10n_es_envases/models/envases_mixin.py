from odoo import Command, api, fields, models
from odoo.exceptions import UserError

PRODUCT_PARAM = 'l10n_es_envases.product_id'
SKIP_KEY = 'l10n_es_envases_skip'
# Context keys of the modules that add automatic lines this way (l10n_es_ecotasa, l10n_es_envases): while one of
# them writes its own lines, no module recomputes (the automatic lines of one never change the lines of the other).
SKIP_KEYS = ('l10n_es_ecotasa_skip', 'l10n_es_envases_skip')


def skip_recompute(env):
    return any(env.context.get(key) for key in SKIP_KEYS)
# Automatic lines of this module and of the ones that work the same way (l10n_es_ecotasa): they all go after the
# last line typed by the user, so that each module computes the same sequences whatever the order they run in.
AUTO_LINE_FIELDS = ('is_envases_line', 'is_ecotasa_line')


def envases_total_field():
    return fields.Monetary(
        string='Packaging contribution', compute='_compute_envases_amount_total', currency_field='currency_id',
        help="Packaging contribution of the product lines of the document.")


def envases_line_fields():
    """(envases_amount_unit, envases_amount) of a document line."""
    return (
        fields.Monetary(string='Packaging / unit', compute='_compute_envases_amount', store=True,
                        currency_field='currency_id', help="Packaging contribution of each unit of the line."),
        fields.Monetary(string='Packaging', compute='_compute_envases_amount', store=True,
                        currency_field='currency_id', help="Packaging contribution of the line."),
    )


def is_auto_line(line):
    return any(name in line._fields and line[name] for name in AUTO_LINE_FIELDS)


class L10nEsEnvasesMixin(models.AbstractModel):
    """Packaging contribution lines of a document (sale order or customer invoice).

    The lines of the packaging product are computed from the product lines, grouped by
    (category, taxes[, sale order line]), and replace the ones the document has. What changes between
    documents goes in the ``_l10n_es_envases_*`` hooks, implemented by sale.order and account.move.
    """
    _name = 'l10n_es_envases.mixin'
    _description = 'Packaging document'

    # envases_amount_total (Monetary) is declared in each document: an abstract model has no currency_id.

    # ------------------------------------------------------------------
    # Hooks (implemented by each document)
    # ------------------------------------------------------------------
    def _l10n_es_envases_lines_field(self):
        """Name of the One2many of document lines."""
        raise NotImplementedError

    def _l10n_es_envases_trigger_fields(self):
        """Fields that, when written, trigger the recompute."""
        return {'partner_id', 'partner_shipping_id', 'currency_id', 'company_id', 'fiscal_position_id'}

    def _l10n_es_envases_is_editable(self):
        """The packaging lines are only recomputed while the document can still change."""
        raise NotImplementedError

    def _l10n_es_envases_is_customer_document(self):
        return True

    def _l10n_es_envases_rate_date(self):
        raise NotImplementedError

    def _l10n_es_envases_line_quantity(self, line):
        """Quantity of a document line, in the unit of measure of the line."""
        raise NotImplementedError

    def _l10n_es_envases_extra_key(self, line, category):
        """Extra grouping key (the invoice uses it to link the sale order line). None by default."""
        return None

    def _l10n_es_envases_prepare_line_vals(self, vals, quantity, extra_key):
        """Complete the values of a packaging line (quantity, extra key) with the fields of the line model."""
        raise NotImplementedError

    def _l10n_es_envases_line_commands(self, old_lines, vals_list):
        """Commands that replace ``old_lines`` by the lines of ``vals_list``. By default, delete and create."""
        return [Command.delete(line.id) for line in old_lines] + [Command.create(vals) for vals in vals_list]

    # ------------------------------------------------------------------
    # Common logic
    # ------------------------------------------------------------------
    @api.model
    def _l10n_es_envases_get_product(self):
        """Packaging product of the instance: the parameter or, if it is missing, the one of the module."""
        product = self.env['product.product']
        product_id = self.env['ir.config_parameter'].sudo().get_int(PRODUCT_PARAM)
        if product_id:
            product = product.sudo().browse(product_id).exists()
        if not product:
            product = self.env.ref('l10n_es_envases.product_envases', raise_if_not_found=False) or product
        if not product:
            raise UserError(self.env._(
                "There is no packaging contribution product: choose one in Invoicing > Settings > Packaging."))
        return product

    def _l10n_es_envases_delivery_country(self):
        self.ensure_one()
        return self.partner_shipping_id.country_id or self.partner_id.country_id

    def _l10n_es_envases_applies(self):
        """Spanish company, delivery in Spain and (invoices) a customer invoice or refund."""
        self.ensure_one()
        return (
            self.company_id.country_id.code == 'ES'
            and self._l10n_es_envases_delivery_country().code == 'ES'
            and self._l10n_es_envases_is_customer_document()
        )

    def _l10n_es_envases_lines(self):
        return self[self._l10n_es_envases_lines_field()]

    def _l10n_es_envases_product_lines(self):
        """Product lines that may carry packaging."""
        return self._l10n_es_envases_lines().filtered(
            lambda l: l._l10n_es_envases_is_product_line() and not l.is_envases_line
            and l.product_id._l10n_es_envases_lines())

    def _l10n_es_envases_convert(self, amount, date):
        """EUR → currency of the document, at the date of the rate."""
        eur = self.env.ref('base.EUR')
        if self.currency_id == eur or not amount:
            return amount
        return eur._convert(amount, self.currency_id, self.company_id, date, round=False)

    def _l10n_es_envases_groups(self):
        """{(category, taxes, extra_key): {'units', 'weight'}} of the product lines of the document."""
        self.ensure_one()
        date = self._l10n_es_envases_rate_date()
        groups = {}
        for line in self._l10n_es_envases_product_lines():
            product = line.product_id
            quantity = line.product_uom_id._compute_quantity(
                self._l10n_es_envases_line_quantity(line), product.uom_id, round=False)
            for category, values in product._l10n_es_envases_breakdown(date).items():
                key = (category, line.tax_ids.sorted('id'), self._l10n_es_envases_extra_key(line, category))
                group = groups.setdefault(key, {'units': 0.0, 'weight': 0.0})
                group['units'] += quantity * values['units']
                group['weight'] += quantity * values['weight']
        return groups

    def _l10n_es_envases_line_name(self, category):
        kind = self.env._('kg') if category.calc_type == 'weight' else self.env._('units')
        return self.env._("Packaging contribution – %(category)s (%(kind)s)", category=category.name, kind=kind)

    def _l10n_es_envases_new_lines_vals(self):
        """Values of the packaging lines the document must have."""
        self.ensure_one()
        if not self._l10n_es_envases_applies():
            return []
        groups = self._l10n_es_envases_groups()
        if not groups:
            return []
        envases_product = self._l10n_es_envases_get_product()
        date = self._l10n_es_envases_rate_date()
        user_lines = self._l10n_es_envases_lines().filtered(lambda l: not is_auto_line(l))
        # After the ecotasa lines of the same base sequence, if l10n_es_ecotasa is installed.
        sequence = max(user_lines.mapped('sequence'), default=0) + 50
        vals_list = []
        ordered = sorted(groups.items(), key=lambda item: (
            item[0][0].packaging_class, item[0][0].material, item[0][0].id, item[0][1].ids))
        for (category, taxes, extra_key), group in ordered:
            quantity = group['weight'] if category.calc_type == 'weight' else group['units']
            if not quantity:
                continue
            sequence += 1
            vals = {
                'product_id': envases_product.id,
                'name': self._l10n_es_envases_line_name(category),
                'price_unit': self._l10n_es_envases_convert(category.sudo()._get_rate(date), date),
                'tax_ids': [Command.set(taxes.ids)],
                'sequence': sequence,
                'discount': 0.0,
                'is_envases_line': True,
                'envases_category_id': category.id,
                'envases_units': group['units'],
                'envases_weight': group['weight'],
            }
            vals_list.append(self._l10n_es_envases_prepare_line_vals(vals, quantity, extra_key))
        return vals_list

    def _l10n_es_envases_recompute(self):
        """Replace the packaging lines by the ones computed from the product lines, in one write per document."""
        for document in self.with_context(**{SKIP_KEY: True}):
            if not document._l10n_es_envases_is_editable():
                continue
            old_lines = document._l10n_es_envases_lines().filtered('is_envases_line')
            commands = document._l10n_es_envases_line_commands(
                old_lines, document._l10n_es_envases_new_lines_vals())
            if commands:
                document.write({document._l10n_es_envases_lines_field(): commands})
            # Informative amounts of the product lines (the rates may have changed).
            document._l10n_es_envases_lines()._compute_envases_amount()
        return True

    def _l10n_es_envases_must_recompute(self, vals):
        return not skip_recompute(self.env) and bool(set(vals) & self._l10n_es_envases_trigger_fields())

    def action_l10n_es_envases_recompute(self):
        self._l10n_es_envases_recompute()
        return True

    def _compute_envases_amount_total(self):
        for document in self:
            document.envases_amount_total = sum(document._l10n_es_envases_lines().mapped('envases_amount'))


class L10nEsEnvasesLineMixin(models.AbstractModel):
    """Fields of the packaging contribution on the document lines (sale order lines and invoice lines)."""
    _name = 'l10n_es_envases.line.mixin'
    _description = 'Packaging document line'

    is_envases_line = fields.Boolean(string='Packaging line', readonly=True, copy=False)
    envases_category_id = fields.Many2one('l10n_es_envases.category', string='Packaging category', readonly=True,
                                          copy=False, index='btree_not_null')
    envases_units = fields.Float(string='Packaging units', digits='Product Unit', readonly=True, copy=False)
    envases_weight = fields.Float(string='Packaging kg', digits='Stock Weight', readonly=True, copy=False)
    # envases_amount_unit and envases_amount (Monetary) are declared in each line model (envases_line_fields).

    def _l10n_es_envases_document(self):
        raise NotImplementedError

    def _l10n_es_envases_is_product_line(self):
        """Line of a product (not a section, note, down payment, tax...)."""
        raise NotImplementedError

    def _compute_envases_amount(self):
        for line in self:
            document = line._l10n_es_envases_document()
            amount_unit = 0.0
            if (document and line.product_id and line._l10n_es_envases_is_product_line()
                    and not line.is_envases_line and document._l10n_es_envases_applies()):
                product = line.product_id
                date = document._l10n_es_envases_rate_date()
                try:
                    breakdown = product._l10n_es_envases_breakdown(date)
                except UserError:
                    # Without a rate the recompute of the document raises; the informative amount stays at 0.
                    breakdown = {}
                amount = sum(values['amount'] for values in breakdown.values())
                if amount:
                    factor = line.product_uom_id._compute_quantity(1.0, product.uom_id, round=False) \
                        if line.product_uom_id else 1.0
                    amount_unit = document._l10n_es_envases_convert(amount * factor, date)
            line.envases_amount_unit = amount_unit
            line.envases_amount = amount_unit * (document._l10n_es_envases_line_quantity(line) if document else 0.0)
