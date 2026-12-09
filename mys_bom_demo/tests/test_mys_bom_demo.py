from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestMysBomDemo(TransactionCase):

    def test_demo(self):
        rejilla = self.env.ref('mys_bom_demo.rejilla_estandar')
        self.assertEqual(len(rejilla.product_variant_ids), 15)
        boms = self.env['mrp.bom'].search([('product_tmpl_id', '=', rejilla.id), ('mys_auto', '=', True)])
        self.assertEqual(len(boms), 15)
        # 800 x 200: perfil 2 x 0,8 + 2 x 0,2 = 2 m; lamas h 9 x 0,8 + v 39 x 0,2 = 15 m; pestillos 4 + 2 x 2 = 8
        largo = self.env.company.mys_largo_attribute_id
        bom = boms.filtered(lambda b: set(b.product_id.product_template_attribute_value_ids.mapped('name')) == {'800', '200'})
        lineas = {l.product_id: l.product_qty for l in bom.bom_line_ids}
        self.assertAlmostEqual(lineas[self.env.ref('mys_bom_demo.mp_perfil_25').product_variant_id], 2.0)
        self.assertAlmostEqual(lineas[self.env.ref('mys_bom_demo.mp_lama_20').product_variant_id], 15.0)
        self.assertEqual(lineas[self.env.ref('mys_bom_demo.mp_pestillo').product_variant_id], 8)
        self.assertTrue(largo)
        compuerta = self.env.ref('mys_bom_demo.compuerta')
        self.assertFalse(self.env['mrp.bom'].search([('product_tmpl_id', '=', compuerta.id)]))
