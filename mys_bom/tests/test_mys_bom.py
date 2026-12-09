from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestMysBom(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Attr = cls.env['product.attribute']
        cls.largo = Attr.create({'name': 'Largo test', 'value_ids': [(0, 0, {'name': n}) for n in ('500', '900')]})
        cls.ancho = Attr.create({'name': 'Ancho test', 'value_ids': [(0, 0, {'name': n}) for n in ('100', '200')]})
        cls.env.company.write({'mys_largo_attribute_id': cls.largo.id, 'mys_ancho_attribute_id': cls.ancho.id})
        metro = cls.env.ref('uom.product_uom_meter')
        Product = cls.env['product.product']
        cls.perfil = Product.create({'name': 'Perfil', 'uom_id': metro.id})
        cls.guia = Product.create({'name': 'Guía', 'uom_id': metro.id})
        cls.lama = Product.create({'name': 'Lama', 'uom_id': metro.id})
        cls.angulo = Product.create({'name': 'Ángulo'})
        cls.pestillo = Product.create({'name': 'Pestillo'})
        cls.tornillo = Product.create({'name': 'Tornillo'})
        cls.rejilla = cls.env['product.template'].create({
            'name': 'Rejilla test',
            'is_storable': True,
            'tipo_rejilla': 'estandar',
            'attribute_line_ids': [
                (0, 0, {'attribute_id': cls.largo.id, 'value_ids': [(6, 0, cls.largo.value_ids.ids)]}),
                (0, 0, {'attribute_id': cls.ancho.id, 'value_ids': [(6, 0, cls.ancho.value_ids.ids)]}),
            ],
            'mys_perfil_h_id': cls.perfil.id,
            'mys_perfil_v_id': cls.perfil.id,
            'mys_guia_h_id': cls.guia.id,
            'mys_guia_h_espaciado': 20,
            'mys_lama_h_id': cls.lama.id,
            'mys_angulo_id': cls.angulo.id,
            'mys_fijacion_tipo': 'pestillo',
            'mys_fijacion_ids': [
                (0, 0, {'product_id': cls.pestillo.id, 'distribucion': 'escalonada'}),
                (0, 0, {'product_id': cls.tornillo.id, 'distribucion': 'fija'}),
            ],
        })

    def _variante(self, largo, ancho):
        return self.rejilla.product_variant_ids.filtered(
            lambda v: set(v.product_template_attribute_value_ids.mapped('name')) == {largo, ancho})

    def _bom(self, variante):
        return self.env['mrp.bom'].search([('product_id', '=', variante.id), ('mys_auto', '=', True)])

    def _qty(self, bom, product):
        return sum(bom.bom_line_ids.filtered(lambda l: l.product_id == product).mapped('product_qty'))

    def test_cantidades(self):
        self.rejilla.action_mys_update_bom()
        bom = self._bom(self._variante('900', '200'))
        self.assertEqual(len(bom), 1)
        self.assertAlmostEqual(self._qty(bom, self.perfil), 2.2)   # 2 x 0,9 + 2 x 0,2 m, en una línea
        self.assertAlmostEqual(self._qty(bom, self.guia), 0.4)     # 2 x 0,2 m
        self.assertAlmostEqual(self._qty(bom, self.lama), 8.1)     # 200 / 20 - 1 = 9 lamas x 0,9 m
        self.assertEqual(self._qty(bom, self.angulo), 4)
        self.assertEqual(self._qty(bom, self.pestillo), 8)         # 4 + 2 x ceil(400 / 200)
        self.assertEqual(self._qty(bom, self.tornillo), 4)
        self.assertEqual(self._qty(self._bom(self._variante('500', '100')), self.pestillo), 4)

    def test_rango_y_actualizar(self):
        self.rejilla.mys_largo_desde_id = self.largo.value_ids.filtered(lambda v: v.name == '900')
        self.rejilla.action_mys_update_bom()
        self.assertFalse(self._bom(self._variante('500', '100')))
        self.assertTrue(self._bom(self._variante('900', '100')))
        # Segunda tanda: reescribe la misma LdM, no crea otra
        self.rejilla.mys_guia_h_espaciado = 50
        self.rejilla.action_mys_update_bom()
        bom = self._bom(self._variante('900', '200'))
        self.assertEqual(len(bom), 1)
        self.assertAlmostEqual(self._qty(bom, self.lama), 2.7)     # 200 / 50 - 1 = 3 lamas x 0,9 m

    def test_sin_espaciado(self):
        self.rejilla.mys_guia_h_espaciado = 0
        with self.assertRaises(UserError):
            self.rejilla.action_mys_update_bom()
