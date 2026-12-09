from datetime import date, datetime

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.sale.tests.common import TestSaleCommon


@tagged('post_install', '-at_install')
class TestEcotasa(TestSaleCommon):

    @classmethod
    @AccountTestInvoicingCommon.setup_country('es')
    def setUpClass(cls):
        super().setUpClass()
        cls.tax = cls.company_data['default_tax_sale']
        cls.ecotasa = cls.env.ref('l10n_es_ecotasa.product_ecotasa')
        cls.ecotasa.property_account_income_id = cls.company_data['default_account_revenue']
        Category = cls.env['l10n_es_ecotasa.category']
        cls.cat5 = Category.create({
            'name': 'Small equipment', 'code': '5', 'channel': 'domestic', 'calc_type': 'unit',
            'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.50})],
        })
        cls.cat3 = Category.create({
            'name': 'Lamps', 'code': '3', 'channel': 'domestic', 'calc_type': 'unit',
            'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.20})],
        })
        cls.cat4 = Category.create({
            'name': 'Large equipment', 'code': '4', 'channel': 'professional', 'calc_type': 'weight',
            'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.30})],
        })
        # Luminaire of cat. 5 and its lamp, sold apart, of cat. 3
        cls.luminaire = cls._create_product(
            name='Luminaire', type='consu', list_price=100.0, taxes_id=[Command.set(cls.tax.ids)],
            invoice_policy='order')
        cls.luminaire.product_tmpl_id.ecotasa_category_id = cls.cat5
        cls.lamp = cls._create_product(
            name='Lamp', type='consu', list_price=5.0, taxes_id=[Command.set(cls.tax.ids)], invoice_policy='order')
        cls.lamp.product_tmpl_id.ecotasa_category_id = cls.cat3
        cls.big_luminaire = cls._create_product(
            name='Big luminaire', type='consu', list_price=300.0, weight=2.5,
            taxes_id=[Command.set(cls.tax.ids)], invoice_policy='order')
        cls.big_luminaire.product_tmpl_id.ecotasa_category_id = cls.cat4
        cls.spain = cls.env.ref('base.es')
        cls.company = cls.company_data['company']
        cls.company.l10n_es_ecotasa_rii_aee = 'RII-AEE 0001'
        # With a VAT number: the ecotasa goes as separate lines (automatic mode).
        cls.partner_es = cls.env['res.partner'].create({
            'name': 'Cliente Murcia', 'country_id': cls.spain.id, 'vat': 'ESA12345674'})
        cls.partner_fr = cls.env['res.partner'].create({'name': 'Client Lyon', 'country_id': cls.env.ref('base.fr').id})

    def _create_order(self, partner=None, lines=None, date_order=None):
        return self.env['sale.order'].create({
            'partner_id': (partner or self.partner_es).id,
            'date_order': date_order or datetime(2024, 6, 1, 10, 0),
            'order_line': [
                Command.create({'product_id': product.id, 'product_uom_qty': qty})
                for product, qty in (lines or [(self.luminaire, 10), (self.lamp, 20)])
            ],
        })

    def _declaration(self, moves):
        return self.env['l10n_es_ecotasa.declaration.line'].search([('move_id', 'in', moves.ids)])

    def _ecotasa_lines(self, document):
        return document._l10n_es_ecotasa_lines().filtered('is_ecotasa_line').sorted('sequence')

    def test_01_product_and_parameter(self):
        param = self.env['ir.config_parameter'].sudo().get_int('l10n_es_ecotasa.product_id')
        self.assertEqual(param, self.ecotasa.id)
        self.assertEqual(self.ecotasa.type, 'service')
        self.assertFalse(self.ecotasa.company_id)
        self.assertFalse(self.ecotasa.taxes_id)
        self.assertEqual(self.env['sale.order']._l10n_es_ecotasa_get_product(), self.ecotasa)

    def test_02_sale_order_lines(self):
        order = self._create_order()
        lines = self._ecotasa_lines(order)
        self.assertRecordValues(lines, [
            {'product_id': self.ecotasa.id, 'ecotasa_category_id': self.cat3.id, 'product_uom_qty': 20,
             'price_unit': 0.20, 'price_subtotal': 4.0, 'ecotasa_units': 20},
            {'product_id': self.ecotasa.id, 'ecotasa_category_id': self.cat5.id, 'product_uom_qty': 10,
             'price_unit': 0.50, 'price_subtotal': 5.0, 'ecotasa_units': 10},
        ])
        self.assertEqual(lines.tax_ids, self.tax)
        product_line = order.order_line.filtered(lambda l: l.product_id == self.luminaire)
        self.assertTrue(all(line.sequence > product_line.sequence for line in lines), "Ecotasa goes at the end")
        self.assertEqual(lines.mapped('technical_price_unit'), lines.mapped('price_unit'))
        self.assertAlmostEqual(product_line.ecotasa_amount_unit, 0.50)
        self.assertAlmostEqual(product_line.ecotasa_amount, 5.0)
        self.assertAlmostEqual(order.ecotasa_amount_total, 9.0)
        self.assertNotIn('Ecotasa', product_line.name, "The ecotasa is not written in the description")

        order.write({'order_line': [Command.update(product_line.id, {'product_uom_qty': 4})]})
        lines = self._ecotasa_lines(order)
        self.assertEqual(lines.mapped('product_uom_qty'), [20, 4])
        self.assertEqual(len(order.order_line), 4, "Recomputed without duplicates")

    def test_02b_deleted_line_comes_back(self):
        order = self._create_order()
        order.write({'order_line': [Command.delete(self._ecotasa_lines(order)[0].id)]})
        self.assertEqual(len(self._ecotasa_lines(order)), 2)

    def test_03_weight_category(self):
        order = self._create_order(lines=[(self.big_luminaire, 3)])
        line = self._ecotasa_lines(order)
        self.assertRecordValues(line, [{
            'ecotasa_category_id': self.cat4.id, 'product_uom_qty': 7.5, 'price_unit': 0.30, 'ecotasa_weight': 7.5,
            'ecotasa_units': 3,
        }])
        self.assertIn('(kg)', line.name)

    def test_04_two_categories_and_taxes(self):
        tax_10 = self.tax.copy({'name': 'IVA 10%', 'amount': 10.0})
        order = self._create_order(lines=[(self.luminaire, 1), (self.luminaire, 1)])
        order.order_line.filtered(lambda l: l.product_id == self.luminaire)[1].tax_ids = tax_10
        order.action_l10n_es_ecotasa_recompute()
        lines = self._ecotasa_lines(order)
        self.assertEqual(len(lines), 2, "One category × two sets of taxes")
        self.assertEqual(set(lines.mapped('tax_ids').ids), {self.tax.id, tax_10.id})

    def test_05_delivery_outside_spain(self):
        self.partner_fr.l10n_es_ecotasa_invoice_mode = 'line'
        order = self._create_order(partner=self.partner_fr)
        self.assertFalse(self._ecotasa_lines(order))
        self.assertFalse(any(order.order_line.mapped('ecotasa_amount_unit')))
        address_es = self.env['res.partner'].create({
            'name': 'Almacén Cartagena', 'parent_id': self.partner_fr.id, 'type': 'delivery', 'country_id': self.spain.id})
        order.partner_shipping_id = address_es
        self.assertEqual(len(self._ecotasa_lines(order)), 2)
        order.partner_shipping_id = self.partner_fr
        self.assertFalse(self._ecotasa_lines(order))

    def test_06_rates_by_date(self):
        self.cat5.rate_ids = [Command.create({'date_from': date(2025, 1, 1), 'amount': 0.60})]
        old = self._create_order(date_order=datetime(2024, 12, 31, 10, 0))
        new = self._create_order(date_order=datetime(2025, 1, 2, 10, 0))
        self.assertEqual(self._ecotasa_lines(old).filtered(lambda l: l.ecotasa_category_id == self.cat5).price_unit, 0.50)
        self.assertEqual(self._ecotasa_lines(new).filtered(lambda l: l.ecotasa_category_id == self.cat5).price_unit, 0.60)
        with self.assertRaises(UserError):
            self._create_order(date_order=datetime(2019, 12, 31, 10, 0))

    def test_07_partial_invoicing(self):
        (self.luminaire | self.lamp).invoice_policy = 'delivery'
        order = self._create_order()
        order.action_confirm()
        product_line = order.order_line.filtered(lambda l: l.product_id == self.luminaire)
        lamp_line = order.order_line.filtered(lambda l: l.product_id == self.lamp)
        product_line.qty_delivered = 4
        lamp_line.qty_delivered = 8
        invoice = order._create_invoices()
        lines = self._ecotasa_lines(invoice)
        self.assertRecordValues(lines, [
            {'ecotasa_category_id': self.cat3.id, 'quantity': 8, 'price_unit': 0.20},
            {'ecotasa_category_id': self.cat5.id, 'quantity': 4, 'price_unit': 0.50},
        ])
        self.assertEqual(lines.sale_line_ids, self._ecotasa_lines(order))
        self.assertEqual(lines.tax_ids, self.tax)
        invoice.action_post()
        so_lines = self._ecotasa_lines(order)
        self.assertEqual(so_lines.mapped('qty_invoiced'), [8, 4])

        product_line.qty_delivered = 10
        lamp_line.qty_delivered = 20
        invoice2 = order._create_invoices()
        self.assertEqual(self._ecotasa_lines(invoice2).mapped('quantity'), [12, 6])
        invoice2.action_post()
        self.assertEqual(so_lines.mapped('qty_to_invoice'), [0, 0])
        self.assertEqual(order.invoice_status, 'invoiced')

    def test_07b_full_invoicing(self):
        order = self._create_order()
        order.action_confirm()
        invoice = order._create_invoices()
        self.assertEqual(len(invoice.invoice_line_ids), 4, "The sale order ecotasa lines are not copied")
        invoice.action_post()
        self.assertEqual(self._ecotasa_lines(order).mapped('qty_to_invoice'), [0, 0])

    def test_07c_direct_invoice(self):
        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=self.luminaire | self.lamp)
        lines = self._ecotasa_lines(invoice)
        self.assertEqual(len(lines), 2)
        self.assertFalse(lines.sale_line_ids)
        self.assertAlmostEqual(invoice.invoice_line_ids.filtered(lambda l: l.product_id == self.luminaire).ecotasa_amount_unit, 0.50)

    def test_08_refund(self):
        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=self.luminaire | self.lamp, post=True)
        self.cat5.rate_ids = [Command.create({'date_from': date(2025, 1, 1), 'amount': 0.60})]
        refund = invoice._reverse_moves([{'invoice_date': date(2025, 2, 1)}])
        self.assertEqual(self._ecotasa_lines(refund).filtered(lambda l: l.ecotasa_category_id == self.cat5).price_unit,
                         0.50, "The refund uses the rate of the original invoice")
        refund.action_post()
        declaration = self._declaration(invoice | refund)
        self.assertEqual(len(declaration), 4)
        self.assertEqual(sum(declaration.mapped('units')), 0)
        self.assertAlmostEqual(sum(declaration.mapped('amount')), 0)
        self.assertEqual(sorted(declaration.filtered(lambda l: l.move_id == refund).mapped('units')), [-1, -1])
        refund.button_draft()
        self.assertEqual(len(self._declaration(invoice | refund)), 2, "Reset to draft: out of the declaration")

    def test_09_no_recompute_when_locked_or_posted(self):
        order = self._create_order()
        order.action_confirm()
        order.action_lock()
        before = self._ecotasa_lines(order)
        order.write({'order_line': [Command.create({'product_id': self.luminaire.id, 'product_uom_qty': 5})]})
        self.assertEqual(self._ecotasa_lines(order), before)
        self.assertEqual(before.filtered(lambda l: l.ecotasa_category_id == self.cat5).product_uom_qty, 10)

        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=self.luminaire, post=True)
        posted_lines = self._ecotasa_lines(invoice)
        invoice.action_l10n_es_ecotasa_recompute()
        self.assertEqual(self._ecotasa_lines(invoice), posted_lines)

    def test_09b_post_recomputes(self):
        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=self.luminaire)
        self.cat5.rate_ids[0].amount = 0.70
        invoice.action_post()
        self.assertEqual(self._ecotasa_lines(invoice).filtered(lambda l: l.ecotasa_category_id == self.cat5).price_unit, 0.70)

    def test_10_instance_setting(self):
        other = self._create_product(name='Contribución RAEE', type='service', list_price=0.0)
        settings = self.env['res.config.settings'].with_company(self.company).create({
            'l10n_es_ecotasa_product_id': other.id, 'l10n_es_ecotasa_rii_aee': '1234'})
        settings.execute()
        order = self._create_order()
        self.assertEqual(self._ecotasa_lines(order).product_id, other)
        self.assertEqual(self.company.l10n_es_ecotasa_rii_aee, '1234', "The RII-AEE number is per company")
        self.assertFalse(self.env['ir.config_parameter'].sudo().get_str('l10n_es_ecotasa.rii_aee'))

    def test_11_pdf(self):
        self.company.l10n_es_ecotasa_rii_aee = 'RII-AEE 9999'
        order = self._create_order()
        html = str(self.env['ir.actions.report']._render_qweb_html('sale.action_report_saleorder', order.ids)[0])
        self.assertIn('o_ecotasa_included', html)
        self.assertIn('RII-AEE 9999', html)
        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=self.luminaire, post=True)
        html = str(self.env['ir.actions.report']._render_qweb_html('account.account_invoices', invoice.ids)[0])
        self.assertIn('o_ecotasa_included', html)
        self.assertIn('RII-AEE 9999', html)

    def test_12_weight_required(self):
        product = self._create_product(name='No weight', type='consu')
        with self.assertRaises(ValidationError):
            product.product_tmpl_id.ecotasa_category_id = self.cat4

    def test_13_form(self):
        """The order form keeps the ecotasa lines in sync when saved from the UI."""
        with Form(self.env['sale.order']) as form:
            form.partner_id = self.partner_es
            with form.order_line.new() as line:
                line.product_id = self.luminaire
                line.product_uom_qty = 2
        order = form.record
        self.assertEqual(self._ecotasa_lines(order).mapped('product_uom_qty'), [2])

    def test_14_variant_type(self):
        """The ecotasa type of the variant wins over the one of the product."""
        size = self.env['product.attribute'].create({
            'name': 'Size', 'value_ids': [Command.create({'name': 'S'}), Command.create({'name': 'L'})]})
        template = self.env['product.template'].create({
            'name': 'Downlight', 'type': 'consu', 'list_price': 20.0, 'taxes_id': [Command.set(self.tax.ids)],
            'ecotasa_category_id': self.cat5.id,
            'attribute_line_ids': [Command.create({'attribute_id': size.id, 'value_ids': [Command.set(size.value_ids.ids)]})],
        })
        variants = template.product_variant_ids
        small = variants.filtered(lambda v: v.product_template_attribute_value_ids.name == 'S')
        large = variants - small
        with self.assertRaises(ValidationError):
            large.ecotasa_variant_category_id = self.cat4
        large.write({'ecotasa_variant_category_id': self.cat4.id, 'weight': 3.0})
        self.assertEqual(small._l10n_es_ecotasa_categories(), self.cat5)
        self.assertEqual(large._l10n_es_ecotasa_categories(), self.cat4)
        order = self._create_order(lines=[(small, 2), (large, 1)])
        self.assertRecordValues(self._ecotasa_lines(order), [
            {'ecotasa_category_id': self.cat4.id, 'product_uom_qty': 3.0, 'price_unit': 0.30},
            {'ecotasa_category_id': self.cat5.id, 'product_uom_qty': 2, 'price_unit': 0.50},
        ])
        large.ecotasa_variant_category_id = False
        order.action_l10n_es_ecotasa_recompute()
        self.assertRecordValues(self._ecotasa_lines(order), [
            {'ecotasa_category_id': self.cat5.id, 'product_uom_qty': 3},
        ])

    def test_15_no_type(self):
        product = self._create_product(name='Cable', type='consu', list_price=1.0)
        order = self._create_order(lines=[(product, 5)])
        self.assertFalse(self._ecotasa_lines(order))
        self.assertFalse(product._l10n_es_ecotasa_breakdown(date(2024, 6, 1)))

    def test_15b_service_without_ecotasa(self):
        """A service never carries ecotasa, even if it kept a type from when it was a good."""
        product = self._create_product(name='Installation', type='consu', list_price=50.0,
                                       taxes_id=[Command.set(self.tax.ids)])
        product.product_tmpl_id.ecotasa_category_id = self.cat5
        product.product_tmpl_id.type = 'service'
        self.assertFalse(product._l10n_es_ecotasa_categories())
        order = self._create_order(lines=[(product, 2), (self.luminaire, 1)])
        self.assertRecordValues(self._ecotasa_lines(order), [{'ecotasa_category_id': self.cat5.id, 'product_uom_qty': 1}])
        self.assertFalse(order.order_line.filtered(lambda l: l.product_id == product).ecotasa_amount_unit)

    def _battery_category(self):
        return self.env['l10n_es_ecotasa.category'].create({
            'name': 'Portable batteries', 'code': 'P1', 'flow': 'batteries', 'channel': 'domestic',
            'calc_type': 'unit', 'ler_code': '20 01 34',
            'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.05})],
        })

    def test_16_batteries(self):
        """A product with WEEE and batteries gets one ecotasa line per flow, and the declaration splits them."""
        cat_bat = self._battery_category()
        self.assertEqual(cat_bat.ler_code, '20 01 34')
        emergency = self._create_product(
            name='Emergency luminaire', type='consu', list_price=40.0, taxes_id=[Command.set(self.tax.ids)],
            invoice_policy='order')
        emergency.product_tmpl_id.write({'ecotasa_category_id': self.cat5.id, 'ecotasa_battery_category_id': cat_bat.id})
        self.assertEqual(emergency._l10n_es_ecotasa_categories(), self.cat5 | cat_bat)
        order = self._create_order(lines=[(emergency, 10)])
        lines = self._ecotasa_lines(order)
        self.assertRecordValues(lines, [
            {'ecotasa_category_id': self.cat5.id, 'product_uom_qty': 10, 'price_unit': 0.50},
            {'ecotasa_category_id': cat_bat.id, 'product_uom_qty': 10, 'price_unit': 0.05},
        ])
        self.assertIn('RAEE', lines[0].name)
        self.assertIn('batteries', lines[1].name)
        self.assertAlmostEqual(order.order_line.filtered(lambda l: l.product_id == emergency).ecotasa_amount_unit, 0.55)
        order.action_confirm()
        invoice = order._create_invoices()
        invoice.action_post()
        declaration = self._declaration(invoice).sorted(lambda l: l.flow != 'raee')
        self.assertEqual(declaration.mapped('flow'), ['raee', 'batteries'])
        self.assertEqual(declaration.mapped('units'), [10, 10])
        self.assertEqual(set(declaration.mapped('destination')), {'es'})

    def test_17_battery_flow_and_variant(self):
        cat_bat = self._battery_category()
        cat_bat2 = cat_bat.copy({'code': 'P2', 'name': 'Industrial batteries', 'channel': 'professional',
                                 'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.08})]})
        product = self._create_product(name='Solar light', type='consu', list_price=30.0)
        with self.assertRaises(ValidationError):
            product.product_tmpl_id.ecotasa_battery_category_id = self.cat5
        with self.assertRaises(ValidationError):
            product.product_tmpl_id.ecotasa_category_id = cat_bat
        with self.assertRaises(ValidationError):
            product.ecotasa_variant_battery_category_id = self.cat3
        product.product_tmpl_id.ecotasa_battery_category_id = cat_bat
        self.assertEqual(product._l10n_es_ecotasa_categories(), cat_bat, "Only batteries, no WEEE type")
        product.ecotasa_variant_battery_category_id = cat_bat2
        self.assertEqual(product._l10n_es_ecotasa_categories(), cat_bat2, "The variant wins")
        order = self._create_order(lines=[(product, 3)])
        self.assertRecordValues(self._ecotasa_lines(order), [{'ecotasa_category_id': cat_bat2.id, 'product_uom_qty': 3}])

    def test_18_mode_by_customer(self):
        """Without a VAT number (final buyer) the ecotasa is included in the price, but it is declared."""
        consumer = self.env['res.partner'].create({'name': 'Particular', 'country_id': self.spain.id})
        order = self._create_order(partner=consumer)
        self.assertFalse(order.ecotasa_separate_line)
        self.assertFalse(self._ecotasa_lines(order), "RD 110/2015 art. 7.4: not on the invoice of a final buyer")
        html = str(self.env['ir.actions.report']._render_qweb_html('sale.action_report_saleorder', order.ids)[0])
        self.assertNotIn('o_ecotasa_included', html)

        consumer.l10n_es_ecotasa_invoice_mode = 'line'
        order.action_l10n_es_ecotasa_recompute()
        self.assertEqual(len(self._ecotasa_lines(order)), 2, "Chosen in the customer: separate lines")
        self.partner_es.l10n_es_ecotasa_invoice_mode = 'included'
        self.assertFalse(self._ecotasa_lines(self._create_order()), "Chosen in the customer: included")

        consumer.l10n_es_ecotasa_invoice_mode = 'auto'
        contact = self.env['res.partner'].create({'name': 'Contacto', 'parent_id': consumer.id})
        self.assertEqual(contact.l10n_es_ecotasa_invoice_mode, 'auto', "Commercial field, synced from the company")
        invoice = self.init_invoice('out_invoice', partner=consumer, invoice_date='2024-06-01',
                                    products=self.luminaire, post=True)
        self.assertFalse(self._ecotasa_lines(invoice))
        self.assertRecordValues(self._declaration(invoice), [
            {'category_id': self.cat5.id, 'units': 1, 'amount': 0.50, 'destination': 'es', 'separate_line': False}])

    def test_19_rii_aee_required(self):
        """RD 110/2015 art. 9: no invoice with WEEE delivered in Spain without the RII-AEE number."""
        self.company.l10n_es_ecotasa_rii_aee = False
        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=self.luminaire)
        with self.assertRaises(UserError):
            invoice.action_post()
        export = self.init_invoice('out_invoice', partner=self.partner_fr, invoice_date='2024-06-01',
                                   products=self.luminaire, post=True)
        self.assertEqual(export.state, 'posted', "Out of Spain it is not required")
        self.company.l10n_es_ecotasa_rii_aee = 'RII-AEE 0001'
        invoice.action_post()
        self.assertEqual(invoice.state, 'posted')

    def test_20_net_weight_and_batteries(self):
        """Net WEEE weight and batteries per unit, with the weight of the product when they are empty."""
        cat_bat_kg = self.env['l10n_es_ecotasa.category'].create({
            'name': 'Portable batteries per kg', 'code': 'P9', 'flow': 'batteries', 'battery_type': 'portable',
            'channel': 'domestic', 'calc_type': 'weight',
            'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 1.0})],
        })
        product = self._create_product(name='Emergency big', type='consu', list_price=200.0, weight=3.0,
                                       taxes_id=[Command.set(self.tax.ids)])
        product.product_tmpl_id.write({
            'ecotasa_category_id': self.cat4.id, 'ecotasa_battery_category_id': cat_bat_kg.id})
        quantities = product._l10n_es_ecotasa_quantities()
        self.assertEqual(quantities[self.cat4], {'units': 1.0, 'weight': 3.0}, "Empty: weight of the product")
        self.assertEqual(quantities[cat_bat_kg], {'units': 1.0, 'weight': 3.0}, "Empty: weight of the product")

        product.product_tmpl_id.write({
            'ecotasa_net_weight': 2.0, 'ecotasa_battery_qty': 2, 'ecotasa_battery_weight': 0.1})
        self.assertEqual(product.ecotasa_net_weight, 2.0, "Template values go to the variant")
        order = self._create_order(lines=[(product, 10)])
        self.assertRecordValues(self._ecotasa_lines(order), [
            {'ecotasa_category_id': self.cat4.id, 'product_uom_qty': 20.0, 'price_unit': 0.30, 'ecotasa_units': 10},
            {'ecotasa_category_id': cat_bat_kg.id, 'product_uom_qty': 2.0, 'price_unit': 1.0, 'ecotasa_units': 20},
        ])
        template = self.env['product.template'].create({
            'name': 'Created with data', 'type': 'consu', 'ecotasa_net_weight': 1.5, 'ecotasa_battery_qty': 3})
        self.assertEqual(template.product_variant_id.ecotasa_net_weight, 1.5)
        self.assertEqual(template.product_variant_id.ecotasa_battery_qty, 3)
        with self.assertRaises(ValidationError):
            template.ecotasa_battery_qty = -1

    def test_21_declaration_out_of_spain(self):
        """Deliveries outside Spain have no ecotasa but are declared, as exported (annex VI)."""
        partner_us = self.env['res.partner'].create({'name': 'US customer', 'country_id': self.env.ref('base.us').id})
        eu = self.init_invoice('out_invoice', partner=self.partner_fr, invoice_date='2024-06-01',
                               products=self.luminaire, post=True)
        export = self.init_invoice('out_invoice', partner=partner_us, invoice_date='2024-06-01',
                                   products=self.luminaire | self.big_luminaire, post=True)
        self.assertFalse(self._ecotasa_lines(eu) | self._ecotasa_lines(export))
        self.assertRecordValues(self._declaration(eu), [
            {'destination': 'eu', 'units': 1, 'amount': 0.0, 'country_id': self.env.ref('base.fr').id}])
        declaration = self._declaration(export).sorted(lambda l: l.category_id.code)
        self.assertRecordValues(declaration, [
            {'destination': 'export', 'category_id': self.cat4.id, 'units': 1, 'weight': 2.5, 'amount': 0.0},
            {'destination': 'export', 'category_id': self.cat5.id, 'units': 1, 'weight': 0.0, 'amount': 0.0},
        ])

    def test_22_confirmed_order(self):
        """A confirmed order keeps its ecotasa lines up to date, without losing what was invoiced."""
        order = self._create_order()
        order.action_confirm()
        lines = self._ecotasa_lines(order)
        invoice = order._create_invoices()
        invoice.action_post()
        order.write({'order_line': [Command.create({'product_id': self.luminaire.id, 'product_uom_qty': 5})]})
        self.assertEqual(self._ecotasa_lines(order), lines, "Same lines, updated in place")
        self.assertEqual(lines.mapped('product_uom_qty'), [20, 15])
        self.assertEqual(lines.mapped('price_unit'), [0.20, 0.50])
        cat5_line = lines.filtered(lambda l: l.ecotasa_category_id == self.cat5)
        self.assertEqual(cat5_line.qty_to_invoice, 5)
        invoice2 = order._create_invoices()
        self.assertRecordValues(self._ecotasa_lines(invoice2), [
            {'ecotasa_category_id': self.cat5.id, 'quantity': 5, 'sale_line_ids': cat5_line.ids}])
        invoice2.action_post()
        self.assertEqual(order.invoice_status, 'invoiced')
