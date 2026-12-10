from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestMysBom(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Attr = cls.env['product.attribute']
        cls.largo = Attr.create({'name': 'Largo test', 'value_ids': [(0, 0, {'name': n}) for n in ('500', '900')]})
        cls.ancho = Attr.create({'name': 'Ancho test', 'value_ids': [(0, 0, {'name': n}) for n in ('100', '200')]})
        cls.color = Attr.create({'name': 'Color test', 'value_ids': [(0, 0, {'name': n}) for n in ('Blanco', 'Negro')]})
        cls.fijacion = Attr.create({'name': 'Fijación test',
                                    'value_ids': [(0, 0, {'name': n}) for n in ('Pestillo', 'Tornillo')]})
        cls.blanco, cls.negro = cls.color.value_ids
        cls.pestillo_v, cls.tornillo_v = cls.fijacion.value_ids
        cls.env.company.write({
            'mys_largo_attribute_id': cls.largo.id, 'mys_ancho_attribute_id': cls.ancho.id,
            'mys_color_attribute_id': cls.color.id, 'mys_fijacion_attribute_id': cls.fijacion.id,
            'mys_sobremedida_perfil': 31,
        })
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
            'mys_guia_h_espaciado': 20,
            'mys_componente_ids': [
                (0, 0, {'tipo': 'perfil', 'product_id': cls.perfil.id}),
                (0, 0, {'tipo': 'guia_h', 'product_id': cls.guia.id}),
                (0, 0, {'tipo': 'lama_h', 'product_id': cls.lama.id}),
                (0, 0, {'tipo': 'angulo', 'product_id': cls.angulo.id}),
            ],
            'mys_fijacion_ids': [
                (0, 0, {'product_id': cls.pestillo.id, 'distribucion': 'escalonada'}),
                (0, 0, {'product_id': cls.tornillo.id, 'distribucion': 'fija'}),
            ],
        })

    def _variante(self, rejilla, *nombres):
        return rejilla.product_variant_ids.filtered(
            lambda v: set(v.product_template_attribute_value_ids.mapped('name')) == set(nombres))

    def _bom(self, variante):
        return self.env['mrp.bom'].search([('product_id', '=', variante.id), ('mys_auto', '=', True)])

    def _qty(self, bom, product):
        return sum(bom.bom_line_ids.filtered(lambda l: l.product_id == product).mapped('product_qty'))

    def test_cantidades(self):
        self.assertEqual(self.rejilla.mys_fijacion_ids.mapped('tipo'), ['fijacion', 'fijacion'])
        self.assertEqual(len(self.rejilla.mys_componente_ids), 4)
        self.rejilla.action_mys_update_bom()
        bom = self._bom(self._variante(self.rejilla, '900', '200'))
        self.assertEqual(len(bom), 1)
        # 2 x 0,931 + 2 x 0,231 m = 2,324, en una línea; la LdM lo guarda con la precisión «Product Unit» (2 decimales)
        self.assertAlmostEqual(self._qty(bom, self.perfil), 2.324, places=2)
        self.assertAlmostEqual(self._qty(bom, self.guia), 0.4)     # 2 x 0,2 m
        self.assertAlmostEqual(self._qty(bom, self.lama), 8.1)     # 200 / 20 - 1 = 9 lamas x 0,9 m
        self.assertEqual(self._qty(bom, self.angulo), 4)
        self.assertEqual(self._qty(bom, self.pestillo), 8)         # 4 + 2 x ceil(400 / 200)
        self.assertEqual(self._qty(bom, self.tornillo), 4)
        self.assertEqual(self._qty(self._bom(self._variante(self.rejilla, '500', '100')), self.pestillo), 4)

    def test_rango_y_actualizar(self):
        self.rejilla.mys_largo_desde_id = self.largo.value_ids.filtered(lambda v: v.name == '900')
        self.rejilla.action_mys_update_bom()
        self.assertFalse(self._bom(self._variante(self.rejilla, '500', '100')))
        self.assertTrue(self._bom(self._variante(self.rejilla, '900', '100')))
        # Segunda tanda: reescribe la misma LdM, no crea otra
        self.rejilla.mys_guia_h_espaciado = 50
        self.rejilla.action_mys_update_bom()
        bom = self._bom(self._variante(self.rejilla, '900', '200'))
        self.assertEqual(len(bom), 1)
        self.assertAlmostEqual(self._qty(bom, self.lama), 2.7)     # 200 / 50 - 1 = 3 lamas x 0,9 m

    def test_sin_espaciado(self):
        self.rejilla.mys_guia_h_espaciado = 0
        with self.assertRaises(UserError):
            self.rejilla.action_mys_update_bom()

    def _rejilla_color(self):
        """Copia de la rejilla con variantes de color y fijación."""
        rejilla = self.rejilla.copy({'name': 'Rejilla color'})
        rejilla.attribute_line_ids = [
            (0, 0, {'attribute_id': self.color.id, 'value_ids': [(6, 0, self.color.value_ids.ids)]}),
            (0, 0, {'attribute_id': self.fijacion.id, 'value_ids': [(6, 0, self.fijacion.value_ids.ids)]}),
        ]
        return rejilla

    def test_color_y_fijacion(self):
        """La línea con color o fijación manda; la vacía vale para lo que no tenga línea propia."""
        Product = self.env['product.product']
        metro = self.env.ref('uom.product_uom_meter')
        perfil_n = Product.create({'name': 'Perfil negro', 'uom_id': metro.id})
        guia_n = Product.create({'name': 'Guía negra', 'uom_id': metro.id})
        angulo_n = Product.create({'name': 'Ángulo negro'})
        pestillo_n = Product.create({'name': 'Pestillo negro'})
        rejilla = self._rejilla_color()
        self.assertEqual(len(rejilla.mys_componente_ids), 4)       # las líneas se copian
        rejilla.write({
            'mys_componente_ids': [
                (0, 0, {'tipo': 'perfil', 'product_id': perfil_n.id, 'color_value_id': self.negro.id}),
                (0, 0, {'tipo': 'guia_h', 'product_id': guia_n.id, 'color_value_id': self.negro.id}),
                # en componentes el tipo de fijación no cuenta: este ángulo va en todas las negras
                (0, 0, {'tipo': 'angulo', 'product_id': angulo_n.id, 'color_value_id': self.negro.id,
                        'fijacion_value_id': self.tornillo_v.id}),
            ],
            'mys_fijacion_ids': [(5,),
                (0, 0, {'product_id': self.pestillo.id, 'distribucion': 'escalonada',
                        'fijacion_value_id': self.pestillo_v.id}),
                (0, 0, {'product_id': pestillo_n.id, 'distribucion': 'escalonada',
                        'fijacion_value_id': self.pestillo_v.id, 'color_value_id': self.negro.id}),
                (0, 0, {'product_id': self.tornillo.id, 'distribucion': 'fija',
                        'fijacion_value_id': self.tornillo_v.id}),
            ],
        })
        rejilla.action_mys_update_bom()

        bom = self._bom(self._variante(rejilla, '900', '200', 'Negro', 'Tornillo'))
        self.assertAlmostEqual(self._qty(bom, perfil_n), 2.324, places=2)
        self.assertFalse(self._qty(bom, self.perfil))
        self.assertAlmostEqual(self._qty(bom, guia_n), 0.4)
        self.assertFalse(self._qty(bom, self.guia))
        self.assertAlmostEqual(self._qty(bom, self.lama), 8.1)     # lama sin color: para todos
        self.assertEqual(self._qty(bom, self.tornillo), 4)
        self.assertFalse(self._qty(bom, self.pestillo) or self._qty(bom, pestillo_n))

        self.assertEqual(self._qty(bom, angulo_n), 4)

        bom = self._bom(self._variante(rejilla, '900', '200', 'Negro', 'Pestillo'))
        self.assertAlmostEqual(self._qty(bom, guia_n), 0.4)
        self.assertEqual(self._qty(bom, angulo_n), 4)              # aunque la línea diga Tornillo
        self.assertEqual(self._qty(bom, pestillo_n), 8)            # el pestillo negro sustituye al general
        self.assertFalse(self._qty(bom, self.pestillo))

        bom = self._bom(self._variante(rejilla, '900', '200', 'Blanco', 'Pestillo'))
        self.assertAlmostEqual(self._qty(bom, self.perfil), 2.324, places=2)
        self.assertEqual(self._qty(bom, self.pestillo), 8)
        self.assertFalse(self._qty(bom, pestillo_n))

    def test_falta_color(self):
        rejilla = self._rejilla_color()
        # Solo perfil blanco: a las negras les falta perfil
        rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'perfil').color_value_id = self.blanco
        with self.assertRaises(UserError):
            rejilla.action_mys_update_bom()

    def test_repetida(self):
        with self.assertRaises(ValidationError):
            self.rejilla.mys_componente_ids = [(0, 0, {'tipo': 'perfil', 'product_id': self.lama.id})]
        with self.assertRaises(ValidationError):   # la fijación no distingue componentes
            self.rejilla.mys_componente_ids = [(0, 0, {'tipo': 'perfil', 'product_id': self.lama.id,
                                                       'fijacion_value_id': self.pestillo_v.id})]
        # Las fijaciones sí pueden repetirse
        self.rejilla.mys_fijacion_ids = [(0, 0, {'product_id': self.angulo.id})]
        self.assertEqual(len(self.rejilla.mys_fijacion_ids), 3)

    def _tipo(self, codigo):
        return self.env.ref(f'mys_bom.tipo_{codigo}')

    def test_tipo_componente(self):
        """La lista Componentes usa tipo_id, filtrado por el tipo de rejilla, que escribe en tipo."""
        linea = self.rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'perfil')
        self.assertEqual(linea.tipo_id, self._tipo('perfil'))
        self.assertFalse(self.rejilla.mys_fijacion_ids[0].tipo_id)
        # Alta con tipo_id: no choca con otras líneas
        self.rejilla.mys_componente_ids = [(0, 0, {'tipo_id': self._tipo('guia_v').id, 'product_id': self.guia.id})]
        nueva = self.rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'guia_v')
        self.assertEqual(len(nueva), 1)
        nueva.tipo_id = self._tipo('lama_v')
        self.assertEqual(nueva.tipo, 'lama_v')

    def test_tipos_por_rejilla(self):
        """Perfil único en estándar, slim, curvas, lama ancha y lineales; horizontal y vertical en el resto."""
        codigos = lambda t: set(t.mys_tipo_componente_ids.mapped('code'))
        self.assertIn('perfil', codigos(self.rejilla))
        self.assertFalse({'perfil_h', 'perfil_v', 'fijacion'} & codigos(self.rejilla))
        compuerta = self.rejilla.copy({'name': 'Compuerta', 'tipo_rejilla': 'compuertas'})
        self.assertTrue({'perfil_h', 'perfil_v'} <= codigos(compuerta))
        self.assertNotIn('perfil', codigos(compuerta))
        # La copia trae la línea «Perfil», que una compuerta no admite: error al calcular
        with self.assertRaises(UserError):
            compuerta.action_mys_update_bom()
        compuerta.mys_componente_ids.filtered(lambda l: l.tipo == 'perfil').unlink()
        compuerta.mys_componente_ids = [
            (0, 0, {'tipo': 'perfil_h', 'product_id': self.perfil.id}),
            (0, 0, {'tipo': 'perfil_v', 'product_id': self.lama.id}),
        ]
        compuerta.action_mys_update_bom()
        bom = self._bom(self._variante(compuerta, '900', '200'))
        self.assertAlmostEqual(self._qty(bom, self.perfil), 1.862, places=2)  # 2 x (0,9 + 0,031) m
        self.assertAlmostEqual(self._qty(bom, self.lama), 8.1 + 0.462, places=2)  # lamas + perfil vertical 2 x 0,231 m
        self.assertEqual(dict(self.rejilla._fields['tipo_rejilla'].selection)['lineal_sin_marco'], 'Lineal sin marco')

    def test_sobremedida_perfil(self):
        # El producto toma la sobremedida de la empresa al crearse; después es independiente.
        self.assertEqual(self.rejilla.mys_sobremedida_perfil, 31)
        self.env.company.mys_sobremedida_perfil = 40
        self.assertEqual(self.rejilla.mys_sobremedida_perfil, 31)
        nueva = self.env['product.template'].create({'name': 'Rejilla nueva'})
        self.assertEqual(nueva.mys_sobremedida_perfil, 40)
        # Cálculo exacto (antes del redondeo de la LdM): 2 x (900 + 31) + 2 x (200 + 31) mm
        lineas = dict(self.rejilla._mys_lineas(900, 200))
        self.assertAlmostEqual(lineas[self.perfil], 2.324)
        # Solo afecta al perfil, no a guías ni lamas.
        self.rejilla.mys_sobremedida_perfil = 0
        self.rejilla.action_mys_update_bom()
        bom = self._bom(self._variante(self.rejilla, '900', '200'))
        self.assertAlmostEqual(self._qty(bom, self.perfil), 2.2)   # 2 x 0,9 + 2 x 0,2 m
        self.assertAlmostEqual(self._qty(bom, self.guia), 0.4)
        self.assertAlmostEqual(self._qty(bom, self.lama), 8.1)
