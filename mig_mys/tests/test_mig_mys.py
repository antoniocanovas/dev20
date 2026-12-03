from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestMigMys(TransactionCase):

    def test_importar_cliente_y_direccion(self):
        """Lo mismo que hace la importación por CSV: ids externos, provincia, NIF y archivado."""
        Partner = self.env['res.partner']
        res = Partner.load(
            ['id', 'name', 'vat', 'zip', 'state_id/id', 'country_id/id', 'active', 'customer_rank',
             'mig_origen', 'mig_id_cliente', 'mig_bloqueado', 'mig_cli_riesgo'],
            [['mysair_import.test_cli', 'Cliente test SL', 'ESB12345674', '30500', 'base.state_es_mu',
              'base.es', '0', '1', 'cliente', '99999', '1', '3000']],
        )
        self.assertFalse(res['messages'], res['messages'])
        cli = self.env.ref('mysair_import.test_cli')
        self.assertFalse(cli.active)
        self.assertTrue(cli.mig_bloqueado)
        self.assertEqual(cli.vat, 'ESB12345674')
        self.assertEqual(cli.state_id.code, 'MU')
        self.assertEqual(cli.mig_cli_riesgo, 3000)
        res = Partner.load(
            ['id', 'name', 'parent_id/id', 'type', 'mig_origen'],
            [['mysair_import.test_dir', 'Almacén test', 'mysair_import.test_cli', 'other', 'direccion']],
        )
        self.assertFalse(res['messages'], res['messages'])
        self.assertEqual(self.env.ref('mysair_import.test_dir').parent_id, cli)

    def test_plazos_de_pago(self):
        """Los plazos creados por el módulo suman el 100 % y se asignan por id externo al importar."""
        for xid in ('mig_mys.pt_60', 'mig_mys.pt_30_60', 'mig_mys.pt_30_60_90'):
            plazo = self.env.ref(xid)
            self.assertAlmostEqual(sum(plazo.line_ids.mapped('value_amount')), 100.0)
        res = self.env['res.partner'].load(
            ['id', 'name', 'property_payment_term_id/id', 'property_supplier_payment_term_id/id'],
            [['mysair_import.test_pt', 'Plazo test', 'mig_mys.pt_85', 'account.account_payment_term_immediate']],
        )
        self.assertFalse(res['messages'], res['messages'])
        socio = self.env.ref('mysair_import.test_pt')
        self.assertEqual(socio.property_payment_term_id, self.env.ref('mig_mys.pt_85'))
        self.assertEqual(socio.property_supplier_payment_term_id, self.env.ref('account.account_payment_term_immediate'))

    def test_clientes_y_proveedores_son_empresa(self):
        """Cliente con DNI (autónomo) o sin NIF: empresa; contacto suelto con DNI: persona."""
        Partner = self.env['res.partner']
        es = self.env.ref('base.es')
        dni = Partner.create({'name': 'Autónomo test', 'vat': 'ES12345678Z', 'country_id': es.id, 'mig_origen': 'cliente'})
        sin_nif = Partner.create({'name': 'Proveedor sin NIF', 'mig_origen': 'proveedor'})
        suelto = Partner.create({'name': 'Suelto test', 'vat': 'ES12345678Z', 'country_id': es.id, 'mig_origen': 'contacto'})
        self.assertTrue(dni.is_company)
        self.assertTrue(sin_nif.is_company)
        self.assertFalse(suelto.is_company)

    def test_importar_productos(self):
        """Como 1_categorias.csv y 2_productos.csv: familia/subfamilia, precios y campos mig_*."""
        res = self.env['product.category'].load(
            ['id', 'name', 'parent_id/id'],
            [['mysair_import.test_cat', 'VENTILACION TEST', ''],
             ['mysair_import.test_cat_sub', 'MYS AIR TEST', 'mysair_import.test_cat']],
        )
        self.assertFalse(res['messages'], res['messages'])
        res = self.env['product.product'].load(
            ['id', 'name', 'default_code', 'description_sale', 'categ_id/id', 'standard_price', 'list_price',
             'type', 'is_storable', 'mig_migrado', 'mig_id_familia', 'mig_comision_venta', 'mig_precio_neto_especial',
             'mig_codigo_etiqueta', 'mig_fijacion', 'mig_color', 'mig_garantia', 'mig_garantia_unidad',
             'mig_articulo_web', 'mig_medida_rejilla', 'mig_peso_plastico_embalaje'],
            [['mysair_import.test_prod', 'MA-TEST', 'TEST01011', 'REJILLA TEST 400x250', 'mysair_import.test_cat_sub',
              '2.24', '33.1', 'consu', '1', '1', '010', 'H', '19.86', 'LCM', 'C', 'B', '24', 'M', '1',
              '400x250', '0.025872']],
        )
        self.assertFalse(res['messages'], res['messages'])
        prod = self.env.ref('mysair_import.test_prod')
        self.assertEqual(prod.default_code, 'TEST01011')
        self.assertEqual(prod.description_sale, 'REJILLA TEST 400x250')
        self.assertEqual(prod.categ_id.complete_name, 'VENTILACION TEST / MYS AIR TEST')
        self.assertEqual(prod.standard_price, 2.24)
        self.assertEqual(prod.lst_price, 33.1)
        self.assertEqual(prod.mig_medida_rejilla, '400x250')
        self.assertAlmostEqual(prod.mig_peso_plastico_embalaje, 0.025872, places=6)
        self.assertEqual(prod.mig_garantia, 24)
        self.assertEqual((prod.mig_fijacion, prod.mig_color), ('C', 'B'))  # Clip, Blanco
        # el formulario de producto (plantilla) ve los mismos datos
        self.assertTrue(prod.product_tmpl_id.mig_migrado)
        self.assertEqual(prod.product_tmpl_id.mig_codigo_etiqueta, 'LCM')
        self.assertEqual(self.env['product.template'].search([('mig_migrado', '=', True), ('default_code', '=', 'TEST01011')]),
                         prod.product_tmpl_id)

    def test_pvp_variante(self):
        """Cada variante con su PVP: es su precio de venta y el que usa una lista de precios."""
        attr = self.env['product.attribute'].create({'name': 'Largo test', 'value_ids': [
            (0, 0, {'name': '200'}), (0, 0, {'name': '300'})]})
        tmpl = self.env['product.template'].create({'name': 'MA-TEST', 'list_price': 10, 'attribute_line_ids': [
            (0, 0, {'attribute_id': attr.id, 'value_ids': [(6, 0, attr.value_ids.ids)]})]})
        v200, v300 = tmpl.product_variant_ids.sorted(lambda p: p.product_template_attribute_value_ids.name)
        v200.pvp_variante = 25.5
        self.assertEqual(v200.lst_price, 25.5)
        self.assertEqual(v300.lst_price, 10)
        v300.lst_price = 31  # editar el precio de una variante guarda su PVP, no cambia la plantilla
        self.assertEqual(v300.pvp_variante, 31)
        self.assertEqual(tmpl.list_price, 10)
        lista = self.env['product.pricelist'].create({'name': 'Test', 'item_ids': [
            (0, 0, {'compute_price': 'discount', 'price_discount': 10, 'applied_on': '3_global'})]})
        self.assertAlmostEqual(lista._get_product_price(v200, 1.0), 22.95)

    def test_cargar_producto_tarifa(self):
        """Una rejilla de la tarifa: variantes Largo × Alto × Color × Fijación, activas y archivadas, PVP y referencia."""
        import base64
        png = base64.b64encode(base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==')).decode()
        art = {'id': 'mysair_import.prod_test_ma99', 'default_code': 'MA99200X100CB', 'standard_price': '3.5',
               'list_price': '11.0', 'mig_color': 'B', 'mig_fijacion': 'C', 'mig_garantia': '', 'mig_articulo_web': '0'}
        p = {'nombre': 'MA99TEST', 'descripcion': 'REJILLA TEST', 'categoria': '',
             'description_ecommerce': '<p>REJILLA TEST<br>Nota.</p>', 'foto': 'f.png', 'medios': [['t.png', None]],
             'fijaciones': ['C', 'P'], 'colores': ['B'], 'largos': [200, 250], 'altos': [100],
             'variantes': [dict({'largo': 200, 'alto': 100, 'color': 'B', 'fijacion': 'C', 'activa': True}, **art)] + [
                 {'largo': l, 'alto': 100, 'color': 'B', 'fijacion': f, 'activa': False}
                 for l, f in ((200, 'P'), (250, 'C'), (250, 'P'))]}
        Tarifa = self.env['mig_mys.tarifa']
        for _vez in range(2):  # relanzable: la segunda vez no duplica
            res = Tarifa.cargar_producto(p, {'f.png': png, 't.png': png})
        self.assertEqual((res['activas'], res['archivadas'], res['sin_variante']), (1, 3, 0))
        tmpl = self.env.ref('mysair_import.tmpl_ma99test')
        self.assertEqual(len(tmpl.with_context(active_test=False).product_variant_ids), 4)
        var = self.env.ref('mysair_import.prod_test_ma99')
        self.assertEqual((var.default_code, var.lst_price, var.standard_price, var.active), ('MA99200X100CB', 11.0, 3.5, True))
        self.assertEqual(tmpl.product_variant_ids, var)
        self.assertEqual(len(tmpl.product_template_image_ids), 2)
        if 'description_ecommerce' in tmpl._fields:
            self.assertIn('Nota.', str(tmpl.description_ecommerce))
        self.assertEqual(self.env['mig_mys.tarifa'].verificar()['productos'] >= 1, True)

    def test_cargar_articulo_tarifa(self):
        """Artículo de una tarifa sin variantes: datos, empaquetado «Palet de 260» y galería; relanzable."""
        import base64
        png = base64.b64encode(base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==')).decode()
        p = {'articulo': True, 'nombre': 'CE-TEST', 'default_code': 'ETEST1', 'description': '<p>450X450X1.5</p>',
             'description_ecommerce': '<p>Pareja escuadra. 260 juegos palet.</p>', 'weight': 3.0, 'list_price': 11.34,
             'empaquetados': [['Palet de 260', 260]], 'foto': 'f.png', 'medios': [], 'id': 'mysair_import.prod_etest1',
             'categoria': '', 'description_sale': 'SOPORTE TEST', 'variante': {'standard_price': '3.63',
             'mig_comision_venta': 'E', 'mig_migrado': '1'}}
        Tarifa = self.env['mig_mys.tarifa']
        for _vez in range(2):
            res = Tarifa.cargar_articulo(p, {'f.png': png})
        self.assertEqual(res['empaquetados'], ['Palet de 260'])
        var = self.env.ref('mysair_import.prod_etest1')
        tmpl = var.product_tmpl_id
        self.assertEqual(self.env.ref('mysair_import.tmpl_ce_test'), tmpl)
        self.assertEqual(self.env['product.template'].search_count([('name', '=', 'CE-TEST')]), 1)
        self.assertEqual((var.default_code, var.lst_price, var.standard_price, tmpl.weight, var.mig_comision_venta),
                         ('ETEST1', 11.34, 3.63, 3.0, 'E'))
        self.assertEqual(tmpl.uom_ids.relative_factor, 260)
        self.assertEqual(tmpl.uom_ids.relative_uom_id, self.env.ref('uom.product_uom_unit'))
        self.assertIn('450X450', tmpl.description)
        if 'description_ecommerce' in tmpl._fields:
            self.assertIn('260 juegos', tmpl.description_ecommerce)
            self.assertEqual(len(tmpl.product_template_image_ids), 1)

    def test_cargar_articulo_caja(self):
        """Amortiguador: caja propia «Caja de 50 (…)» con medidas y peso en kg; sin peso unitario no lo borra."""
        p = {'articulo': True, 'nombre': 'PACK A-TEST', 'default_code': 'FTEST1',
             'description': '<p>Peso máximo soportado: 55 kg</p>', 'description_ecommerce': '<p>PACK de 4.</p>',
             'weight': 0.0, 'list_price': 1.64, 'empaquetados': [], 'foto': '', 'medios': [],
             'caja': {'cantidad': 50, 'medidas': [300.0, 290.0, 230.0], 'peso_kg': 14.1},
             'id': 'mysair_import.prod_ftest1', 'categoria': '', 'description_sale': 'PACK TEST', 'variante': {}}
        Tarifa = self.env['mig_mys.tarifa']
        Tarifa.cargar_articulo(p, {})
        tmpl = self.env.ref('mysair_import.prod_ftest1').product_tmpl_id
        tmpl.weight = 0.3
        p['caja']['peso_kg'] = 15.0
        res = Tarifa.cargar_articulo(p, {})
        self.assertEqual(res['empaquetados'], ['Caja de 50 (PACK A-TEST)'])
        self.assertEqual(tmpl.weight, 0.3)
        self.assertIn('Peso máximo soportado: 55 kg', tmpl.description)
        caja = tmpl.uom_ids
        self.assertEqual((len(caja), caja.relative_factor), (1, 50))
        self.assertEqual(self.env['uom.uom'].search_count([('name', '=', 'Caja de 50 (PACK A-TEST)')]), 1)
        if 'package_type_id' in caja._fields:
            t = caja.package_type_id
            self.assertEqual((t.name, t.packaging_length, t.width, t.height, t.max_weight),
                             ('Caja PACK A-TEST', 300, 290, 230, 15.0))

    def test_cargar_articulo_existente_por_referencia(self):
        """Un producto que ya existe con la referencia (tarifa de seguridad, sin id externo) se actualiza."""
        prod = self.env['product.product'].create({'name': 'CA-TEST', 'default_code': 'BTEST9'})
        p = {'articulo': True, 'nombre': 'CA-TEST', 'default_code': 'BTEST9', 'description': '',
             'description_ecommerce': '<p>Canaleta.</p>', 'weight': 0.0, 'list_price': 3.5, 'empaquetados': [],
             'foto': '', 'medios': [], 'caja': {'tipo': 'Pack', 'cantidad': 10, 'medidas': [], 'peso_kg': 0.0},
             'id': 'mysair_import.prod_btest9', 'categoria': '', 'description_sale': '', 'variante': {}}
        res = self.env['mig_mys.tarifa'].cargar_articulo(p, {})
        self.assertEqual(self.env['product.product'].search_count([('default_code', '=', 'BTEST9')]), 1)
        self.assertEqual(self.env.ref('mysair_import.prod_btest9'), prod)
        self.assertEqual((prod.lst_price, res['empaquetados']), (3.5, ['Pack de 10 (CA-TEST)']))

    def test_cargar_articulo_sin_codigo_por_nombre(self):
        """Sin código: se enlaza con el producto que ya existe con ese nombre y sin referencia."""
        tmpl = self.env['product.template'].create({'name': 'BDT-TEST'})
        p = {'articulo': True, 'nombre': 'BDT-TEST', 'default_code': '', 'description': '',
             'description_ecommerce': '<p>Mando.</p>', 'weight': 0.0, 'list_price': 7.78, 'empaquetados': [],
             'foto': '', 'medios': [], 'id': '', 'categoria': '', 'description_sale': '', 'variante': {}}
        self.env['mig_mys.tarifa'].cargar_articulo(p, {})
        self.assertEqual(self.env['product.template'].search_count([('name', '=', 'BDT-TEST')]), 1)
        self.assertEqual(tmpl.list_price, 7.78)

    def test_cargar_producto_variantes(self):
        """Producto con atributos cualesquiera (MZ: Largo × Alto × Color × Comunicación): variantes activas las
        que vienen, el resto archivadas, PVP por variante; relanzable sin duplicar."""
        def var(largo, color, com, precio, code):
            return {'valores': {'largo': largo, 'alto': 100, 'color': color, 'comunicacion': com}, 'activa': True,
                    'id': f'mysair_import.prod_{code.lower()}', 'default_code': code, 'list_price': precio,
                    'mig_migrado': '1'}
        p = {'nombre': 'MZTEST', 'categoria': '', 'descripcion': 'REJILLA MOTORIZADA', 'foto': None, 'medios': [],
             'description_ecommerce': '<p>Rejilla.</p>',
             'atributos': [['largo', 'Largo', None, [200, 250]], ['alto', 'Alto', None, [100]],
                           ['color', 'Color', 'color', ['B', 'PT']],
                           ['comunicacion', 'Comunicación', None, ['Cable', 'Inalámbrica (IR)']]],
             'variantes': [var(200, 'B', 'Cable', '270.0', 'MZT200BC'), var(250, 'PT', 'Inalámbrica (IR)', '280.0', 'MZT250PTIR')]}
        Tarifa = self.env['mig_mys.tarifa']
        for _vez in range(2):
            res = Tarifa.cargar_producto_variantes(p, {})
        # al relanzar, Odoo reactiva las archivadas al tocar las líneas y la carga las vuelve a archivar
        self.assertEqual((res['activas'], res['sin_variante'], res['otras_archivadas']), (2, 0, 6))
        tmpl = self.env.ref('mysair_import.tmpl_mztest')
        todas = tmpl.with_context(active_test=False).product_variant_ids
        self.assertEqual((len(todas), len(tmpl.product_variant_ids)), (8, 2))
        v = self.env.ref('mysair_import.prod_mzt250ptir')
        self.assertEqual((v.default_code, v.lst_price), ('MZT250PTIR', 280.0))
        self.assertIn('Plata', v.product_template_attribute_value_ids.mapped('name'))
        self.assertIn('Inalámbrica (IR)', v.product_template_attribute_value_ids.mapped('name'))
