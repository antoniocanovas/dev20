from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestMysBomDemo(TransactionCase):

    def _lineas(self, rejilla, *nombres):
        """{referencia: cantidad} de la LdM generada de la variante con esos valores."""
        variante = rejilla.product_variant_ids.filtered(
            lambda v: set(v.product_template_attribute_value_ids.mapped('name')) == set(nombres))
        bom = self.env['mrp.bom'].search([('product_id', '=', variante.id), ('mys_auto', '=', True)])
        self.assertEqual(len(bom), 1)
        return {l.product_id.default_code: l.product_qty for l in bom.bom_line_ids}

    def test_demo(self):
        rejilla = self.env.ref('mys_bom_demo.rejilla_estandar')
        self.assertEqual(len(rejilla.product_variant_ids), 15)
        boms = self.env['mrp.bom'].search([('product_tmpl_id', '=', rejilla.id), ('mys_auto', '=', True)])
        self.assertEqual(len(boms), 15)
        # 800 x 200: perfil 2 x 0,8 + 2 x 0,2 = 2 m; lamas h 9 x 0,8 + v 39 x 0,2 = 15 m; pestillos 4 + 2 x 2 = 8
        lineas = self._lineas(rejilla, '800', '200')
        self.assertAlmostEqual(lineas['MP-PER25'], 2.0)
        self.assertAlmostEqual(lineas['MP-LAM20'], 15.0)
        self.assertEqual(lineas['MP-PEST'], 8)
        compuerta = self.env.ref('mys_bom_demo.compuerta')
        self.assertFalse(self.env['mrp.bom'].search([('product_tmpl_id', '=', compuerta.id)]))

    def test_rejilla_colores(self):
        rejilla = self.env.ref('mys_bom_demo.rejilla_colores')
        self.assertEqual(len(rejilla.product_variant_ids), 24)
        self.assertEqual(self.env['mrp.bom'].search_count(
            [('product_tmpl_id', '=', rejilla.id), ('mys_auto', '=', True)]), 24)
        # Negra con tornillo: perfil y lama negros, guía y ángulo comunes, 4 tornillos, sin pestillos
        lineas = self._lineas(rejilla, '800', '200', 'Negro', 'Tornillo')
        self.assertEqual(set(lineas), {'MP-PER25N', 'MP-GUI20', 'MP-LAM20N', 'MP-ANG', 'MP-TORN'})
        self.assertAlmostEqual(lineas['MP-PER25N'], 2.0)
        self.assertAlmostEqual(lineas['MP-LAM20N'], 7.2)          # 9 lamas x 0,8 m
        self.assertEqual(lineas['MP-TORN'], 4)
        # Negra con pestillo: pestillo negro (sustituye al general)
        lineas = self._lineas(rejilla, '800', '200', 'Negro', 'Pestillo')
        self.assertEqual(lineas['MP-PESTN'], 8)
        self.assertEqual(lineas['MP-ANG'], 4)
        self.assertNotIn('MP-PEST', lineas)
        # Blanca con pestillo: perfil sin color (el blanco), lama blanca y pestillo general
        lineas = self._lineas(rejilla, '800', '200', 'Blanco', 'Pestillo')
        self.assertEqual(set(lineas), {'MP-PER25', 'MP-GUI20', 'MP-LAM20', 'MP-ANG', 'MP-PEST'})
