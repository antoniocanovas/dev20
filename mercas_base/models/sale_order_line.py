from odoo import _, api, fields, models

MERCAS_LINES_BUS_NOTIFICATION_TYPE = "mercas_sale_order_lines_updated"


class SaleOrderLine(models.Model):
    _name = "sale.order.line"
    _inherit = ["sale.order.line", "mercas.weighed.line.mixin"]

    _mercas_qty_field = "product_uom_qty"

    box_qty = fields.Integer(
        string="Boxes",
        compute="_compute_box_qty",
        store=True,
        readonly=False,
    )
    box_sale_line_id = fields.Many2one(
        comodel_name="sale.order.line",
        string="Product Line",
        ondelete="cascade",
        copy=False,
        index=True,
    )
    box_product_id = fields.Many2one(
        comodel_name="product.product",
        string="Box",
        compute="_compute_box_product_id",
        store=True,
        readonly=False,
        domain=[("is_box", "=", True)],
    )
    mercas_product_is_box = fields.Boolean(related="product_id.is_box")
    mercas_pallet_box_line = fields.Boolean(
        string="Returnable Pallets Line",
        copy=False,
        help="Line of the returnable pallets of the sale, kept by its pallets.",
    )
    mercas_pallet_line_ids = fields.One2many(
        comodel_name="mercas.sale.pallet.line",
        inverse_name="sale_line_id",
        string="Boxes on Pallets",
    )
    mercas_has_assigned_lot = fields.Boolean(
        compute="_compute_mercas_has_assigned_lot",
        help="Has at least one delivery move line (done or pending) with a "
             "lot assigned: the lot can be corrected, before or after the "
             "order is delivered.",
    )
    product_qty_datetime = fields.Datetime(
        string="Quantity Updated On",
        copy=False,
        help="Date and time the line was created (with its initial "
             "quantity) or, if later, when the quantity was last modified.",
    )

    mercas_quality = fields.Char(
        string="Quality",
        compute="_compute_mercas_classification",
        help="Values of the attributes with the Quality role: of the product "
             "variant, or chosen on the line for goods bought in bulk.",
    )
    mercas_size = fields.Char(
        string="Size",
        compute="_compute_mercas_classification",
        help="Values of the attributes with the Size role: of the product "
             "variant, or chosen on the line for goods bought in bulk.",
    )

    @api.depends(
        "product_id.product_template_attribute_value_ids",
        "product_no_variant_attribute_value_ids",
    )
    def _compute_mercas_classification(self):
        for line in self:
            values = line._mercas_classification_values()
            line.mercas_quality = ", ".join(values["quality"].mapped("name"))
            line.mercas_size = ", ".join(values["size"].mapped("name"))

    def _mercas_classification_values(self):
        """Attribute values of the line by Merca role: {'quality': ptavs,
        'size': ptavs}, from the variant and from the values chosen on the
        line (attributes that never create variants)."""
        self.ensure_one()
        ptavs = (
            self.product_id.product_template_attribute_value_ids
            | self.product_no_variant_attribute_value_ids._origin
        ).sorted(lambda ptav: (ptav.attribute_id.sequence, ptav.product_attribute_value_id.sequence))
        return {
            role: ptavs.filtered(lambda ptav, role=role: ptav.attribute_id.mercas_role == role)
            for role in ("quality", "size")
        }

    def _mercas_net_price(self):
        """Unit price of the line, with its discount."""
        self.ensure_one()
        return self.price_unit * (1.0 - self.discount / 100.0)

    def _mercas_classification_text(self):
        """'Quality · Size' of the line, empty without them."""
        self.ensure_one()
        return " · ".join(part for part in (self.mercas_quality, self.mercas_size) if part)

    @api.depends("move_ids.move_line_ids.state", "move_ids.move_line_ids.lot_id")
    def _compute_mercas_has_assigned_lot(self):
        for line in self:
            line.mercas_has_assigned_lot = bool(
                line.move_ids.move_line_ids.filtered(
                    lambda ml: ml.state != "cancel" and ml.lot_id
                )
            )

    def action_open_lot_change_wizard(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Correct Sale Lot"),
            "res_model": "stock.lot.change.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_sale_line_id": self.id},
        }

    @api.model_create_multi
    def create(self, vals_list):
        now = fields.Datetime.now()
        for vals in vals_list:
            if not vals.get("display_type") and "product_qty_datetime" not in vals:
                vals["product_qty_datetime"] = now
        lines = super().create(vals_list)
        lines._mercas_notify_lines_changed(lines.order_id)
        # A product line added after confirmation needs the same PRODUCTOS/
        # Envases classification that action_confirm applies on first
        # confirm -- otherwise it's left out of both sections.
        trigger_lines = lines.filtered(
            lambda l: not l.display_type and not l.box_sale_line_id
        )
        confirmed_orders = trigger_lines.order_id.filtered(
            lambda o: o.state in ("sale", "done")
        )
        for order in confirmed_orders:
            order._mercas_prepare_box_lines()
        return lines

    @api.depends("product_id", "product_id.uom_ids", "product_id.extra_uom_ids", "product_uom_id", "product_uom_qty")
    def _compute_box_qty(self):
        for line in self:
            if line.product_uom_id and line.product_uom_id in (line.product_id.uom_ids | line.product_id.extra_uom_ids):
                line.box_qty = line.product_uom_qty
            else:
                line.box_qty = line.box_qty

    @api.depends("product_id")
    def _compute_box_product_id(self):
        for line in self:
            if line.display_type or line.box_sale_line_id:
                line.box_product_id = False
            else:
                line.box_product_id = line.product_id.product_tmpl_id.box_product_id

    def _prepare_invoice_line(self, **optional_values):
        vals = super()._prepare_invoice_line(**optional_values)
        if self.lot_id:
            vals["lot_id"] = self.lot_id.id
        vals.update(self._mercas_invoice_weight_vals(vals.get("quantity", 0.0)))
        return vals

    def get_available_lots_for_line(self):
        result = super().get_available_lots_for_line()
        if not result or not result.get("available"):
            return result

        invoiced_lot_ids = set(
            self.env["stock.lot"]
            .search(
                [
                    ("id", "in", [item["id"] for item in result["available"]]),
                    ("invoiced", "=", True),
                ]
            )
            .ids
        )
        if invoiced_lot_ids:
            result["available"] = [
                item
                for item in result["available"]
                if item["id"] not in invoiced_lot_ids
            ]
        return result

    # The sale price of the lot is the base of the price lists (see
    # product.product._price_compute)

    def _get_product_price_context(self):
        context = super()._get_product_price_context()
        if self.lot_id:
            context["mercas_lot_id"] = self.lot_id.id
        return context

    @api.depends("lot_id")
    def _compute_price_unit(self):
        return super()._compute_price_unit()

    @api.depends("lot_id")
    def _compute_discount(self):
        return super()._compute_discount()

    def write(self, vals):
        if "lot_id" in vals and not {"price_unit", "discount"} & set(vals):
            # The lot of a confirmed sale is corrected (stock_lot_change_wizard,
            # restricted lot...): what was sold keeps its price
            confirmed = self.filtered(lambda l: l.order_id.state not in ("draft", "sent"))
            if confirmed:
                fields_to_keep = [self._fields[name] for name in ("price_unit", "technical_price_unit", "discount")]
                with self.env.protecting(fields_to_keep, confirmed):
                    return self._mercas_write(vals)
        return self._mercas_write(vals)

    def _mercas_write(self, vals):
        changed_qty_lines = self.env["sale.order.line"]
        if "product_uom_qty" in vals:
            changed_qty_lines = self.filtered(
                lambda l: l.product_uom_qty != vals["product_uom_qty"]
            )
        result = super().write(vals)
        if {"box_qty", "product_uom_qty", "product_uom_id", "product_id"} & set(vals):
            self._mercas_trim_pallets()
        if changed_qty_lines:
            changed_qty_lines.product_qty_datetime = fields.Datetime.now()
        if "box_qty" in vals or "box_product_id" in vals or "product_id" in vals:
            lines_to_check = self.filtered(lambda l: not l.display_type and not l.box_sale_line_id)
            if lines_to_check:
                # One search for every affected line's box line instead of
                # one per line -- a multi-line update (e.g. a bulk quantity
                # change) would otherwise do N queries here.
                all_box_lines = self.env["sale.order.line"].search(
                    [("box_sale_line_id", "in", lines_to_check.ids)]
                )
                box_lines_by_parent = all_box_lines.grouped("box_sale_line_id")

                to_unlink = self.env["sale.order.line"]
                for line in lines_to_check:
                    box_lines = box_lines_by_parent.get(line)
                    if not box_lines:
                        continue
                    if "box_qty" in vals and line.box_qty == 0:
                        to_unlink |= box_lines
                        continue
                    update = {}
                    if "box_qty" in vals:
                        update["product_uom_qty"] = line.box_qty
                    if ("box_product_id" in vals or "product_id" in vals) and line.box_product_id:
                        update["product_id"] = line.box_product_id.id
                    if update:
                        box_lines.write(update)
                if to_unlink:
                    to_unlink.unlink()

                # A previously box-less line that just got a box_qty/box_product_id
                # (or a product change that gives it one) needs its box line
                # created, same as create() -- write() above only updates lines
                # that already had one.
                confirmed_orders = lines_to_check.order_id.filtered(
                    lambda o: o.state in ("sale", "done")
                )
                for order in confirmed_orders:
                    order._mercas_prepare_box_lines()
        self._mercas_notify_lines_changed(self.order_id)
        return result

    def _mercas_trim_pallets(self):
        """Take off the pallets the boxes a line no longer has, from its last
        pallets."""
        pallet_lines = self.env["mercas.sale.pallet.line"].search([("sale_line_id", "in", self.ids)])
        for line, on_pallets in pallet_lines.grouped("sale_line_id").items():
            excess = sum(on_pallets.mapped("box_qty")) - line.box_qty
            for pallet_line in on_pallets.sorted(
                lambda pl: (pl.pallet_id.sequence, pl.pallet_id.id, pl.id), reverse=True
            ):
                if excess <= 0:
                    break
                take = min(excess, pallet_line.box_qty)
                excess -= take
                if take == pallet_line.box_qty:
                    pallet_line.unlink()
                else:
                    pallet_line.box_qty -= take

    def unlink(self):
        orders = self.order_id
        result = super().unlink()
        self._mercas_notify_lines_changed(orders)
        return result

    def _mercas_notify_lines_changed(self, orders):
        """Notify over the bus anyone who has one of these orders open that
        its lines have changed, so it can offer to reload the view (see
        static/src/js/sale_order_lines_bus_notification.js)."""
        for order in orders:
            self.env["bus.bus"]._sendone(
                self._mercas_lines_bus_channel(order.id),
                MERCAS_LINES_BUS_NOTIFICATION_TYPE,
                {
                    "order_id": order.id,
                    "user_id": self.env.user.id,
                    "user_name": self.env.user.name,
                },
            )

    @api.model
    def _mercas_lines_bus_channel(self, order_id):
        return "mercas_sale_order_lines-%s" % order_id
