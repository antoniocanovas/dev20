from datetime import date, datetime
from unittest import skipUnless

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.modules.module import get_manifest
from odoo.tests import Form, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.sale.tests.common import TestSaleCommon


@tagged('post_install', '-at_install')
class TestEnvases(TestSaleCommon):

    @classmethod
    @AccountTestInvoicingCommon.setup_country('es')
    def setUpClass(cls):
        super().setUpClass()
        cls.tax = cls.company_data['default_tax_sale']
        cls.envases = cls.env.ref('l10n_es_envases.product_envases')
        cls.envases.property_account_income_id = cls.company_data['default_account_revenue']
        Category = cls.env['l10n_es_envases.category']
        cls.paper = Category.create({
            'name': 'Commercial paper', 'code': 'PC-COM', 'material': 'paper', 'packaging_class': 'commercial',
            'calc_type': 'weight', 'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.10})],
        })
        cls.plastic = Category.create({
            'name': 'Domestic plastic', 'code': 'PL-DOM', 'material': 'plastic', 'packaging_class': 'domestic',
            'calc_type': 'weight', 'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.40})],
        })
        cls.pallet = Category.create({
            'name': 'Industrial pallet', 'code': 'MA-IND', 'material': 'wood', 'packaging_class': 'industrial',
            'calc_type': 'unit', 'reusable': True,
            'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.05})],
        })
        cls.luminaire = cls._create_product(
            name='Luminaire', type='consu', list_price=100.0, taxes_id=[Command.set(cls.tax.ids)],
            invoice_policy='order')
        # Packaging type shared by the products: box of 0.5 kg and plastic bag of 0.05 kg (30% recycled) per unit.
        cls.box = cls.env['l10n_es_envases.type'].create({
            'name': 'Small box', 'code': 'BOX-S', 'line_ids': [
                Command.create({'name': 'Box', 'category_id': cls.paper.id, 'weight': 0.5}),
                Command.create({'name': 'Bag', 'category_id': cls.plastic.id, 'weight': 0.05, 'recycled_pct': 30}),
            ]})
        cls.luminaire.product_tmpl_id.envases_type_id = cls.box
        cls.no_packaging = cls._create_product(
            name='Loose part', type='consu', list_price=5.0, taxes_id=[Command.set(cls.tax.ids)],
            invoice_policy='order')
        cls.spain = cls.env.ref('base.es')
        cls.company = cls.company_data['company']
        cls.company.l10n_es_envases_rpp_number = 'ENV/2023/000000001'
        cls.partner_es = cls.env['res.partner'].create({
            'name': 'Cliente Murcia', 'country_id': cls.spain.id, 'vat': 'ESA12345674'})
        cls.partner_fr = cls.env['res.partner'].create({'name': 'Client Lyon', 'country_id': cls.env.ref('base.fr').id})
        cls.partner_us = cls.env['res.partner'].create({'name': 'Client Miami', 'country_id': cls.env.ref('base.us').id})

    def _create_order(self, partner=None, lines=None, date_order=None):
        return self.env['sale.order'].create({
            'partner_id': (partner or self.partner_es).id,
            'date_order': date_order or datetime(2024, 6, 1, 10, 0),
            'order_line': [
                Command.create({'product_id': product.id, 'product_uom_qty': qty})
                for product, qty in (lines or [(self.luminaire, 10), (self.no_packaging, 3)])
            ],
        })

    def _envases_lines(self, document):
        return document._l10n_es_envases_lines().filtered('is_envases_line').sorted('sequence')

    def _declaration(self, moves):
        return self.env['l10n_es_envases.declaration.line'].search([('move_id', 'in', moves.ids)])

    def test_01_product_and_parameter(self):
        param = self.env['ir.config_parameter'].sudo().get_int('l10n_es_envases.product_id')
        self.assertEqual(param, self.envases.id)
        self.assertEqual(self.envases.type, 'service')
        self.assertFalse(self.envases.company_id)
        self.assertFalse(self.envases.taxes_id)
        self.assertEqual(self.env['sale.order']._l10n_es_envases_get_product(), self.envases)

    def test_02_sale_order_lines(self):
        order = self._create_order()
        lines = self._envases_lines(order)
        # Ordered by packaging type: commercial paper, then domestic plastic.
        self.assertRecordValues(lines, [
            {'product_id': self.envases.id, 'envases_category_id': self.paper.id, 'product_uom_qty': 5.0,
             'price_unit': 0.10, 'price_subtotal': 0.5, 'envases_weight': 5.0, 'envases_units': 10},
            {'product_id': self.envases.id, 'envases_category_id': self.plastic.id, 'product_uom_qty': 0.5,
             'price_unit': 0.40, 'price_subtotal': 0.2, 'envases_weight': 0.5, 'envases_units': 10},
        ])
        self.assertEqual(lines.tax_ids, self.tax)
        self.assertIn('(kg)', lines[0].name)
        product_line = order.order_line.filtered(lambda l: l.product_id == self.luminaire)
        self.assertTrue(all(line.sequence > product_line.sequence for line in lines), "Packaging goes at the end")
        self.assertAlmostEqual(product_line.envases_amount_unit, 0.07)
        self.assertAlmostEqual(order.envases_amount_total, 0.7)

        order.write({'order_line': [Command.update(product_line.id, {'product_uom_qty': 4})]})
        self.assertEqual(self._envases_lines(order).mapped('product_uom_qty'), [2.0, 0.2])
        self.assertEqual(len(order.order_line), 4, "Recomputed without duplicates")

        order.write({'order_line': [Command.delete(self._envases_lines(order)[0].id)]})
        self.assertEqual(len(self._envases_lines(order)), 2, "A deleted packaging line comes back")

    def test_03_unit_category_and_shared_packaging(self):
        # One pallet of 15 kg for 20 luminaires: 0.05 pallets and 0.75 kg per luminaire.
        self.box.line_ids = [
            Command.create({'name': 'Pallet', 'category_id': self.pallet.id, 'weight': 0.75, 'units': 0.05})]
        order = self._create_order(lines=[(self.luminaire, 40)])
        line = self._envases_lines(order).filtered(lambda l: l.envases_category_id == self.pallet)
        self.assertRecordValues(line, [{'product_uom_qty': 2.0, 'price_unit': 0.05, 'envases_weight': 30.0}])
        self.assertIn('(units)', line.name)

    def test_04_services_carry_no_packaging(self):
        service = self._create_product(name='Installation', type='service', list_price=50.0)
        service.product_tmpl_id.envases_type_id = self.box
        self.assertFalse(service._l10n_es_envases_lines())
        order = self._create_order(lines=[(service, 1)])
        self.assertFalse(self._envases_lines(order))

    def test_05_outside_spain(self):
        order = self._create_order(partner=self.partner_fr)
        self.assertFalse(self._envases_lines(order))
        self.assertFalse(any(order.order_line.mapped('envases_amount_unit')))
        address_es = self.env['res.partner'].create({
            'name': 'Almacén Cartagena', 'parent_id': self.partner_fr.id, 'type': 'delivery',
            'country_id': self.spain.id})
        order.partner_shipping_id = address_es
        self.assertEqual(len(self._envases_lines(order)), 2)

        invoice = self.init_invoice('out_invoice', partner=self.partner_us, invoice_date='2024-06-01',
                                    products=self.luminaire, post=True)
        self.assertFalse(self._envases_lines(invoice))
        declaration = self._declaration(invoice)
        self.assertEqual(set(declaration.mapped('destination')), {'export'})
        self.assertAlmostEqual(sum(declaration.mapped('weight')), 0.55)
        self.assertFalse(sum(declaration.mapped('amount')), "No contribution outside the Spanish market")

    def test_06_invoicing_and_declaration(self):
        self.luminaire.invoice_policy = 'delivery'
        order = self._create_order(lines=[(self.luminaire, 10)])
        order.action_confirm()
        product_line = order.order_line.filtered(lambda l: l.product_id == self.luminaire)
        product_line.qty_delivered = 4
        invoice = order._create_invoices()
        invoice.invoice_date = date(2024, 6, 1)
        lines = self._envases_lines(invoice)
        self.assertEqual(lines.mapped('quantity'), [2.0, 0.2])
        self.assertEqual(lines.sale_line_ids, self._envases_lines(order))
        invoice.action_post()
        self.assertEqual(self._envases_lines(order).mapped('qty_invoiced'), [2.0, 0.2])

        declaration = self._declaration(invoice)
        self.assertRecordValues(declaration.sorted(lambda l: l.category_id.id), [
            {'category_id': self.paper.id, 'destination': 'es', 'units': 4, 'weight': 2.0,
             'plastic_virgin_weight': 0.0, 'amount': 0.2, 'packaging_class': 'commercial', 'material': 'paper'},
            {'category_id': self.plastic.id, 'destination': 'es', 'units': 4, 'weight': 0.2,
             'plastic_virgin_weight': 0.14, 'amount': 0.08, 'packaging_class': 'domestic', 'material': 'plastic'},
        ])

        self.plastic.rate_ids = [Command.create({'date_from': date(2025, 1, 1), 'amount': 0.90})]
        refund = invoice._reverse_moves([{'invoice_date': date(2025, 2, 1)}])
        self.assertEqual(
            self._envases_lines(refund).filtered(lambda l: l.envases_category_id == self.plastic).price_unit, 0.40,
            "The refund uses the rate of the original invoice")
        refund.action_post()
        both = self._declaration(invoice | refund)
        self.assertAlmostEqual(sum(both.mapped('weight')), 0.0)
        self.assertAlmostEqual(sum(both.mapped('amount')), 0.0)
        refund.button_draft()
        self.assertEqual(len(self._declaration(invoice | refund)), 2, "Reset to draft: out of the declaration")

    def test_07_rpp_number(self):
        self.company.l10n_es_envases_rpp_number = 'ENV/2023/000000777'
        order = self._create_order()
        html = str(self.env['ir.actions.report']._render_qweb_html('sale.action_report_saleorder', order.ids)[0])
        self.assertIn('ENV/2023/000000777', html)
        self.assertIn('o_envases_unit', html)
        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=self.luminaire, post=True)
        html = str(self.env['ir.actions.report']._render_qweb_html('account.account_invoices', invoice.ids)[0])
        self.assertIn('ENV/2023/000000777', html)

        self.company.l10n_es_envases_rpp_number = False
        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=self.luminaire)
        with self.assertRaises(UserError):
            invoice.action_post()
        # Without packaged products the RPP number is not required.
        self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                          products=self.no_packaging, post=True)

    def test_08_types_and_variants(self):
        """Several products share a type; the type of the variant wins over the one of the product."""
        big_box = self.env['l10n_es_envases.type'].create({
            'name': 'Big box', 'line_ids': [
                Command.create({'category_id': self.paper.id, 'weight': 1.0}),
                Command.create({'category_id': self.pallet.id, 'weight': 0.5, 'units': 0.1}),
            ]})
        attribute = self.env['product.attribute'].create({
            'name': 'Size', 'value_ids': [Command.create({'name': 'S'}), Command.create({'name': 'L'})]})
        template = self.env['product.template'].create({
            'name': 'Downlight', 'type': 'consu', 'taxes_id': [Command.set(self.tax.ids)],
            'envases_type_id': self.box.id,
            'attribute_line_ids': [Command.create({
                'attribute_id': attribute.id, 'value_ids': [Command.set(attribute.value_ids.ids)]})],
        })
        small, large = template.product_variant_ids
        large.envases_variant_type_id = big_box
        self.assertEqual(small._l10n_es_envases_type(), self.box)
        self.assertEqual(large._l10n_es_envases_type(), big_box)
        self.assertEqual(set(large._l10n_es_envases_quantities()), {self.paper, self.pallet})
        self.assertEqual(self.box.product_count, 2, "Luminaire and downlight share the type")

        # Changing the type changes every product that uses it.
        self.box.line_ids.filtered(lambda l: l.category_id == self.paper).weight = 0.6
        order = self._create_order(lines=[(small, 10), (self.luminaire, 10)])
        self.assertEqual(self._envases_lines(order).filtered(
            lambda l: l.envases_category_id == self.paper).product_uom_qty, 12.0)

        large.envases_variant_type_id = False
        self.assertEqual(large._l10n_es_envases_type(), self.box)

        invoice = self.init_invoice('out_invoice', partner=self.partner_es, invoice_date='2024-06-01',
                                    products=small, post=True)
        self.assertEqual(self._declaration(invoice).envases_type_id, self.box)

    def test_09_constraints(self):
        with self.assertRaises(ValidationError):
            self.box.line_ids = [Command.create({'category_id': self.paper.id, 'weight': 0.0})]
        with self.assertRaises(ValidationError):
            self.box.line_ids = [Command.create({'category_id': self.plastic.id, 'weight': 0.1, 'recycled_pct': 120})]

    def test_10_missing_rate(self):
        self.paper.rate_ids.date_from = date(2030, 1, 1)
        with self.assertRaises(UserError):
            self._create_order()

    def test_11_form_and_confirmed_order(self):
        with Form(self.env['sale.order']) as form:
            form.partner_id = self.partner_es
            with form.order_line.new() as line:
                line.product_id = self.luminaire
                line.product_uom_qty = 2
        order = form.record
        self.assertEqual(self._envases_lines(order).mapped('product_uom_qty'), [1.0, 0.1])
        order.action_confirm()
        before = self._envases_lines(order)
        order.write({'order_line': [Command.create({'product_id': self.luminaire.id, 'product_uom_qty': 2})]})
        self.assertEqual(self._envases_lines(order), before, "Confirmed order: updated in place")
        self.assertEqual(before.mapped('product_uom_qty'), [2.0, 0.2])

    def test_12_instance_setting(self):
        other = self._create_product(name='Aportación SCRAP', type='service', list_price=0.0)
        settings = self.env['res.config.settings'].with_company(self.company).create({
            'l10n_es_envases_product_id': other.id, 'l10n_es_envases_rpp_number': 'ENV/2024/1'})
        settings.execute()
        self.assertEqual(self._envases_lines(self._create_order()).product_id, other)
        self.assertEqual(self.company.l10n_es_envases_rpp_number, 'ENV/2024/1')

    @skipUnless(get_manifest('l10n_es_ecotasa'), "l10n_es_ecotasa is not available")
    def test_13_with_ecotasa(self):
        """With l10n_es_ecotasa installed, the ecotasa lines go first, then packaging, without duplicates."""
        if 'is_ecotasa_line' not in self.env['sale.order.line']._fields:
            self.skipTest("l10n_es_ecotasa is not installed")
        self.company.l10n_es_ecotasa_rii_aee = 'RII-AEE 0001'
        category = self.env['l10n_es_ecotasa.category'].create({
            'name': 'Small equipment', 'code': '5', 'channel': 'domestic', 'calc_type': 'unit',
            'rate_ids': [Command.create({'date_from': date(2020, 1, 1), 'amount': 0.50})],
        })
        self.luminaire.product_tmpl_id.ecotasa_category_id = category
        order = self._create_order(lines=[(self.luminaire, 10)])
        auto = order.order_line.filtered(lambda l: l.is_ecotasa_line or l.is_envases_line).sorted('sequence')
        self.assertEqual(auto.mapped('is_ecotasa_line'), [True, False, False])
        sequences = order.order_line.mapped('sequence')
        order.write({'order_line': [Command.update(order.order_line[0].id, {'product_uom_qty': 10})]})
        self.assertEqual(order.order_line.mapped('sequence'), sequences, "Stable sequences")
        self.assertEqual(len(order.order_line), 4)
        order.action_confirm()
        invoice = order._create_invoices()
        self.assertEqual(len(invoice.invoice_line_ids), 4)
        invoice.action_post()
        self.assertEqual(len(self._declaration(invoice)), 2)
