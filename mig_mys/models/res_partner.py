from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Identificación en el ERP anterior
    mig_origen = fields.Selection([
        ('cliente', 'Cliente'),
        ('proveedor', 'Proveedor'),
        ('cliente_proveedor', 'Cliente y proveedor'),
        ('contacto', 'Contacto suelto'),
        ('direccion', 'Dirección de otro contacto'),
    ], string='Origen (migración)', index=True, copy=False)
    mig_id_contacto = fields.Char('Id contacto', index=True, copy=False)
    mig_id_cliente = fields.Char('Id cliente', index=True, copy=False)
    mig_id_proveedor = fields.Char('Id proveedor', index=True, copy=False)
    mig_nombre_comercial = fields.Char('Nombre comercial', help="Nombre de cliente o proveedor cuando no coincide con la razón social.")
    mig_nif_original = fields.Char('NIF original', copy=False)
    mig_bloqueado = fields.Boolean('Bloqueado', copy=False, help="Bloqueado en el ERP anterior (se importa archivado).")
    mig_motivo_bloqueo = fields.Char('Motivo de bloqueo')
    mig_fecha_alta = fields.Date('Fecha de alta')
    mig_pais_original = fields.Char('País original')
    mig_provincia_original = fields.Char('Provincia original')
    mig_email_original = fields.Char('E-mail original', help="Cuando el e-mail no era válido o había varios.")
    mig_movil = fields.Char('Móvil / extensión')
    mig_telefonos_otros = fields.Char('Otros teléfonos')
    mig_fax = fields.Char('Fax')
    mig_zona = fields.Char('Zona')

    # Cliente
    mig_cli_forma_pago = fields.Char('Forma de pago (cliente)')
    mig_cli_dias_pago = fields.Char('Días de pago (cliente)')
    mig_cli_riesgo = fields.Float('Riesgo')
    mig_cli_cesce = fields.Char('Cesce')
    mig_cli_cuenta = fields.Char('Cuenta contable (cliente)')
    mig_cli_tarifa = fields.Char('Lista de precios')
    mig_cli_descuento = fields.Float('Descuento (cliente)')
    mig_cli_descuento_pp = fields.Float('Descuento pronto pago (cliente)')
    mig_cli_tipo = fields.Char('Tipo (cliente)')
    mig_cli_otro_tipo = fields.Char('Otro tipo (cliente)')
    mig_cli_id_iva = fields.Char('Id IVA (cliente)')
    mig_cli_id_domiciliacion = fields.Char('Id domiciliación (cliente)')
    mig_cli_portes = fields.Char('Portes (cliente)')
    mig_cli_serie_factura = fields.Char('Serie de factura (cliente)')
    mig_cli_representante = fields.Char('Representante')
    mig_cli_id_compania = fields.Char('Id compañía')

    # Proveedor
    mig_prov_forma_pago = fields.Char('Forma de pago (proveedor)')
    mig_prov_dia_pago = fields.Char('Día de pago (proveedor)')
    mig_prov_cuenta = fields.Char('Cuenta contable (proveedor)')
    mig_prov_descuento_pp = fields.Float('Descuento pronto pago (proveedor)')
    mig_prov_ambito = fields.Char('Ámbito', help="Nacional, Comunitario o Extranjero.")
    mig_prov_iva = fields.Char('IVA (proveedor)')
    mig_prov_moneda = fields.Char('Moneda (proveedor)')
    mig_prov_portes = fields.Char('Portes (proveedor)')
    mig_prov_tipo = fields.Char('Tipo (proveedor)')
    mig_prov_tipo_suministro = fields.Char('Tipo de suministro')
    mig_prov_id_transportista = fields.Char('Id transportista')
    mig_prov_id_domiciliacion = fields.Char('Id domiciliación (proveedor)')
    mig_prov_serie_factura = fields.Char('Serie de factura (proveedor)')

    # Contacto general
    mig_con_departamento = fields.Char('Departamento')
    mig_con_envio_informacion = fields.Boolean('Envío de información')
    mig_con_id_poblacion = fields.Char('Id población')
    mig_con_id_provincia = fields.Char('Id provincia')
    mig_con_id_pais = fields.Char('Id país')

    @api.depends('mig_origen')
    def _compute_is_company(self):
        """Los clientes y proveedores migrados son siempre empresa, tengan o no NIF y aunque sea de
        persona física (l10n_es los marca como autónomos). Va después de l10n_es (dependencia)."""
        super()._compute_is_company()
        for partner in self:
            if partner.mig_origen in ('cliente', 'proveedor', 'cliente_proveedor'):
                partner.is_company = True
