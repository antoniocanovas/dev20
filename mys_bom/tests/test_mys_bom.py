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
            'tipo_rejilla': 'estandar_h',
            'attribute_line_ids': [
                (0, 0, {'attribute_id': cls.largo.id, 'value_ids': [(6, 0, cls.largo.value_ids.ids)]}),
                (0, 0, {'attribute_id': cls.ancho.id, 'value_ids': [(6, 0, cls.ancho.value_ids.ids)]}),
            ],
            'mys_guia_h_espaciado': 20,
            'mys_componente_ids': [
                (0, 0, {'tipo': 'perfil', 'product_id': cls.perfil.id}),
                (0, 0, {'tipo': 'guia', 'product_id': cls.guia.id}),
                (0, 0, {'tipo': 'lama', 'product_id': cls.lama.id}),
                (0, 0, {'tipo': 'otros', 'product_id': cls.angulo.id, 'cantidad': 4}),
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
        # Estándar horizontal: fijaciones por medida, no por distribución (900 x 200 < 1000 x 200 -> 2)
        self.assertEqual(self._qty(bom, self.pestillo), 2)
        self.assertEqual(self._qty(bom, self.tornillo), 2)
        self.assertEqual(self._qty(self._bom(self._variante(self.rejilla, '500', '100')), self.pestillo), 2)

    def test_actualizar(self):
        """Crea la LdM de todas las variantes; al volver a pulsar reescribe sus líneas, no crea otra."""
        self.rejilla.action_mys_update_bom()
        for variante in self.rejilla.product_variant_ids:
            self.assertEqual(len(self._bom(variante)), 1)
        # Segunda vez: reescribe la misma LdM, no crea otra
        self.rejilla.mys_guia_h_espaciado = 50
        self.rejilla.action_mys_update_bom()
        bom = self._bom(self._variante(self.rejilla, '900', '200'))
        self.assertEqual(len(bom), 1)
        self.assertAlmostEqual(self._qty(bom, self.lama), 2.7)     # 200 / 50 - 1 = 3 lamas x 0,9 m

    def test_datos_rejilla_en_ldm(self):
        """La LdM muestra (related) tipo de rejilla, sobremedida y espaciados del producto."""
        self.rejilla.action_mys_update_bom()
        bom = self._bom(self._variante(self.rejilla, '900', '200'))
        self.assertEqual(bom.mys_tipo_rejilla, 'estandar_h')
        self.assertEqual(bom.mys_orientacion, 'h')
        self.assertEqual(bom.mys_sobremedida_perfil, 31)
        self.assertEqual(bom.mys_guia_h_espaciado, 20)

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
                (0, 0, {'tipo': 'guia', 'product_id': guia_n.id, 'color_value_id': self.negro.id}),
                # en componentes el tipo de fijación no cuenta: este ángulo va en todas las negras,
                # además del ángulo sin color (en «Otros» cada línea va por su cuenta)
                (0, 0, {'tipo': 'otros', 'product_id': angulo_n.id, 'color_value_id': self.negro.id,
                        'fijacion_value_id': self.tornillo_v.id, 'cantidad': 2}),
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
        self.assertEqual(self._qty(bom, self.tornillo), 2)
        self.assertFalse(self._qty(bom, self.pestillo) or self._qty(bom, pestillo_n))

        self.assertEqual(self._qty(bom, angulo_n), 2)
        self.assertEqual(self._qty(bom, self.angulo), 4)

        bom = self._bom(self._variante(rejilla, '900', '200', 'Negro', 'Pestillo'))
        self.assertAlmostEqual(self._qty(bom, guia_n), 0.4)
        self.assertEqual(self._qty(bom, angulo_n), 2)              # aunque la línea diga Tornillo
        self.assertEqual(self._qty(bom, pestillo_n), 2)            # el pestillo negro sustituye al general
        self.assertFalse(self._qty(bom, self.pestillo))

        bom = self._bom(self._variante(rejilla, '900', '200', 'Blanco', 'Pestillo'))
        self.assertAlmostEqual(self._qty(bom, self.perfil), 2.324, places=2)
        self.assertEqual(self._qty(bom, self.angulo), 4)
        self.assertFalse(self._qty(bom, angulo_n))
        self.assertEqual(self._qty(bom, self.pestillo), 2)
        self.assertFalse(self._qty(bom, pestillo_n))

    def test_fijacion_vacia_en_todas(self):
        """Fijación sin tipo: en todas las variantes; con tipo: solo en las de ese tipo.
        El color sustituye solo dentro del mismo tipo de fijación."""
        Product = self.env['product.product']
        tacos, pestillo_n = Product.create({'name': 'Tacos'}), Product.create({'name': 'Pestillo negro'})
        rejilla = self._rejilla_color()
        rejilla.mys_fijacion_ids = [(5,),
            (0, 0, {'product_id': tacos.id, 'distribucion': 'fija'}),
            (0, 0, {'product_id': self.pestillo.id, 'distribucion': 'fija', 'fijacion_value_id': self.pestillo_v.id}),
            (0, 0, {'product_id': pestillo_n.id, 'distribucion': 'fija', 'fijacion_value_id': self.pestillo_v.id,
                    'color_value_id': self.negro.id}),
        ]
        rejilla.action_mys_update_bom()
        productos = lambda *n: set(self._bom(self._variante(rejilla, '900', '200', *n)).bom_line_ids.product_id.ids)
        fijaciones = {tacos.id, self.pestillo.id, pestillo_n.id}
        self.assertEqual(productos('Blanco', 'Pestillo') & fijaciones, {tacos.id, self.pestillo.id})
        self.assertEqual(productos('Negro', 'Pestillo') & fijaciones, {tacos.id, pestillo_n.id})
        self.assertEqual(productos('Blanco', 'Tornillo') & fijaciones, {tacos.id})
        self.assertEqual(productos('Negro', 'Tornillo') & fijaciones, {tacos.id})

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
        # Las fijaciones y «Otros» sí pueden repetirse
        self.rejilla.mys_fijacion_ids = [(0, 0, {'product_id': self.angulo.id})]
        self.assertEqual(len(self.rejilla.mys_fijacion_ids), 3)
        self.rejilla.mys_componente_ids = [(0, 0, {'tipo': 'otros', 'product_id': self.tornillo.id, 'cantidad': 2})]
        self.assertEqual(len(self.rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'otros')), 2)

    def _tipo(self, codigo):
        return self.env.ref(f'mys_bom.tipo_{codigo}')

    def test_tipo_componente(self):
        """La lista Componentes usa tipo_id, filtrado por el tipo de rejilla, que escribe en tipo."""
        linea = self.rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'perfil')
        self.assertEqual(linea.tipo_id, self._tipo('perfil'))
        self.assertFalse(self.rejilla.mys_fijacion_ids[0].tipo_id)
        # Alta con tipo_id: no choca con otras líneas
        self.rejilla.mys_componente_ids = [(0, 0, {'tipo_id': self._tipo('guia_ajuste').id, 'product_id': self.guia.id})]
        nueva = self.rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'guia_ajuste')
        self.assertEqual(len(nueva), 1)
        nueva.tipo_id = self._tipo('lama_ajuste')
        self.assertEqual(nueva.tipo, 'lama_ajuste')
        self.assertEqual(set(self.rejilla.mys_tipo_componente_ids.mapped('code')), {
            'perfil', 'lama', 'lama_ajuste', 'guia', 'guia_ajuste', 'otros'})

    def test_orientacion(self):
        """La orientación de guías y lamas sale del tipo de rejilla."""
        self.assertEqual(len(self.rejilla._fields['tipo_rejilla'].selection), 17)
        from odoo.addons.mys_bom.models.product_template import ORIENTACION
        self.assertEqual(ORIENTACION['estandar_doble_q_mitad'], 'doble')
        self.assertEqual(ORIENTACION['lineales_v_q_mitad'], 'v')
        self.assertEqual(ORIENTACION['difusion_lineal'], 'h')
        self.assertEqual(ORIENTACION['difusion_lineal_oculto'], 'h')
        self.assertNotIn('compuerta_regulacion', ORIENTACION)
        self.assertEqual(self.rejilla.mys_orientacion, 'h')
        self.rejilla.mys_guia_v_espaciado = 100
        # Vertical: guías 2 x largo, lamas 900 / 100 - 1 = 8 x ancho
        self.rejilla.tipo_rejilla = 'estandar_v'
        self.assertEqual(self.rejilla.mys_orientacion, 'v')
        lineas = dict(self.rejilla._mys_lineas(900, 200))
        self.assertAlmostEqual(lineas[self.guia], 1.8)
        self.assertAlmostEqual(lineas[self.lama], 1.6)
        # Doble: las dos, con la misma guía y lama
        self.rejilla.tipo_rejilla = 'estandar_doble'
        lineas = dict(self.rejilla._mys_lineas(900, 200))
        self.assertAlmostEqual(lineas[self.guia], 0.4 + 1.8)
        self.assertAlmostEqual(lineas[self.lama], 8.1 + 1.6)
        # Compuerta: sin orientación (siempre horizontal, con su fórmula); no admite guías
        self.rejilla.tipo_rejilla = 'compuerta_regulacion'
        self.assertFalse(self.rejilla.mys_orientacion)
        with self.assertRaisesRegex(UserError, 'no admite'):
            self.rejilla._mys_lineas(900, 200)

    def test_estandar_fijaciones(self):
        """Estándar horizontal, vertical y doble: 2 / 4 / 6 / 8 fijaciones según largo x alto, para cualquier fijación."""
        self.rejilla.mys_guia_v_espaciado = 20
        for tipo in ('estandar_h', 'estandar_v', 'estandar_doble'):
            self.rejilla.tipo_rejilla = tipo
            for largo, alto, esperado in ((900, 800, 2), (1000, 150, 2), (1000, 200, 4), (1000, 599, 4),
                                          (1000, 600, 6), (1000, 799, 6), (1000, 800, 8), (1000, 1000, 8)):
                lineas = dict(self.rejilla._mys_lineas(largo, alto))
                self.assertEqual(lineas[self.pestillo], esperado, f"{tipo} {largo} x {alto}")
                self.assertEqual(lineas[self.tornillo], esperado, f"{tipo} {largo} x {alto}")
        # Variante con fijación «Clip»: todas sus fijaciones llevan 2 más (4 / 6 / 8 / 10), también las de tipo vacío
        self.rejilla.tipo_rejilla = 'estandar_h'
        clip_v = self.env['product.attribute.value'].create({'name': 'Clip', 'attribute_id': self.fijacion.id})
        clip = self.env['product.product'].create({'name': 'Clip'})
        self.env['mys.bom.componente'].create({'product_tmpl_id': self.rejilla.id, 'tipo': 'fijacion',
                                               'product_id': clip.id, 'fijacion_value_id': clip_v.id})
        for largo, alto, esperado in ((900, 800, 4), (1000, 200, 6), (1000, 600, 8), (1000, 800, 10)):
            lineas = dict(self.rejilla._mys_lineas(largo, alto, fijacion=clip_v))
            self.assertEqual(lineas[clip], esperado, f"clip {largo} x {alto}")
            self.assertEqual(lineas[self.pestillo], esperado, f"pestillo (tipo vacío) {largo} x {alto}")
            self.assertEqual(lineas[self.tornillo], esperado, f"tornillo (tipo vacío) {largo} x {alto}")
        # Variante con otra fijación: sin el extra
        lineas = dict(self.rejilla._mys_lineas(1000, 800, fijacion=self.pestillo_v))
        self.assertEqual(lineas[self.pestillo], 8)
        self.assertNotIn(clip, lineas)
        # En otros tipos sigue mandando la distribución de la línea
        # (sin exigir la compuerta de la Q, que aquí no importa)
        from unittest.mock import patch
        from odoo.addons.mys_bom.models import product_template
        self.rejilla.tipo_rejilla = 'estandar_h_q'
        with patch.dict(product_template.REQUERIDOS, {'estandar_h_q': ('perfil', 'lama', 'guia')}), \
                patch.object(product_template, 'CON_COMPUERTA', ()):
            lineas = dict(self.rejilla._mys_lineas(900, 200))
        self.assertEqual(lineas[self.pestillo], 8)                 # escalonada: 4 + 2 x ceil(400 / 200)
        self.assertEqual(lineas[self.tornillo], 4)                 # fija

    def test_obligatorios(self):
        """Componentes obligatorios por tipo de rejilla: si falta alguno, error."""
        from odoo.addons.mys_bom.models.product_template import REQUERIDOS, TIPOS_REJILLA
        # Todos los tipos tienen obligatorios; las Q y Q mitad, además, la compuerta
        self.assertEqual({c for c, _n in TIPOS_REJILLA} - set(REQUERIDOS), set())
        self.assertEqual(REQUERIDOS['estandar_h_q'], ('perfil', 'lama', 'guia', 'compuerta'))
        self.assertEqual(REQUERIDOS['lineales_v_q_mitad'], ('perfil', 'lama', 'tubo', 'compuerta'))
        self.assertEqual(REQUERIDOS['estandar_h'], ('perfil', 'lama', 'guia'))
        self.assertIn('rueda_lama_grande', REQUERIDOS['compuerta_regulacion'])
        self.assertEqual(REQUERIDOS['lineal_sin_marco_h'], ('lama', 'tubo'))
        self.assertIn('guia', REQUERIDOS['difusion_lineal'])
        self.assertIn('perfil_lateral_oculto', REQUERIDOS['difusion_lineal_oculto'])
        self.rejilla.mys_guia_v_espaciado = 20
        for tipo in ('perfil', 'lama', 'guia'):
            rejilla = self.rejilla.copy()
            rejilla.mys_componente_ids.filtered(lambda l: l.tipo == tipo).unlink()
            for tipo_rejilla in ('estandar_h', 'estandar_v', 'estandar_doble', 'estandar_h_q', 'estandar_doble_q_mitad'):
                rejilla.tipo_rejilla = tipo_rejilla
                with self.assertRaises(UserError, msg=f"{tipo_rejilla}: {tipo}"):
                    rejilla._mys_lineas(900, 200)

    def test_estandar_vertical_y_doble(self):
        """Vertical: lamas del largo / espaciado V, de alto; guías 2 x largo. Doble: las dos cosas."""
        self.rejilla.mys_guia_v_espaciado = 25
        self.rejilla.tipo_rejilla = 'estandar_v'
        lineas = dict(self.rejilla._mys_lineas(1000, 600))
        self.assertAlmostEqual(lineas[self.guia], 2.0)              # 2 x 1000 mm
        self.assertAlmostEqual(lineas[self.lama], 39 * 0.6)         # 1000 / 25 - 1 = 39 lamas de 600 mm
        self.assertAlmostEqual(lineas[self.perfil], 2 * 1.031 + 2 * 0.631)
        self.rejilla.tipo_rejilla = 'estandar_doble'
        lineas = dict(self.rejilla._mys_lineas(1000, 600))
        self.assertAlmostEqual(lineas[self.guia], 1.2 + 2.0)        # 2 x 600 (H) + 2 x 1000 (V)
        self.assertAlmostEqual(lineas[self.lama], 29 * 1.0 + 39 * 0.6)  # 600 / 20 - 1 = 29 lamas de 1000 + las V
        self.assertEqual(lineas[self.pestillo], 6)
        # Sin espaciado vertical no se puede calcular
        self.rejilla.mys_guia_v_espaciado = 0
        with self.assertRaises(UserError):
            self.rejilla._mys_lineas(1000, 600)

    def test_variantes_rehechas(self):
        """Al añadir un atributo se rehacen las variantes: las LdM generadas de las borradas no se quedan
        sin variante (valdrían para todas), y Actualizar LdM limpia las que ya lo estuvieran."""
        self.rejilla.action_mys_update_bom()
        Bom = self.env['mrp.bom'].with_context(active_test=False)
        dominio = [('product_tmpl_id', '=', self.rejilla.id), ('mys_auto', '=', True)]
        self.assertEqual(Bom.search_count(dominio), 4)
        manual = Bom.create({'product_tmpl_id': self.rejilla.id, 'product_id': self.rejilla.product_variant_ids[0].id})
        self.rejilla.attribute_line_ids = [
            (0, 0, {'attribute_id': self.fijacion.id, 'value_ids': [(6, 0, self.fijacion.value_ids.ids)]})]
        self.assertEqual(len(self.rejilla.product_variant_ids), 8)
        self.assertFalse(Bom.search(dominio + [('product_id', '=', False)]))
        self.assertTrue(manual.exists())                            # las manuales no se tocan
        self.rejilla.action_mys_update_bom()
        boms = Bom.search(dominio)
        self.assertEqual(len(boms), 8)
        self.assertEqual(boms.product_id, self.rejilla.product_variant_ids)
        # Una huérfana de antes del arreglo se quita al actualizar
        huerfana = boms[0].copy({'product_id': False, 'mys_auto': True})
        accion = self.rejilla.action_mys_update_bom()
        self.assertFalse(huerfana.exists())
        self.assertIn('sin variante', accion['params']['message'])

    def test_atributo_vias(self):
        """El atributo de vías se asigna si existe, sin pisar uno ya puesto, y llega a la plantilla."""
        from odoo.addons.mys_bom import asignar_vias
        vias = self.env['product.attribute'].create({'name': 'Vías de difusión'})
        self.env.company.mys_vias_attribute_id = False
        asignar_vias(self.env)
        self.assertEqual(self.env.company.mys_vias_attribute_id, self.env['product.attribute'].search(
            [('name', '=ilike', 'Vías de difusión')], limit=1))
        self.env.company.mys_vias_attribute_id = vias
        otro = self.env['product.attribute'].create({'name': 'Vías'})
        asignar_vias(self.env)
        self.assertEqual(self.env.company.mys_vias_attribute_id, vias)
        self.assertEqual(self.rejilla.mys_vias_attribute_id, vias)
        settings = self.env['res.config.settings'].create({})
        self.assertEqual(settings.mys_vias_attribute_id, vias)

    def test_atributo_regulacion(self):
        from odoo.addons.mys_bom import asignar_regulacion
        regulacion = self.env['product.attribute'].create({'name': 'Regulación difusión'})
        self.env.company.mys_regulacion_attribute_id = False
        asignar_regulacion(self.env)
        # el nombre más concreto gana aunque exista otro «Regulación»
        self.assertEqual(self.env.company.mys_regulacion_attribute_id, self.env['product.attribute'].search(
            [('name', '=ilike', 'Regulación difusión')], limit=1))
        self.env.company.mys_regulacion_attribute_id = regulacion
        self.assertEqual(self.rejilla.mys_regulacion_attribute_id, regulacion)
        self.assertEqual(self.env['res.config.settings'].create({}).mys_regulacion_attribute_id, regulacion)

    def test_atributo_regulacion_compuerta(self):
        """Compuerta: atributo «Regulación» propio; se asigna si existe y sobra en los demás tipos."""
        from odoo.addons.mys_bom import asignar_regulacion_compuerta
        company = self.env.company
        company.mys_regulacion_compuerta_attribute_id = False
        asignar_regulacion_compuerta(self.env)
        esperado = self.env['product.attribute'].search(
            ['|', '|', ('name', '=ilike', 'Regulación compuerta'), ('name', '=ilike', 'Regulación'),
             ('name', '=ilike', 'Regulacion')], limit=1)
        if not self.env['product.attribute'].search([('name', '=ilike', 'Regulación compuerta')]):
            self.assertEqual(bool(company.mys_regulacion_compuerta_attribute_id), bool(esperado))
        regulacion = self.env['product.attribute'].create({
            'name': 'Regulación compuerta test', 'value_ids': [(0, 0, {'name': 'Palanca'}), (0, 0, {'name': 'Tornillo'})]})
        company.mys_regulacion_compuerta_attribute_id = regulacion
        company.mys_regulacion_attribute_id = False
        self.assertEqual(self.env['res.config.settings'].create({}).mys_regulacion_compuerta_attribute_id, regulacion)
        self.assertEqual(self.rejilla.mys_regulacion_compuerta_attribute_id, regulacion)
        linea = [(0, 0, {'attribute_id': regulacion.id, 'value_ids': [(6, 0, regulacion.value_ids.ids)]})]
        compuerta = self.rejilla.copy({'name': 'Compuerta', 'tipo_rejilla': 'compuerta_regulacion'})
        compuerta.attribute_line_ids = linea
        self.assertFalse(compuerta._mys_atributos_sobrantes())
        estandar = self.rejilla.copy({'name': 'Estándar con regulación'})
        estandar.attribute_line_ids = linea
        self.assertEqual(estandar._mys_atributos_sobrantes(), regulacion)

    def test_lineales_tubos(self):
        """Lineales: sin guías; tubos en sentido contrario a las lamas, de la longitud de las guías,
        largo de lama // espaciado tubos y mínimo 2."""
        tubo = self.env['product.product'].create({'name': 'Tubo', 'uom_id': self.env.ref('uom.product_uom_meter').id})
        nueva = self.env['product.template'].create({'name': 'Nueva'})
        self.assertEqual((nueva.mys_guia_h_espaciado, nueva.mys_guia_v_espaciado, nueva.mys_tubo_espaciado), (20, 20, 400))
        self.rejilla.tipo_rejilla = 'lineales_h'
        self.assertTrue(self.rejilla.mys_es_lineal)
        codigos = set(self.rejilla.mys_tipo_componente_ids.mapped('code'))
        self.assertIn('tubo', codigos)
        self.assertFalse({'guia', 'guia_ajuste'} & codigos)
        # Con guía: no la admite
        with self.assertRaises(UserError):
            self.rejilla._mys_lineas(1000, 200)
        self.rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'guia').unlink()
        # Sin tubo: obligatorio
        with self.assertRaises(UserError):
            self.rejilla._mys_lineas(1000, 200)
        self.rejilla.mys_componente_ids = [(0, 0, {'tipo': 'tubo', 'product_id': tubo.id})]
        # Horizontal: lamas de 1000 -> 1000 // 400 = 2 tubos de alto (200 mm)
        self.assertAlmostEqual(dict(self.rejilla._mys_lineas(1000, 200))[tubo], 0.4)
        self.assertAlmostEqual(dict(self.rejilla._mys_lineas(1200, 200))[tubo], 0.6)   # 3 tubos
        self.assertAlmostEqual(dict(self.rejilla._mys_lineas(500, 200))[tubo], 0.4)    # mínimo 2
        self.assertAlmostEqual(dict(self.rejilla._mys_lineas(1600, 200))[tubo], 0.8)   # 4 tubos
        # Vertical (sin marco): lamas de alto 1200 -> 3 tubos de largo 500 mm
        self.rejilla.write({'tipo_rejilla': 'lineal_sin_marco_v', 'mys_guia_v_espaciado': 20})
        self.assertTrue(self.rejilla.mys_sin_marco)
        self.assertNotIn('perfil', self.rejilla.mys_tipo_componente_ids.mapped('code'))
        with self.assertRaises(UserError):   # sin marco: no admite perfil
            self.rejilla._mys_lineas(500, 1200)
        self.rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'perfil').unlink()
        lineas = dict(self.rejilla._mys_lineas(500, 1200))
        self.assertAlmostEqual(lineas[tubo], 1.5)
        self.assertNotIn(self.perfil, lineas)
        # Un tubo en una rejilla no lineal: no lo admite
        self.rejilla.mys_componente_ids = [(0, 0, {'tipo': 'perfil', 'product_id': self.perfil.id})]
        self.rejilla.tipo_rejilla = 'estandar_h'
        with self.assertRaises(UserError):
            self.rejilla._mys_lineas(1000, 200)

    def _rejilla_difusion(self, tipo):
        """Copia de la rejilla como difusión: solo largo (400 / 1000 / 1200) y vías (1 / 3), sin alto;
        puente de montaje con variantes de vías."""
        metro = self.env.ref('uom.product_uom_meter')
        Product = self.env['product.product']
        self.intermedio = Product.create({'name': 'Perfil intermedio', 'uom_id': metro.id})
        self.lateral = Product.create({'name': 'Perfil lateral', 'uom_id': metro.id})
        vias = self.env['product.attribute'].create({'name': 'Vías test', 'value_ids': [
            (0, 0, {'name': '1 vía'}), (0, 0, {'name': '3 vías'})]})
        self.env.company.write({'mys_vias_attribute_id': vias.id,
                                'mys_altura_difusor_lineal': 50, 'mys_altura_difusor_oculto': 100})
        puente = self.env['product.template'].create({
            'name': 'Puente', 'attribute_line_ids': [(0, 0, {'attribute_id': vias.id, 'value_ids': [(6, 0, vias.value_ids.ids)]})]})
        self.puente_1, self.puente_3 = (puente.product_variant_ids.filtered(
            lambda v, n=n: v.product_template_attribute_value_ids.name == n) for n in ('1 vía', '3 vías'))
        self.largo.value_ids = [(0, 0, {'name': n}) for n in ('400', '1000', '1200')]
        rejilla = self.rejilla.copy({'name': 'Difusor'})
        rejilla.tipo_rejilla = tipo   # al cambiar el tipo, la altura vía toma la de Ajustes
        rejilla.attribute_line_ids = [
            (1, rejilla.attribute_line_ids.filtered(lambda l: l.attribute_id == self.largo).id,
             {'value_ids': [(6, 0, self.largo.value_ids.filtered(lambda v: v.name in ('400', '1000', '1200')).ids)]}),
            (2, rejilla.attribute_line_ids.filtered(lambda l: l.attribute_id == self.ancho).id),
            (0, 0, {'attribute_id': vias.id, 'value_ids': [(6, 0, vias.value_ids.ids)]}),
        ]
        self.via_1, self.via_3 = vias.value_ids
        rejilla.mys_componente_ids = [
            (0, 0, {'tipo': 'perfil_intermedio', 'product_id': self.intermedio.id}),
            # una línea de puente por cada vía (columna Vía)
            (0, 0, {'tipo': 'puente_montaje', 'product_id': self.puente_1.id, 'vias_value_id': self.via_1.id}),
            (0, 0, {'tipo': 'puente_montaje', 'product_id': self.puente_3.id, 'vias_value_id': self.via_3.id}),
        ]
        return rejilla

    def test_difusion_lineal(self):
        """Difusión lineal: alto = altura vía x vías; 2 lamas por vía del largo; guías por lama, una por
        extremo de cada tramo de 500 mm; puentes (variante de sus vías) mínimo 2, uno más cada 500 mm."""
        rejilla = self._rejilla_difusion('difusion_lineal')
        self.assertEqual(rejilla.mys_altura_via, 50)
        self.assertEqual(rejilla.mys_orientacion, 'h')
        self.assertTrue(rejilla.mys_es_difusion)
        self.assertFalse(rejilla.mys_sin_sobremedida)
        rejilla.action_mys_update_bom()
        # 1200 x 3 vías: alto 150
        bom = self._bom(self._variante(rejilla, '1200', '3 vías'))
        self.assertAlmostEqual(self._qty(bom, self.perfil), 2 * 1.231 + 2 * 0.181, places=2)
        self.assertAlmostEqual(self._qty(bom, self.intermedio), 2.4)          # 2 x 1,2 m
        self.assertEqual(self._qty(bom, self.puente_3), 3)                     # 1200: 3 puentes de 3 vías
        self.assertFalse(self._qty(bom, self.puente_1))
        self.assertAlmostEqual(self._qty(bom, self.lama), 6 * 1.2)            # 3 vías x 2 lamas de 1,2 m
        self.assertEqual(self._qty(bom, self.guia), 6 * 4)                     # 3 tramos: 4 guías por lama
        # 1000 x 1 vía: 2 tramos de 500
        bom = self._bom(self._variante(rejilla, '1000', '1 vía'))
        self.assertFalse(self._qty(bom, self.intermedio))
        self.assertEqual(self._qty(bom, self.puente_1), 3)
        self.assertEqual(self._qty(bom, self.guia), 2 * 3)
        self.assertAlmostEqual(self._qty(bom, self.lama), 2.0)
        self.assertAlmostEqual(self._qty(bom, self.perfil), 2 * 1.031 + 2 * 0.081, places=2)
        # 400 x 1 vía: mínimo 2 puentes, 1 tramo
        bom = self._bom(self._variante(rejilla, '400', '1 vía'))
        self.assertEqual(self._qty(bom, self.puente_1), 2)
        self.assertEqual(self._qty(bom, self.guia), 2 * 2)
        # Puentes: 999 -> 2, 1500 -> 4, 2000 -> 5
        for largo, esperado in ((999, 2), (1500, 4), (2000, 5)):
            self.assertEqual(dict(rejilla._mys_lineas(largo, None, vias=1))[self.puente_1], esperado, largo)
        # Sin guía: error (difusión también la exige)
        guia = rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'guia')
        guia_vals = {'tipo': 'guia', 'product_id': guia.product_id.id}
        guia.unlink()
        with self.assertRaisesRegex(UserError, 'Guía'):
            rejilla._mys_lineas(1000, None, vias=1)
        rejilla.mys_componente_ids = [(0, 0, guia_vals)]
        # Sin atributo Alto no se avisa; con él, sobra (en difusión el alto sale de altura vía x vías)
        self.assertFalse(rejilla._mys_atributos_sobrantes())
        self.assertNotIn('no usa el atributo', rejilla.action_mys_update_bom()['params']['message'])
        rejilla.attribute_line_ids = [(0, 0, {'attribute_id': self.ancho.id, 'value_ids': [(6, 0, self.ancho.value_ids[:1].ids)]})]
        self.assertEqual(rejilla._mys_atributos_sobrantes(), self.ancho)
        accion = rejilla.action_mys_update_bom()
        self.assertIn('no usa el atributo', accion['params']['message'])
        self.assertEqual(accion['params']['type'], 'warning')
        rejilla.attribute_line_ids.filtered(lambda l: l.attribute_id == self.ancho).unlink()
        # Fuera de difusión sobran vías (y regulación)
        self.assertEqual(self.rejilla._mys_atributos_sobrantes(), self.env['product.attribute'])
        estandar = self.rejilla.copy({'name': 'Estándar con vías'})
        estandar.attribute_line_ids = [(0, 0, {'attribute_id': self.env.company.mys_vias_attribute_id.id,
                                               'value_ids': [(6, 0, self.via_1.ids)]})]
        self.assertEqual(estandar._mys_atributos_sobrantes(), self.env.company.mys_vias_attribute_id)
        # Sin línea de puente para esas vías: error
        with self.assertRaises(UserError):
            rejilla._mys_lineas(1000, None, vias=2)
        # Puente repetido para la misma vía y color: no se puede
        with self.assertRaises(ValidationError):
            rejilla.mys_componente_ids = [(0, 0, {'tipo': 'puente_montaje', 'product_id': self.puente_3.id,
                                                  'vias_value_id': self.via_3.id})]
        # Falta la línea de una de las vías de la rejilla: Actualizar LdM avisa antes de generar
        rejilla.mys_componente_ids.filtered(lambda l: l.vias_value_id == self.via_3).unlink()
        with self.assertRaisesRegex(UserError, '3 vías'):
            rejilla.action_mys_update_bom()
        rejilla.mys_componente_ids.filtered(lambda l: l.tipo == 'puente_montaje').unlink()
        with self.assertRaises(UserError):
            rejilla._mys_lineas(1000, None, vias=1)
        # Sin vías: bloqueo
        with self.assertRaises(UserError):
            rejilla._mys_lineas(400, None)
        rejilla.attribute_line_ids.filtered(lambda l: l.attribute_id == self.env.company.mys_vias_attribute_id).unlink()
        with self.assertRaises(UserError):
            rejilla.action_mys_update_bom()

    def test_difusion_lineal_oculta(self):
        """Oculta: altura vía 100; 1 lama por vía; perfil solo horizontal sin sobremedida; perfil lateral 2 x alto."""
        rejilla = self._rejilla_difusion('difusion_lineal_oculto')
        self.assertEqual(rejilla.mys_altura_via, 100)
        self.assertTrue(rejilla.mys_sin_sobremedida)
        self.assertIn('perfil_lateral_oculto', rejilla.mys_tipo_componente_ids.mapped('code'))
        self.assertNotIn('perfil_lateral_oculto', self.rejilla.mys_tipo_componente_ids.mapped('code'))
        self.assertNotIn('puente_montaje', self.rejilla.mys_tipo_componente_ids.mapped('code'))
        rejilla.mys_componente_ids = [(0, 0, {'tipo': 'perfil_lateral_oculto', 'product_id': self.lateral.id})]
        lineas = dict(rejilla._mys_lineas(1200, None, vias=3))
        self.assertAlmostEqual(lineas[self.perfil], 2.4)                      # 2 x 1200, sin sobremedida
        self.assertAlmostEqual(lineas[self.lateral], 0.6)                     # 2 x (100 x 3)
        self.assertAlmostEqual(lineas[self.intermedio], 2.4)
        self.assertAlmostEqual(lineas[self.lama], 3 * 1.2)                    # 1 lama por vía
        self.assertEqual(lineas[self.guia], 3 * 4)
        self.assertEqual(lineas[self.puente_3], 3)
        # La altura vía se puede cambiar en el producto
        rejilla.mys_altura_via = 120
        self.assertAlmostEqual(dict(rejilla._mys_lineas(1200, None, vias=3))[self.lateral], 0.72)
        # Ajustes
        settings = self.env['res.config.settings'].create({})
        self.assertEqual((settings.mys_altura_difusor_lineal, settings.mys_altura_difusor_oculto), (50, 100))

    def test_sin_formula(self):
        """Los tipos aún sin fórmula se pueden poner, pero no suman en la LdM (se avisa)."""
        ajuste = self.env['product.product'].create({'name': 'Lama de ajuste'})
        self.rejilla.mys_componente_ids = [(0, 0, {'tipo': 'lama_ajuste', 'product_id': ajuste.id})]
        accion = self.rejilla.action_mys_update_bom()
        self.assertIn('Lama de ajuste', accion['params']['message'])
        self.assertFalse(self._qty(self._bom(self._variante(self.rejilla, '900', '200')), ajuste))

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

    # ------------------------------------------------------------------ compuertas

    def _compuerta(self, con_regulacion=True):
        """Compuerta regulación suelta, 500/900 x 100/200, con todos sus componentes; regulación Palanca/Tornillo."""
        Product = self.env['product.product']
        metro = self.env.ref('uom.product_uom_meter')
        self.regulacion = self.env['product.attribute'].create({
            'name': 'Regulación test', 'value_ids': [(0, 0, {'name': n}) for n in ('Palanca', 'Tornillo')]})
        self.palanca_v, self.tornillo_reg_v = self.regulacion.value_ids
        self.env.company.mys_regulacion_compuerta_attribute_id = self.regulacion
        p = {codigo: Product.create({'name': codigo, 'uom_id': metro.id if codigo in ('lateral', 'lama_ajuste') else
                                     self.env.ref('uom.product_uom_unit').id})
             for codigo in ('lateral', 'lama_ajuste', 'palanca', 'tornillo_reg', 'rueda_inicio', 'rueda_lama',
                            'tope_lama', 'final_d', 'final_i', 'tope_fina')}
        self.p = p
        lineas = [
            ('perfil', self.perfil), ('perfil_lateral_oculto', p['lateral']), ('lama', self.lama),
            ('lama_ajuste', p['lama_ajuste']), ('rueda_inicio', p['rueda_inicio']),
            ('rueda_lama_grande', p['rueda_lama']), ('tope_lama_compuerta', p['tope_lama']),
            ('final_rueda_dcha', p['final_d']), ('final_rueda_izda', p['final_i']),
            ('tope_final_lama_fina', p['tope_fina']),
        ]
        vals = [(0, 0, {'tipo': t, 'product_id': prod.id}) for t, prod in lineas]
        vals.append((0, 0, {'tipo': 'otros', 'product_id': self.tornillo.id, 'cantidad': 8}))
        atributos = [
            (0, 0, {'attribute_id': self.largo.id, 'value_ids': [(6, 0, self.largo.value_ids.ids)]}),
            (0, 0, {'attribute_id': self.ancho.id, 'value_ids': [(6, 0, self.ancho.value_ids.ids)]}),
        ]
        if con_regulacion:
            vals += [(0, 0, {'tipo': 'regulacion', 'product_id': p['palanca'].id, 'regulacion_value_id': self.palanca_v.id}),
                     (0, 0, {'tipo': 'regulacion', 'product_id': p['tornillo_reg'].id,
                             'regulacion_value_id': self.tornillo_reg_v.id, 'cantidad': 2})]
            atributos.append((0, 0, {'attribute_id': self.regulacion.id, 'value_ids': [(6, 0, self.regulacion.value_ids.ids)]}))
        return self.env['product.template'].create({
            'name': 'Compuerta test', 'is_storable': True, 'tipo_rejilla': 'compuerta_regulacion',
            'mys_guia_h_espaciado': 20, 'attribute_line_ids': atributos, 'mys_componente_ids': vals,
        })

    def test_compuerta(self):
        """Compuerta regulación: perfiles sin sobremedida, lamas tras el inicio de rueda, lama de ajuste, regulación, ruedas y topes."""
        compuerta = self._compuerta()
        self.assertTrue(compuerta.mys_es_compuerta)
        self.assertTrue(compuerta.mys_sin_sobremedida)
        self.assertEqual(set(compuerta.mys_tipo_componente_ids.mapped('code')), {
            'perfil', 'perfil_lateral_oculto', 'lama', 'lama_ajuste', 'regulacion', 'rueda_inicio',
            'rueda_lama_grande', 'tope_lama_compuerta', 'final_rueda_dcha', 'final_rueda_izda',
            'tope_final_lama_fina', 'otros'})
        # Ni las rejillas normales ven los tipos de compuerta, ni la Compuerta (solo en las Q)
        self.assertFalse({'regulacion', 'compuerta', 'rueda_inicio'} & set(self.rejilla._mys_tipos_componente()))
        self.assertEqual(compuerta.mys_componente_ids.filtered(lambda l: l.tipo == 'regulacion')[0].cantidad, 1)
        p = self.p
        # 900 x 200 con palanca
        lineas = dict(compuerta._mys_lineas(900, 200, regulacion=self.palanca_v))
        self.assertAlmostEqual(lineas[self.perfil], 1.8)               # 2 x 900, sin sobremedida
        self.assertAlmostEqual(lineas[p['lateral']], 0.4)              # 2 x 200
        self.assertEqual(compuerta.mys_compuerta_inicio_rueda, 30)
        self.assertAlmostEqual(lineas[self.lama], 8 * 0.9)             # (200 - 30) / 20 = 8,5 -> 8
        self.assertAlmostEqual(lineas[p['lama_ajuste']], 0.9)          # 1 del largo
        self.assertEqual(lineas[p['palanca']], 1)
        self.assertNotIn(p['tornillo_reg'], lineas)
        self.assertEqual(lineas[p['rueda_inicio']], 1)
        self.assertEqual(lineas[p['rueda_lama']], 2)                   # 900 -> 2 tramos de 500
        self.assertEqual(lineas[p['tope_lama']], 3)                    # 200 / 50 - 1
        self.assertEqual(lineas[p['final_d']], 1)                      # largo 900 / 50 = 18, par -> derecha
        self.assertNotIn(p['final_i'], lineas)
        self.assertEqual(lineas[p['tope_fina']], 1)
        self.assertEqual(lineas[self.tornillo], 8)
        # 500 x 150 con tornillo (cantidad 2 en su línea)
        lineas = dict(compuerta._mys_lineas(500, 150, regulacion=self.tornillo_reg_v))
        self.assertAlmostEqual(lineas[self.lama], 5 * 0.5)             # (150 - 30) / 20 = 6 exacto -> 5
        self.assertEqual(lineas[p['tornillo_reg']], 2)
        self.assertEqual(lineas[p['rueda_lama']], 1)
        self.assertEqual(lineas[p['tope_lama']], 2)                    # 150 / 50 - 1
        self.assertEqual(lineas[p['final_d']], 1)                      # largo 500 / 50 = 10, par -> derecha
        self.assertNotIn(p['final_i'], lineas)
        # El final depende del largo, no del alto: 450 x 200 -> 9, impar -> izquierda
        lineas = dict(compuerta._mys_lineas(450, 200, regulacion=self.palanca_v))
        self.assertEqual(lineas[p['final_i']], 1)
        self.assertNotIn(p['final_d'], lineas)
        # Inicio rueda y espaciado editables: (200 - 40) / 25 = 6,4 -> 6; (150 - 50) / 25 = 4 exacto -> 3
        compuerta.write({'mys_compuerta_inicio_rueda': 40, 'mys_guia_h_espaciado': 25})
        lineas = dict(compuerta._mys_lineas(900, 200, regulacion=self.palanca_v))
        self.assertAlmostEqual(lineas[self.lama], 6 * 0.9)
        self.assertAlmostEqual(lineas[p['lama_ajuste']], 0.9)
        compuerta.mys_compuerta_inicio_rueda = 50
        lineas = dict(compuerta._mys_lineas(900, 150, regulacion=self.palanca_v))
        self.assertAlmostEqual(lineas[self.lama], 3 * 0.9)
        # Sin sitio para lamas normales: solo la de ajuste
        compuerta.mys_compuerta_inicio_rueda = 150
        lineas = dict(compuerta._mys_lineas(900, 150, regulacion=self.palanca_v))
        self.assertNotIn(self.lama, lineas)
        self.assertAlmostEqual(lineas[p['lama_ajuste']], 0.9)
        compuerta.write({'mys_compuerta_inicio_rueda': 30, 'mys_guia_h_espaciado': 20})
        # LdM de todas las variantes; la lama de ajuste no sale como «sin fórmula»
        accion = compuerta.action_mys_update_bom()
        self.assertNotIn('sin fórmula', accion['params']['message'])
        self.assertEqual(len(self.env['mrp.bom'].search([('product_tmpl_id', '=', compuerta.id)])), 8)
        # Falta la línea de una regulación: error
        compuerta.mys_componente_ids.filtered(lambda l: l.regulacion_value_id == self.tornillo_reg_v).unlink()
        with self.assertRaisesRegex(UserError, 'Tornillo'):
            compuerta.action_mys_update_bom()
        # Ruedas y topes obligatorios
        compuerta.mys_componente_ids.filtered(lambda l: l.tipo == 'rueda_lama_grande').unlink()
        with self.assertRaisesRegex(UserError, 'Rueda compuerta lama grande'):
            compuerta._mys_lineas(900, 200, regulacion=self.palanca_v)

    def test_compuerta_sin_regulacion(self):
        """Sin atributo de regulación no lleva regulación; con líneas de regulación y sin atributo, error."""
        compuerta = self._compuerta(con_regulacion=False)
        compuerta.action_mys_update_bom()
        self.assertEqual(len(self.env['mrp.bom'].search([('product_tmpl_id', '=', compuerta.id)])), 4)
        compuerta.mys_componente_ids = [(0, 0, {'tipo': 'regulacion', 'product_id': self.p['palanca'].id,
                                                'regulacion_value_id': self.palanca_v.id})]
        with self.assertRaisesRegex(UserError, 'no tiene el atributo'):
            compuerta.action_mys_update_bom()

    def test_compuerta_integrada(self):
        """Q: la variante de la compuerta de la medida de la rejilla; Q mitad: de la mitad del largo."""
        compuerta = self._compuerta()
        Value = self.env['product.attribute.value']
        v450 = Value.create({'attribute_id': self.largo.id, 'name': '450'})
        compuerta.attribute_line_ids.filtered(lambda l: l.attribute_id == self.largo).value_ids = [(4, v450.id)]
        rejilla = self.rejilla.copy({'name': 'Rejilla Q', 'tipo_rejilla': 'estandar_h_q'})
        self.assertIn('compuerta', rejilla._mys_tipos_componente())
        # Sin compuerta: obligatoria
        with self.assertRaisesRegex(UserError, 'Compuerta'):
            rejilla._mys_lineas(900, 200)
        cualquiera = compuerta.product_variant_ids[0]
        rejilla.mys_componente_ids = [(0, 0, {'tipo': 'compuerta', 'product_id': cualquiera.id})]

        def compuerta_de(lineas):
            return [p for p in lineas if p.product_tmpl_id == compuerta]

        lineas = dict(rejilla._mys_lineas(900, 200))
        elegida, = compuerta_de(lineas)
        self.assertEqual(lineas[elegida], 1)
        self.assertEqual(set(elegida.product_template_attribute_value_ids.mapped('name')), {'900', '200', 'Palanca'})
        # Q mitad: 900 / 2 = 450
        rejilla.tipo_rejilla = 'estandar_doble_q_mitad'
        rejilla.mys_guia_v_espaciado = 20
        elegida, = compuerta_de(dict(rejilla._mys_lineas(900, 200)))
        self.assertEqual(set(elegida.product_template_attribute_value_ids.mapped('name')), {'450', '200', 'Palanca'})
        # 500 / 2 = 250: no existe, error
        with self.assertRaisesRegex(UserError, '250 x 100'):
            rejilla._mys_lineas(500, 100)
        # Si la rejilla tiene el mismo atributo (regulación), la del mismo valor
        rejilla.tipo_rejilla = 'estandar_h_q'
        rejilla.attribute_line_ids = [(0, 0, {'attribute_id': self.regulacion.id,
                                              'value_ids': [(6, 0, self.tornillo_reg_v.ids)]})]
        variante = rejilla.product_variant_ids.filtered(
            lambda v: set(v.product_template_attribute_value_ids.mapped('name')) == {'900', '200', 'Tornillo'})
        elegida, = compuerta_de(dict(rejilla._mys_lineas(900, 200, variant=variante)))
        self.assertEqual(set(elegida.product_template_attribute_value_ids.mapped('name')), {'900', '200', 'Tornillo'})
        # Y desde el botón
        rejilla.action_mys_update_bom()
        self.assertEqual(self._qty(self._bom(variante), elegida), 1)
