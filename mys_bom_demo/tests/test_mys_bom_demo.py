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
        rejilla.action_mys_update_bom()
        self.assertEqual(len(rejilla.product_variant_ids), 15)
        boms = self.env['mrp.bom'].search([('product_tmpl_id', '=', rejilla.id), ('mys_auto', '=', True)])
        self.assertEqual(len(boms), 15)
        # 800 x 200: perfil 2 x 0,831 + 2 x 0,231 = 2,124 m (sobremedida 31); lamas h 9 x 0,8 + v 39 x 0,2 = 15 m; 2 pestillos (< 1000 x 200)
        lineas = self._lineas(rejilla, '800', '200')
        self.assertAlmostEqual(lineas['MP-PER25'], 2.124, places=2)
        self.assertAlmostEqual(lineas['MP-LAM20'], 15.0)
        self.assertEqual(lineas['MP-PEST'], 2)             # estándar doble, por medida: < 1000 x 200
        vacia = self.env.ref('mys_bom_demo.difusor_lineal')   # compuerta sin componentes
        self.assertEqual(vacia.tipo_rejilla, 'compuerta_regulacion')
        self.assertFalse(self.env['mrp.bom'].search([('product_tmpl_id', '=', vacia.id)]))
        # Vertical, espaciado 40: 800 x 200 -> guías 2 x 0,8 m; 800 / 40 - 1 = 19 lamas x 0,2 m
        lama_ancha = self.env.ref('mys_bom_demo.rejilla_lama_ancha')
        lama_ancha.action_mys_update_bom()
        # Lineal vertical: tubos en vez de guías, 2 de 0,8 m (lamas de 200 mm: mínimo 2)
        lineas = self._lineas(lama_ancha, '800', '200')
        self.assertNotIn('MP-GUI40', lineas)
        self.assertAlmostEqual(lineas['MP-TUBO'], 1.6)
        self.assertAlmostEqual(lineas['MP-LAM40'], 3.8)
        self.assertEqual(lineas['MP-ANG'], 4)

    def test_rejilla_colores(self):
        rejilla = self.env.ref('mys_bom_demo.rejilla_colores')
        rejilla.action_mys_update_bom()   # con las reglas actuales, no las de cuando se instaló la demo
        self.assertEqual(len(rejilla.product_variant_ids), 24)
        self.assertEqual(self.env['mrp.bom'].search_count(
            [('product_tmpl_id', '=', rejilla.id), ('mys_auto', '=', True)]), 24)
        # Negra con tornillo: perfil y lama negros, guía y ángulo comunes, 4 tornillos, sin pestillos
        lineas = self._lineas(rejilla, '800', '200', 'Negro', 'Tornillo')
        self.assertEqual(set(lineas), {'MP-PER25N', 'MP-GUI20', 'MP-LAM20N', 'MP-ANG', 'MP-TORN'})
        self.assertAlmostEqual(lineas['MP-PER25N'], 2.124, places=2)
        self.assertAlmostEqual(lineas['MP-LAM20N'], 7.2)          # 9 lamas x 0,8 m
        self.assertEqual(lineas['MP-TORN'], 2)            # estándar horizontal < 1000 x 200
        # Negra con pestillo: pestillo negro (sustituye al general)
        lineas = self._lineas(rejilla, '800', '200', 'Negro', 'Pestillo')
        self.assertEqual(lineas['MP-PESTN'], 2)
        self.assertEqual(lineas['MP-ANG'], 4)
        self.assertNotIn('MP-PEST', lineas)
        # Blanca con pestillo: perfil sin color (el blanco), lama blanca y pestillo general
        lineas = self._lineas(rejilla, '800', '200', 'Blanco', 'Pestillo')
        self.assertEqual(set(lineas), {'MP-PER25', 'MP-GUI20', 'MP-LAM20', 'MP-ANG', 'MP-PEST'})

    def test_estandar_vertical(self):
        rejilla = self.env.ref('mys_bom_demo.rejilla_vertical')
        rejilla.action_mys_update_bom()
        self.assertEqual(len(rejilla.product_variant_ids), 9)
        # 1000 x 600, espaciado V 25: guías 2 x 1 m; 1000 / 25 - 1 = 39 lamas x 0,6 m; 6 tornillos
        lineas = self._lineas(rejilla, '1000', '600')
        self.assertAlmostEqual(lineas['MP-PER25'], 2 * 1.031 + 2 * 0.631, places=2)
        self.assertAlmostEqual(lineas['MP-GUI20'], 2.0)
        self.assertAlmostEqual(lineas['MP-LAM20'], 23.4)
        self.assertEqual(lineas['MP-TORN'], 6)
        self.assertEqual(lineas['MP-ANG'], 4)
        # 400 x 200: 15 lamas x 0,2 m; guías 2 x 0,4 m; 2 tornillos
        lineas = self._lineas(rejilla, '400', '200')
        self.assertAlmostEqual(lineas['MP-LAM20'], 3.0)
        self.assertAlmostEqual(lineas['MP-GUI20'], 0.8)
        self.assertEqual(lineas['MP-TORN'], 2)

    def test_estandar_doble(self):
        rejilla = self.env.ref('mys_bom_demo.rejilla_doble')
        rejilla.action_mys_update_bom()
        self.assertEqual(len(rejilla.product_variant_ids), 6)
        # 1000 x 800: guías 2 x 0,8 (H) + 2 x 1 (V) = 3,6 m;
        # lamas H 800 / 20 - 1 = 39 x 1 m + V 1000 / 25 - 1 = 39 x 0,8 m = 70,2 m; 8 garras
        lineas = self._lineas(rejilla, '1000', '800')
        self.assertAlmostEqual(lineas['MP-GUI20'], 3.6)
        self.assertAlmostEqual(lineas['MP-LAM20'], 70.2)
        self.assertEqual(lineas['MP-GARR'], 8)
        # 500 x 200: guías 0,4 + 1 = 1,4 m; lamas 9 x 0,5 + 19 x 0,2 = 8,3 m; 2 garras
        lineas = self._lineas(rejilla, '500', '200')
        self.assertAlmostEqual(lineas['MP-GUI20'], 1.4)
        self.assertAlmostEqual(lineas['MP-LAM20'], 8.3)
        self.assertEqual(lineas['MP-GARR'], 2)

    def test_lineales(self):
        # Lineal H con marco, 1200 x 200: 9 lamas de 1,2 m; 1200 // 400 = 3 tubos de 0,2 m; sin guías
        rejilla = self.env.ref('mys_bom_demo.rejilla_lineal_h')
        rejilla.action_mys_update_bom()
        lineas = self._lineas(rejilla, '1200', '200')
        self.assertAlmostEqual(lineas['MP-LAM20'], 10.8)
        self.assertAlmostEqual(lineas['MP-TUBO'], 0.6)
        self.assertAlmostEqual(lineas['MP-PER25'], 2 * 1.231 + 2 * 0.231, places=2)
        self.assertNotIn('MP-GUI20', lineas)
        # Sin marco: lo mismo sin perfil
        rejilla = self.env.ref('mys_bom_demo.rejilla_lineal_h_sin_marco')
        rejilla.action_mys_update_bom()
        lineas = self._lineas(rejilla, '1200', '200')
        self.assertEqual(set(lineas), {'MP-LAM20', 'MP-TUBO', 'MP-CLIP'})
        self.assertAlmostEqual(lineas['MP-TUBO'], 0.6)
        # Vertical sin marco, 800 x 1200: 39 lamas de 1,2 m; 1200 // 400 = 3 tubos de 0,8 m
        rejilla = self.env.ref('mys_bom_demo.rejilla_lineal_v_sin_marco')
        rejilla.action_mys_update_bom()
        lineas = self._lineas(rejilla, '800', '1200')
        self.assertAlmostEqual(lineas['MP-LAM20'], 46.8)
        self.assertAlmostEqual(lineas['MP-TUBO'], 2.4)

    def test_difusion(self):
        # Difusión lineal 1200 x 3 vías (alto 3 x 50 = 150)
        rejilla = self.env.ref('mys_bom_demo.difusion_lineal')
        self.assertEqual(rejilla.mys_altura_via, self.env.company.mys_altura_difusor_lineal)
        rejilla.action_mys_update_bom()
        self.assertEqual(len(rejilla.product_variant_ids), 12)
        alto = 3 * rejilla.mys_altura_via
        lineas = self._lineas(rejilla, '1200', '3 vías')
        self.assertAlmostEqual(lineas['MP-PER25'], 2 * 1.231 + 2 * (alto + 31) / 1000, places=2)
        self.assertAlmostEqual(lineas['MP-PINT'], 2.4)                 # 2 intermedios de 1,2 m
        self.assertEqual(lineas['MP-PUEN-3'], 3)                       # 3 puentes de la variante 3 vías
        self.assertAlmostEqual(lineas['MP-LAM20'], 7.2)                # 3 vías x 2 lamas de 1,2 m
        self.assertEqual(lineas['MP-GUID'], 24)                        # 6 lamas x 4 guías (3 tramos)
        lineas = self._lineas(rejilla, '1000', '1 vía')
        self.assertNotIn('MP-PINT', lineas)
        self.assertEqual(lineas['MP-PUEN-1'], 3)
        self.assertEqual(lineas['MP-GUID'], 6)
        # Oculta 1200 x 3 vías (alto 3 x 100 = 300): perfil 2 x 1,2 sin sobremedida + lateral 2 x 0,3
        rejilla = self.env.ref('mys_bom_demo.difusion_lineal_oculto')
        rejilla.action_mys_update_bom()
        alto = 3 * rejilla.mys_altura_via
        lineas = self._lineas(rejilla, '1200', '3 vías')
        self.assertAlmostEqual(lineas['MP-PER25'], 2.4)
        self.assertAlmostEqual(lineas['MP-PLAT'], 2 * alto / 1000, places=2)
        self.assertAlmostEqual(lineas['MP-LAM20'], 3.6)                # 1 lama por vía
        self.assertEqual(lineas['MP-GUID'], 12)
        self.assertEqual(lineas['MP-PUEN-3'], 3)

    def test_compuerta(self):
        compuerta = self.env.ref('mys_bom_demo.compuerta_regulacion')
        compuerta.action_mys_update_bom()
        self.assertEqual(len(compuerta.product_variant_ids), 24)      # 4 largos x 3 altos x 2 regulaciones
        # 300 x 150, tornillo: perfil 2 x 0,3; lateral 2 x 0,15; (150 - 30) / 20 = 6 exacto -> 5 lamas de 0,3; ajuste 0,3
        lineas = self._lineas(compuerta, '300', '150', 'Tornillo')
        self.assertAlmostEqual(lineas['MP-PER25'], 0.6)
        self.assertAlmostEqual(lineas['MP-PLAT'], 0.3)
        self.assertAlmostEqual(lineas['MP-LAM40'], 1.5)
        self.assertAlmostEqual(lineas['MP-LAJU'], 0.3)
        self.assertEqual(lineas['MP-RTOR'], 1)
        self.assertNotIn('MP-RPAL', lineas)
        self.assertEqual(lineas['MP-RINI'], 1)
        self.assertEqual(lineas['MP-RLAM'], 1)                        # 300 -> 1 tramo de 500
        self.assertEqual(lineas['MP-TLAM'], 2)                        # 150 / 50 - 1
        self.assertEqual(lineas['MP-FMRD'], 1)                        # largo 300 / 50 = 6, par -> derecha
        self.assertNotIn('MP-FMRI', lineas)
        self.assertEqual(lineas['MP-TLFI'], 1)
        self.assertEqual(lineas['MP-TORN'], 8)
        self.assertNotIn('MP-ANG', lineas)
        lineas = self._lineas(compuerta, '600', '200', 'Palanca')
        self.assertEqual(lineas['MP-RPAL'], 1)
        self.assertEqual(lineas['MP-RLAM'], 2)
        self.assertEqual(lineas['MP-TLAM'], 3)
        self.assertEqual(lineas['MP-FMRD'], 1)

    def test_compuerta_integrada(self):
        # Hay ejemplo de todos los tipos de rejilla
        from odoo.addons.mys_bom.models.product_template import TIPOS_REJILLA
        demo = self.env['ir.model.data'].search([('module', '=', 'mys_bom_demo'), ('model', '=', 'product.template')])
        tipos = set(self.env['product.template'].with_context(active_test=False).browse(demo.mapped('res_id')).mapped('tipo_rejilla'))
        self.assertEqual({c for c, _n in TIPOS_REJILLA} - tipos, set())
        compuerta = self.env.ref('mys_bom_demo.compuerta_regulacion')
        for xmlid, largo, esperado in (
                ('rejilla_h_q', '600', '600'), ('rejilla_v_q', '600', '600'), ('rejilla_doble_q', '600', '600'),
                ('rejilla_doble_q_mitad', '600', '300'), ('rejilla_lineal_h_q', '600', '600'),
                ('rejilla_lineal_v_q', '600', '600'), ('rejilla_lineal_v_q_mitad', '600', '300')):
            rejilla = self.env.ref(f'mys_bom_demo.{xmlid}')
            rejilla.action_mys_update_bom()
            variante = rejilla.product_variant_ids.filtered(
                lambda v: set(v.product_template_attribute_value_ids.mapped('name')) == {largo, '150'})
            bom = self.env['mrp.bom'].search([('product_id', '=', variante.id), ('mys_auto', '=', True)])
            linea = bom.bom_line_ids.filtered(lambda l: l.product_id.product_tmpl_id == compuerta)
            self.assertEqual(linea.product_qty, 1)
            self.assertEqual(set(linea.product_id.product_template_attribute_value_ids.mapped('name')),
                             {esperado, '150', 'Palanca'}, xmlid)
