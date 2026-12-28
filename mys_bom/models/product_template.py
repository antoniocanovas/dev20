import re

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_round

from .mys_bom_componente import TIPOS_COMPONENTE

TIPOS_REJILLA = [
    ('estandar_h', 'Estándar horizontal'),
    ('estandar_v', 'Estándar vertical'),
    ('estandar_doble', 'Estándar doble'),
    ('estandar_h_q', 'Estándar horizontal Q'),
    ('estandar_v_q', 'Estándar vertical Q'),
    ('estandar_doble_q', 'Estándar doble Q'),
    ('estandar_doble_q_mitad', 'Estándar doble Q mitad'),
    ('lineales_h', 'Lineales horizontal'),
    ('lineales_v', 'Lineales vertical'),
    ('lineales_h_q', 'Lineales horizontal Q'),
    ('lineales_v_q', 'Lineales vertical Q'),
    ('lineales_v_q_mitad', 'Lineales verticales Q mitad'),
    ('lineal_sin_marco_h', 'Lineal sin marco, horizontal'),
    ('lineal_sin_marco_v', 'Lineal sin marco, vertical'),
    ('difusion_lineal', 'Difusión lineal'),
    ('difusion_lineal_oculto', 'Difusión lineal oculto'),
    ('compuerta_regulacion', 'Compuerta regulación'),
]
ORIENTACIONES = [('h', 'Horizontal'), ('v', 'Vertical'), ('doble', 'Doble')]
# Difusión lineal (visible u oculta): siempre horizontal; las vías salen del atributo de vías.
DIFUSION = ('difusion_lineal', 'difusion_lineal_oculto')
DIFUSION_OCULTA = 'difusion_lineal_oculto'
# Difusión: tramo máximo de lama entre guías (más largo: guía intermedia y la lama se corta), y cada
# cuánto se añade un puente de montaje (mínimo 2; 3 desde 1000 mm, 4 desde 1500...). En mm.
TRAMO_LAMA = 500
PASO_PUENTE = 500
# Lamas por vía: 2 en la difusión lineal, 1 en la oculta.
LAMAS_POR_VIA = {'difusion_lineal': 2, 'difusion_lineal_oculto': 1}
# Compuerta regulación (suelta): lamas siempre horizontales, con su propia fórmula (_mys_compuerta);
# no se muestra la orientación.
COMPUERTA = 'compuerta_regulacion'
SIN_ORIENTACION = (COMPUERTA,)
# Compuerta: cada cuánto se añade una rueda de lama grande (a lo largo) y un tope de lama grande (a lo
# alto), en mm.
PASO_RUEDA = 500
PASO_TOPE = 50
# Rejillas con compuerta integrada: la Q la lleva de su medida y la Q mitad, de la mitad del largo.
CON_COMPUERTA = tuple(codigo for codigo, _n in TIPOS_REJILLA if codigo.endswith(('_q', '_q_mitad')))
COMPUERTA_MITAD = tuple(codigo for codigo in CON_COMPUERTA if codigo.endswith('_q_mitad'))
ORIENTACION = {
    codigo: 'doble' if '_doble' in codigo else 'h' if codigo.endswith(('_h', '_h_q')) or codigo in DIFUSION else 'v'
    for codigo, _nombre in TIPOS_REJILLA if codigo not in SIN_ORIENTACION
}
# Lineales (con o sin marco): no llevan guías; las lamas se sujetan con tubos (mínimo 2), en sentido
# contrario a las lamas y con la longitud de las guías.
LINEALES = tuple(codigo for codigo, _nombre in TIPOS_REJILLA if codigo.startswith('lineal'))
# Lineales sin marco: lo mismo que las lineales, pero sin perfiles.
SIN_MARCO = ('lineal_sin_marco_h', 'lineal_sin_marco_v')
# Componentes obligatorios por tipo de rejilla: si falta alguno para el color de la variante, error.
# (El puente de montaje, uno por vía, y el perfil intermedio, si hay más de una vía, se comprueban aparte.)
REQUERIDOS = {
    **{codigo: ('perfil', 'lama', 'guia') for codigo, _n in TIPOS_REJILLA if codigo.startswith('estandar')},
    **{codigo: ('perfil', 'lama', 'tubo') for codigo in LINEALES if codigo not in SIN_MARCO},
    **{codigo: ('lama', 'tubo') for codigo in SIN_MARCO},
    'difusion_lineal': ('perfil', 'lama', 'guia'),
    'difusion_lineal_oculto': ('perfil', 'perfil_lateral_oculto', 'lama', 'guia'),
    # El final de media rueda (derecha o izquierda según la variante) y la regulación, si la rejilla tiene
    # ese atributo, se comprueban aparte.
    COMPUERTA: ('perfil', 'perfil_lateral_oculto', 'lama', 'lama_ajuste', 'rueda_inicio', 'rueda_lama_grande',
                'tope_lama_compuerta', 'tope_final_lama_fina'),
}
for _codigo in CON_COMPUERTA:
    REQUERIDOS[_codigo] = REQUERIDOS[_codigo] + ('compuerta',)
# Tipos de rejilla con fijaciones por medida (ver _fijaciones_por_medida).
FIJACIONES_POR_MEDIDA = ('estandar_h', 'estandar_v', 'estandar_doble')
# En esos tipos, las variantes con fijación «clip» llevan 2 más en todas sus líneas de fijación (4 / 6 / 8 / 10),
# también en las de tipo de fijación vacío.
CLIPS_EXTRA = 2


def _fijaciones_por_medida(tipo_rejilla, largo, alto):
    """Unidades de cada fijación según la medida, en los tipos de rejilla que tienen esta regla
    (la misma para tornillo, pestillo y garras; los clips llevan CLIPS_EXTRA más, ver _es_clip);
    None = se usa la distribución de la línea."""
    if tipo_rejilla not in FIJACIONES_POR_MEDIDA:
        return None
    if largo < 1000 or alto < 200:
        return 2
    if alto >= 800:
        return 8
    if alto >= 600:
        return 6
    return 4


def _es_clip(fijacion):
    """Valor del atributo de fijación de Ajustes que es un clip (su nombre contiene «clip»)."""
    return 'clip' in (fijacion.name or '').lower()


# Tipos de componente que aún no tienen fórmula: se pueden poner pero no suman en la LdM.
# («Otros» no se calcula: lleva la cantidad fija de su línea.)
# (La lama de ajuste sí la tiene en la compuerta.)
SIN_FORMULA = ('lama_ajuste', 'guia_ajuste')
# Tipos de componente solo para difusión lineal (y el perfil lateral, solo para la oculta y la compuerta).
SOLO_DIFUSION = ('perfil_intermedio', 'puente_montaje')
# Tipos de componente solo para la compuerta suelta.
SOLO_COMPUERTA = ('regulacion', 'rueda_inicio', 'rueda_lama_grande', 'tope_lama_compuerta', 'final_rueda_dcha',
                  'final_rueda_izda', 'tope_final_lama_fina')
# Lo que admite la compuerta suelta (además de «Otros»).
TIPOS_COMPUERTA = ('perfil', 'perfil_lateral_oculto', 'lama', 'lama_ajuste') + SOLO_COMPUERTA


def _numero(texto):
    """Primer número de un valor de atributo ('500', '500 mm', '12,5') o None."""
    m = re.search(r'\d+(?:[.,]\d+)?', texto or '')
    return float(m.group().replace(',', '.')) if m else None


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    tipo_rejilla = fields.Selection(TIPOS_REJILLA, string='Tipo de rejilla')
    mys_orientacion = fields.Selection(
        ORIENTACIONES, string='Orientación de las lamas', compute='_compute_mys_orientacion',
        help="Sale del tipo de rejilla: horizontal, vertical o doble (las dos).")

    mys_guia_h_espaciado = fields.Float(string='Espaciado lamas horizontales (mm)', default=20)
    mys_guia_v_espaciado = fields.Float(string='Espaciado lamas verticales (mm)', default=20)
    mys_tubo_espaciado = fields.Float(
        string='Espacio tubos (mm)', default=400,
        help="Rejillas lineales: separación máxima entre tubos. Lleva largo de lama // espaciado tubos, y como mínimo 2 "
             "(con 400: 1000 mm -> 2, 1200 mm -> 3).")
    mys_compuerta_inicio_rueda = fields.Float(
        string='Inicio rueda (mm)', default=30,
        help="Compuerta regulación: alto que ocupa la rueda de inicio. Lamas normales = (alto - inicio rueda) / "
             "espaciado H: si sale con decimales, la parte entera; si sale exacto, uno menos. Y siempre una lama "
             "de ajuste al final (200 de alto, 30, 20: 8,5 -> 8 + ajuste; 150: 6 -> 5 + ajuste).")
    mys_es_lineal = fields.Boolean(compute='_compute_mys_orientacion')
    mys_sin_marco = fields.Boolean(compute='_compute_mys_orientacion')
    mys_es_difusion = fields.Boolean(compute='_compute_mys_orientacion')
    mys_es_compuerta = fields.Boolean(compute='_compute_mys_orientacion')
    mys_fijacion_por_medida = fields.Boolean(
        compute='_compute_mys_orientacion',
        help="Las fijaciones van por medida (2 / 4 / 6 / 8; variantes con clip 4 / 6 / 8 / 10) y no se usa la distribución de cada línea.")
    mys_altura_via = fields.Float(
        string='Altura vía (mm)', compute='_compute_mys_altura_via', store=True, readonly=False,
        help="Difusión lineal: alto de cada vía. El alto de la rejilla es altura vía x número de vías (para el "
             "perfil, o el perfil lateral en la oculta). Al elegir el tipo se toma de Ajustes (lineal / oculto).")
    mys_sin_sobremedida = fields.Boolean(
        compute='_compute_mys_orientacion',
        help="Sin marco y difusión oculta: ningún perfil lleva sobremedida (no se muestra).")
    # Se copia de la empresa al crear el producto y a partir de ahí es independiente.
    mys_sobremedida_perfil = fields.Integer(
        string='Sobremedida (mm)',
        default=lambda self: self.env.company.mys_sobremedida_perfil,
        help="Milímetros que se añaden al largo y al ancho de la rejilla al cortar el perfil, para hacer el ingletado y dejar margen de error. Se toma por defecto de la empresa y se puede cambiar en este producto si hace falta.")
    # Las dos listas son el mismo modelo (mys.bom.componente), separadas por el tipo.
    mys_componente_ids = fields.One2many(
        'mys.bom.componente', 'product_tmpl_id', string='Componentes', copy=True,
        domain=[('tipo', '!=', 'fijacion')])
    mys_fijacion_ids = fields.One2many(
        'mys.bom.componente', 'product_tmpl_id', string='Fijaciones', copy=True,
        domain=[('tipo', '=', 'fijacion')], context={'default_tipo': 'fijacion'})

    mys_tipo_componente_ids = fields.Many2many(
        'mys.bom.tipo.componente', compute='_compute_mys_tipo_componente_ids',
        help="Tipos de componente que admite el tipo de rejilla (dominio de la lista Componentes).")
    mys_largo_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_ancho_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_color_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_fijacion_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_vias_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_regulacion_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')
    mys_regulacion_compuerta_attribute_id = fields.Many2one('product.attribute', compute='_compute_mys_attributes')

    @api.depends_context('company')
    def _compute_mys_attributes(self):
        for tmpl in self:
            tmpl.mys_largo_attribute_id = self.env.company.mys_largo_attribute_id
            tmpl.mys_ancho_attribute_id = self.env.company.mys_ancho_attribute_id
            tmpl.mys_color_attribute_id = self.env.company.mys_color_attribute_id
            tmpl.mys_fijacion_attribute_id = self.env.company.mys_fijacion_attribute_id
            tmpl.mys_vias_attribute_id = self.env.company.mys_vias_attribute_id
            tmpl.mys_regulacion_attribute_id = self.env.company.mys_regulacion_attribute_id
            tmpl.mys_regulacion_compuerta_attribute_id = self.env.company.mys_regulacion_compuerta_attribute_id

    # ------------------------------------------------------------------ tipos de componente

    def _mys_tipos_componente(self):
        """Códigos de los tipos de componente (sin fijación) que admite el tipo de rejilla.
        Aquí van los filtros por tipo de rejilla."""
        self.ensure_one()
        tipos = [codigo for codigo, _nombre in TIPOS_COMPONENTE if codigo != 'fijacion']
        if not self.tipo_rejilla:
            return tipos
        if self.tipo_rejilla == COMPUERTA:
            return [t for t in tipos if t in TIPOS_COMPUERTA + ('otros',)]
        # Las lineales no usan guías, sino tubos; el resto no lleva tubos.
        quitar = {'guia', 'guia_ajuste'} if self.tipo_rejilla in LINEALES else {'tubo'}
        if self.tipo_rejilla in SIN_MARCO:
            quitar.add('perfil')
        if self.tipo_rejilla not in DIFUSION:
            quitar.update(SOLO_DIFUSION)
        if self.tipo_rejilla != DIFUSION_OCULTA:
            quitar.add('perfil_lateral_oculto')
        quitar.update(SOLO_COMPUERTA)
        if self.tipo_rejilla not in CON_COMPUERTA:
            quitar.add('compuerta')
        return [t for t in tipos if t not in quitar]

    @api.depends('tipo_rejilla')
    def _compute_mys_orientacion(self):
        for tmpl in self:
            tmpl.mys_orientacion = ORIENTACION.get(tmpl.tipo_rejilla, False)
            tmpl.mys_es_lineal = tmpl.tipo_rejilla in LINEALES
            tmpl.mys_sin_marco = tmpl.tipo_rejilla in SIN_MARCO
            tmpl.mys_sin_sobremedida = tmpl.tipo_rejilla in SIN_MARCO + (DIFUSION_OCULTA, COMPUERTA)
            tmpl.mys_es_difusion = tmpl.tipo_rejilla in DIFUSION
            tmpl.mys_es_compuerta = tmpl.tipo_rejilla == COMPUERTA
            tmpl.mys_fijacion_por_medida = tmpl.tipo_rejilla in FIJACIONES_POR_MEDIDA

    @api.depends('tipo_rejilla')
    def _compute_mys_altura_via(self):
        for tmpl in self:
            company = tmpl.company_id or self.env.company
            if tmpl.tipo_rejilla == 'difusion_lineal':
                tmpl.mys_altura_via = company.mys_altura_difusor_lineal
            elif tmpl.tipo_rejilla == DIFUSION_OCULTA:
                tmpl.mys_altura_via = company.mys_altura_difusor_oculto
            else:
                tmpl.mys_altura_via = tmpl.mys_altura_via or 0.0

    @api.depends('tipo_rejilla')
    def _compute_mys_tipo_componente_ids(self):
        tipos = self.env['mys.bom.tipo.componente'].search([])
        for tmpl in self:
            codigos = tmpl._mys_tipos_componente()
            tmpl.mys_tipo_componente_ids = tipos.filtered(lambda t: t.code in codigos)

    # ------------------------------------------------------------------ cálculo
    #
    # Actualizar LdM calcula todas las variantes de una vez: lo que no depende de la medida (qué producto va
    # en cada tipo según el color, si un producto se mide en longitud, el índice de variantes de la
    # compuerta integrada...) se guarda en `memo`, un dict que comparten todas las variantes de esa pasada.

    def _mys_valor(self, variant, attribute):
        """Valor (product.attribute.value) de `attribute` en una variante; vacío si no lo tiene."""
        if not attribute:
            return self.env['product.attribute.value']
        ptav = variant.product_template_attribute_value_ids.filtered(lambda v: v.attribute_id == attribute)
        return ptav[:1].product_attribute_value_id

    def _mys_medida(self, variant, attribute):
        return _numero(self._mys_valor(variant, attribute).name)

    def _mys_elegir(self, tipo, color, fijacion):
        """Líneas de componentes de `tipo` para una variante de ese color y fijación.

        Color: vale la línea de su color o, si no hay, la línea sin color (para los colores sin
        línea propia); si hay líneas pero ninguna vale para el color, error.
        Componentes (todo menos fijaciones): el tipo de fijación no cuenta y tiene que quedar una.
        Fijaciones: la línea sin tipo de fijación va en todas las variantes; la que tiene uno, solo
        en las de ese tipo. La regla del color se aplica dentro de cada tipo de fijación (el pestillo
        negro sustituye al pestillo general, pero no quita las fijaciones sin tipo). Pueden ser varias."""
        lineas = (self.mys_componente_ids | self.mys_fijacion_ids).filtered(lambda l: l.tipo == tipo)
        if tipo != 'fijacion':
            elegidas = self._mys_por_color(lineas, tipo, color)
            if len(elegidas) > 1:
                raise UserError(self.env._(
                    "%(tipo)s: para el color %(color)s valen a la vez %(lineas)s.",
                    tipo=self._mys_nombre_tipo(tipo), color=color.name or self.env._("(sin color)"),
                    lineas=", ".join(elegidas.product_id.mapped('display_name'))))
            return elegidas
        # Como mucho dos grupos: las sin tipo de fijación y las del tipo de la variante.
        aplican = lineas.filtered(lambda l: l._aplica_fijacion(fijacion))
        elegidas = lineas.browse()
        for grupo in (aplican.filtered(lambda l: not l.fijacion_value_id), aplican.filtered('fijacion_value_id')):
            elegidas |= self._mys_por_color(grupo, tipo, color)
        return elegidas

    def _mys_por_color(self, lineas, tipo, color):
        """De `lineas`, las del color de la variante o, si no hay, las sin color. Error si ninguna vale."""
        if not lineas:
            return lineas
        propias = lineas.filtered(lambda l: l.color_value_id and l.color_value_id == color)
        elegidas = propias or lineas.filtered(lambda l: not l.color_value_id)
        if not elegidas:
            raise UserError(self.env._(
                "%(tipo)s: no hay línea para el color %(color)s (ni una sin color).",
                tipo=self._mys_nombre_tipo(tipo), color=color.name or self.env._("(sin color)")))
        return elegidas

    def _mys_nombre_tipo(self, tipo):
        return dict(self.env['mys.bom.componente']._fields['tipo']._description_selection(self.env))[tipo]

    def _mys_nombre_rejilla(self):
        return dict(self._fields['tipo_rejilla']._description_selection(self.env)).get(self.tipo_rejilla, '')

    def _mys_cantidad(self, product, piezas, mm_por_pieza, memo=None):
        """Cantidad en la unidad del componente: longitud total si se mide en
        longitud (m, mm...), o número de piezas si va por unidades."""
        memo = {} if memo is None else memo
        mm = self.env.ref('uom.product_uom_millimeter')
        clave = ('longitud', product.uom_id.id)
        if clave not in memo:
            memo[clave] = product.uom_id._has_common_reference(mm)
        if memo[clave]:
            return mm._compute_quantity(piezas * mm_por_pieza, product.uom_id, round=False)
        return piezas

    # --- comprobaciones (una vez por rejilla, antes de calcular)

    def _mys_check_admitidas(self):
        """Error si hay líneas de tipos de componente que el tipo de rejilla no admite."""
        no_admitidas = self.mys_componente_ids.filtered(lambda l: l.tipo not in self._mys_tipos_componente())
        if no_admitidas:
            raise UserError(self.env._(
                "Una rejilla %(rejilla)s no admite: %(tipos)s. Cambia o borra esas líneas.",
                rejilla=self._mys_nombre_rejilla(),
                tipos=", ".join(sorted({self._mys_nombre_tipo(t) for t in no_admitidas.mapped('tipo')}))))

    def _mys_check_requeridos(self, producto, color):
        """Error si falta para ese color algún componente obligatorio del tipo de rejilla."""
        for tipo in REQUERIDOS.get(self.tipo_rejilla, ()):
            if not producto(tipo):
                raise UserError(self.env._(
                    "Una rejilla %(rejilla)s necesita %(tipo)s (falta para el color %(color)s).",
                    rejilla=self._mys_nombre_rejilla(), tipo=self._mys_nombre_tipo(tipo),
                    color=color.name or self.env._("(sin color)")))

    def _mys_check_puentes(self):
        """Difusión: tiene que haber una línea de puente de montaje por cada número de vías de las variantes."""
        atributo = self.env.company.mys_vias_attribute_id
        necesarias = {_numero(v.name): v.name for v in self.attribute_line_ids.filtered(
            lambda l: l.attribute_id == atributo).value_ids}
        hay = {_numero(l.vias_value_id.name) for l in self.mys_componente_ids.filtered(
            lambda l: l.tipo == 'puente_montaje')}
        faltan = [nombre for numero, nombre in sorted(necesarias.items(), key=lambda x: x[0] or 0) if numero not in hay]
        if faltan:
            raise UserError(self.env._(
                "Puente de montaje: añade una línea por cada vía; faltan: %(faltan)s.", faltan=", ".join(faltan)))

    def _mys_check_regulacion(self):
        """Compuerta: si tiene el atributo de regulación, una línea de Regulación por cada valor; si no lo
        tiene, no puede haber líneas de Regulación (no se sabría cuál va)."""
        atributo = self.env.company.mys_regulacion_compuerta_attribute_id
        lineas = self.mys_componente_ids.filtered(lambda l: l.tipo == 'regulacion')
        valores = self.attribute_line_ids.filtered(lambda l: atributo and l.attribute_id == atributo).value_ids
        if not valores:
            if lineas:
                raise UserError(self.env._(
                    "Hay líneas de Regulación pero la rejilla no tiene el atributo %(atributo)s.",
                    atributo=atributo.name or self.env._("de regulación (Ajustes > Fabricación > Rejillas > Compuerta)")))
            return
        faltan = valores - lineas.regulacion_value_id
        if faltan:
            raise UserError(self.env._(
                "Regulación: añade una línea por cada regulación; faltan: %(faltan)s.",
                faltan=", ".join(faltan.mapped('name'))))

    def _mys_comprobar(self):
        """Comprobaciones de la rejilla que no dependen de la variante: antes de generar ninguna LdM."""
        self._mys_check_admitidas()
        if self.tipo_rejilla in DIFUSION:
            self._mys_check_puentes()
        if self.tipo_rejilla == COMPUERTA:
            self._mys_check_regulacion()

    # --- líneas de una variante

    def _mys_lineas(self, largo, ancho, color=None, fijacion=None, vias=None, regulacion=None, variant=None,
                    memo=None):
        """[(producto, cantidad)] de una variante de `largo` x `ancho` mm, del `color`
        y tipo de `fijacion` dados (valores de atributo; vacíos si la rejilla no los tiene), en difusión
        lineal con `vias` vías y en la compuerta con esa `regulacion`. `variant` (la variante de la rejilla)
        sirve para elegir la variante de la compuerta integrada (Q) con sus mismos atributos.
        `memo`: caché compartida entre las variantes de una misma pasada (ver arriba)."""
        self.ensure_one()
        memo = {} if memo is None else memo
        Value = self.env['product.attribute.value']
        color, fijacion, regulacion = color or Value, fijacion or Value, regulacion or Value
        if 'admitidas' not in memo:
            self._mys_check_admitidas()
            memo['admitidas'] = True
        lineas = []

        def producto(tipo):
            # Los componentes dependen solo del color (las fijaciones van aparte).
            clave = ('producto', tipo, color.id)
            if clave not in memo:
                memo[clave] = self._mys_elegir(tipo, color, fijacion).product_id
            return memo[clave]

        def add(product, piezas, mm_por_pieza=0.0):
            if product and piezas:
                qty = self._mys_cantidad(product, piezas, mm_por_pieza, memo) if mm_por_pieza else piezas
                lineas.append((product, qty))

        if ('requeridos', color.id) not in memo:
            self._mys_check_requeridos(producto, color)
            memo['requeridos', color.id] = True

        # Cada familia de rejillas calcula su marco y sus lamas; el resto es común.
        if self.tipo_rejilla in DIFUSION:
            ancho = self._mys_difusion(add, producto, largo, vias, color)
        elif self.tipo_rejilla == COMPUERTA:
            self._mys_compuerta(add, producto, largo, ancho, color, regulacion)
        else:
            self._mys_marco_y_lamas(add, producto, largo, ancho)
        # Compuerta integrada (Q y Q mitad): una, la variante de la compuerta elegida con la medida de la
        # rejilla (la mitad del largo en la Q mitad).
        if self.tipo_rejilla in CON_COMPUERTA:
            mitad = self.tipo_rejilla in COMPUERTA_MITAD
            add(self._mys_variante_compuerta(
                producto('compuerta'), largo / 2 if mitad else largo, ancho, variant, memo), 1)
        # Otros: cantidad fija de cada línea; pueden ser varios y cada uno va por su cuenta
        # (sin color = en todas las variantes; con color = solo en las de ese color).
        clave = ('otros', color.id, fijacion.id)
        if clave not in memo:
            memo[clave] = self.mys_componente_ids.filtered(lambda l: l.tipo == 'otros' and l._aplica(color, fijacion))
        for linea in memo[clave]:
            add(linea.product_id, linea.cantidad)
        clave = ('fijaciones', color.id, fijacion.id)
        if clave not in memo:
            memo[clave] = self._mys_elegir('fijacion', color, fijacion)
        por_medida = _fijaciones_por_medida(self.tipo_rejilla, largo, ancho)
        if por_medida and _es_clip(fijacion):
            por_medida += CLIPS_EXTRA
        for linea in memo[clave]:
            if por_medida:
                add(linea.product_id, por_medida)
            else:
                add(linea.product_id, linea._cantidad(largo))

        # Un mismo producto en varios papeles (p. ej. la misma lama) va en una sola línea.
        total = {}
        for product, qty in lineas:
            total[product] = total.get(product, 0.0) + qty
        return list(total.items())

    def _mys_marco_y_lamas(self, add, producto, largo, ancho):
        """Estándar y lineales (con o sin marco): perfil con sobremedida, guías o tubos y lamas según la
        orientación (horizontal, vertical o las dos)."""
        # Cada pieza de perfil se corta con la sobremedida (una vez por medida) para el inglete. Las sin marco
        # no admiten perfil.
        perfil = producto('perfil')
        extra = self.mys_sobremedida_perfil
        add(perfil, 2, largo + extra)
        add(perfil, 2, ancho + extra)

        guia, lama, tubo = producto('guia'), producto('lama'), producto('tubo')
        if tubo and self.mys_tubo_espaciado <= 0:
            raise UserError(self.env._("Indica el espaciado de los tubos para calcular cuántos lleva."))
        # Las guías sujetan las lamas, pegadas al marco interior: las de las lamas horizontales
        # van en los laterales (a lo ancho) y las de las verticales arriba y abajo.
        # En las dobles, la misma guía y la misma lama sirven en los dos sentidos.
        for sentido, espaciado, cubre, mide, nombre in (
            ('h', self.mys_guia_h_espaciado, ancho, largo, 'horizontales'),
            ('v', self.mys_guia_v_espaciado, largo, ancho, 'verticales'),
        ):
            if self.mys_orientacion not in (sentido, 'doble'):
                continue
            add(guia, 2, cubre)
            # Tubos (lineales): en sentido contrario a las lamas, con la longitud de las guías; uno cada
            # «espaciado tubos» a lo largo de la lama, mínimo 2.
            if tubo:
                add(tubo, max(2, int(mide // self.mys_tubo_espaciado)), cubre)
            if lama:
                if espaciado <= 0:
                    raise UserError(self.env._(
                        "Indica el espaciado de las lamas %(nombre)s para calcular cuántas lleva.", nombre=nombre))
                # Lamas = huecos - 1.
                add(lama, max(int(cubre // espaciado) - 1, 0), mide)

    def _mys_difusion(self, add, producto, largo, vias, color):
        """Componentes de la difusión lineal (visible u oculta), siempre horizontal. Devuelve el alto
        de la rejilla (altura vía x vías), que no viene de ningún atributo."""
        if not vias or vias < 1:
            raise UserError(self.env._("Una rejilla %(rejilla)s necesita el número de vías.",
                                       rejilla=self._mys_nombre_rejilla()))
        if self.mys_altura_via <= 0:
            raise UserError(self.env._("Indica la altura de vía de la rejilla (pestaña Rejilla)."))
        vias = int(vias)
        alto = self.mys_altura_via * vias
        sin_color = color.name or self.env._("(sin color)")

        def necesario(tipo, piezas):
            prod = producto(tipo)
            if piezas and not prod:
                raise UserError(self.env._(
                    "%(tipo)s: esta variante lleva %(n)s y no hay línea para el color %(color)s.",
                    tipo=self._mys_nombre_tipo(tipo), n=piezas, color=sin_color))
            return prod

        # Perfil: en la oculta solo horizontal y sin sobremedida, con el perfil lateral a los lados.
        perfil = producto('perfil')
        if self.tipo_rejilla == DIFUSION_OCULTA:
            add(perfil, 2, largo)
            add(producto('perfil_lateral_oculto'), 2, alto)
        else:
            extra = self.mys_sobremedida_perfil
            add(perfil, 2, largo + extra)
            add(perfil, 2, alto + extra)
        # Perfiles intermedios: separan las vías; del largo, sin sobremedida.
        add(necesario('perfil_intermedio', vias - 1), vias - 1, largo)
        # Puentes de montaje: piezas, la variante del puente con las mismas vías; mínimo 2 y uno más
        # cada 500 mm (3 desde 1000, 4 desde 1500...).
        puentes = max(2, int(largo // PASO_PUENTE) + 1)
        add(self._mys_puente(vias, color), puentes)
        # Lamas: 2 por vía (1 en la oculta), cada una del largo (se cortan en tramos, la longitud es la misma).
        # Guías: piezas; por cada lama, una en cada extremo y una intermedia por tramo de más de 500 mm.
        lamas = vias * LAMAS_POR_VIA[self.tipo_rejilla]
        tramos = max(1, -(-int(largo) // TRAMO_LAMA))
        add(producto('lama'), lamas, largo)
        add(producto('guia'), lamas * (tramos + 1))
        return alto

    def _mys_compuerta(self, add, producto, largo, alto, color, regulacion):
        """Componentes de la compuerta regulación suelta: lamas horizontales, perfiles sin sobremedida."""
        espaciado = self.mys_guia_h_espaciado
        if espaciado <= 0:
            raise UserError(self.env._("Indica el espaciado de las lamas horizontales para calcular cuántas lleva."))
        # Perfil del largo (arriba y abajo) y perfil lateral del alto, los dos sin sobremedida.
        add(producto('perfil'), 2, largo)
        add(producto('perfil_lateral_oculto'), 2, alto)
        # Lamas: (alto - inicio rueda) / espaciado; con decimales, la parte entera; exacto, uno menos, porque la
        # última siempre es la lama de ajuste (una, también del largo).
        huecos = (alto - self.mys_compuerta_inicio_rueda) / espaciado
        lamas = int(huecos)
        if float_compare(huecos, lamas, precision_digits=6) <= 0:
            lamas -= 1
        add(producto('lama'), max(lamas, 0), largo)
        add(producto('lama_ajuste'), 1, largo)
        # Regulación: la línea de la regulación de la variante, con su cantidad.
        if regulacion:
            lineas = self.mys_componente_ids.filtered(
                lambda l: l.tipo == 'regulacion' and l.regulacion_value_id == regulacion)
            if not lineas:
                raise UserError(self.env._(
                    "Regulación: falta la línea de «%(regulacion)s» (columna Regulación).", regulacion=regulacion.name))
            linea = self._mys_por_color(lineas, 'regulacion', color)[:1]
            add(linea.product_id, linea.cantidad)
        add(producto('rueda_inicio'), 1)
        # Ruedas de lama grande: una por cada 500 mm de largo empezados (400 -> 1, 1000 -> 2, 1200 -> 3).
        add(producto('rueda_lama_grande'), -(-int(largo) // PASO_RUEDA))
        # Topes de lama grande: según el alto, uno por cada 50 mm a partir de 100 (100 -> 1, 150 -> 2, 200 -> 3).
        add(producto('tope_lama_compuerta'), max(int(alto // PASO_TOPE) - 1, 0))
        # Final de media rueda: uno, según la medida horizontal (el largo,
        # la única parametrizada); izquierda si largo / 50 es impar (150 -> 3), derecha si es par (200 -> 4).
        final = 'final_rueda_izda' if int(largo // PASO_TOPE) % 2 else 'final_rueda_dcha'
        producto_final = producto(final)
        if not producto_final:
            raise UserError(self.env._(
                "Una compuerta de %(largo)s mm de largo necesita %(tipo)s (falta para el color %(color)s).",
                largo=int(largo), tipo=self._mys_nombre_tipo(final), color=color.name or self.env._("(sin color)")))
        add(producto_final, 1)
        add(producto('tope_final_lama_fina'), 1)

    def _mys_variante_compuerta(self, compuerta, largo, alto, variant, memo=None):
        """Variante de la compuerta (cualquiera de su plantilla) de `largo` x `alto` mm. Si tiene más atributos
        que también tiene la rejilla (color, regulación...), la del mismo valor; si no, la primera."""
        memo = {} if memo is None else memo
        company = self.env.company
        largo_attr, ancho_attr = company.mys_largo_attribute_id, company.mys_ancho_attribute_id
        plantilla = compuerta.product_tmpl_id
        # Índice de las variantes de la compuerta por medida, una vez por pasada.
        clave = ('compuerta', plantilla.id)
        if clave not in memo:
            indice = {}
            for v in plantilla.product_variant_ids:
                medida = (self._mys_medida(v, largo_attr), self._mys_medida(v, ancho_attr))
                indice[medida] = indice.get(medida, v.browse()) | v
            memo[clave] = indice
        candidatas = memo[clave].get((largo, alto), compuerta.browse())
        if not candidatas:
            raise UserError(self.env._(
                "Compuerta: %(producto)s no tiene la variante de %(largo)s x %(alto)s.",
                producto=compuerta.product_tmpl_id.display_name, largo=f"{largo:g}", alto=f"{alto:g}"))
        if variant:
            for ptav in variant.product_template_attribute_value_ids:
                if ptav.attribute_id in (largo_attr, ancho_attr):
                    continue
                mismas = candidatas.filtered(lambda v: ptav.product_attribute_value_id in
                                             v.product_template_attribute_value_ids.product_attribute_value_id)
                candidatas = mismas or candidatas
        return candidatas[:1]

    def _mys_atributos_sobrantes(self):
        """Atributos de Ajustes > Rejillas que tiene la rejilla pero su tipo no usa: el alto en difusión
        (sale de altura vía x vías); vías y regulación de difusión fuera de difusión; regulación de compuerta
        fuera de compuerta. Los demás atributos no se miran."""
        company = self.env.company
        largo, ancho = company.mys_largo_attribute_id, company.mys_ancho_attribute_id
        vias, reg_dif = company.mys_vias_attribute_id, company.mys_regulacion_attribute_id
        reg_comp = company.mys_regulacion_compuerta_attribute_id
        if self.tipo_rejilla in DIFUSION:
            usados = largo | vias | reg_dif
        elif self.tipo_rejilla == 'compuerta_regulacion':
            usados = largo | ancho | reg_comp
        else:
            usados = largo | ancho
        configurados = largo | ancho | vias | reg_dif | reg_comp
        return self.attribute_line_ids.attribute_id & (configurados - usados)

    def _mys_puente(self, vias, color):
        """Producto del puente de montaje para `vias` vías: el de la línea con esa vía (y su color o sin
        color). Error si no hay línea para esas vías."""
        lineas = self.mys_componente_ids.filtered(
            lambda l: l.tipo == 'puente_montaje' and _numero(l.vias_value_id.name) == vias)
        if not lineas:
            raise UserError(self.env._(
                "Puente de montaje: falta la línea de %(vias)s vías (columna Vía).", vias=vias))
        return self._mys_por_color(lineas, 'puente_montaje', color).product_id[:1]

    # ------------------------------------------------------------------ acción

    def action_mys_update_bom(self):
        self.ensure_one()
        company = self.env.company
        largo_attr, ancho_attr = company.mys_largo_attribute_id, company.mys_ancho_attribute_id
        if not (largo_attr and ancho_attr):
            raise UserError(self.env._("Configura los atributos de largo y ancho en Ajustes > Fabricación."))
        usados = self.attribute_line_ids.attribute_id
        difusion = self.tipo_rejilla in DIFUSION
        vias_attr = company.mys_vias_attribute_id
        if difusion and (largo_attr not in usados or not vias_attr or vias_attr not in usados):
            raise UserError(self.env._(
                "Una rejilla %(rejilla)s debe tener los atributos %(largo)s y %(vias)s.",
                rejilla=self._mys_nombre_rejilla(), largo=largo_attr.name,
                vias=vias_attr.name or self.env._("de vías (Ajustes > Fabricación > Rejillas > Difusión)")))
        if not difusion and (largo_attr not in usados or ancho_attr not in usados):
            raise UserError(self.env._(
                "El producto debe tener los atributos %(largo)s y %(ancho)s.",
                largo=largo_attr.name, ancho=ancho_attr.name))

        Bom = self.env['mrp.bom']
        # LdM generadas que se quedaron sin variante: una LdM sin variante vale para todas las de la
        # plantilla, así que se quitan.
        huerfanas = Bom.with_context(active_test=False).search([
            ('product_tmpl_id', '=', self.id), ('product_id', '=', False), ('mys_auto', '=', True)])
        quitadas = len(huerfanas)
        huerfanas._mys_quitar()
        self._mys_comprobar()
        memo = {'admitidas': True}
        # LdM generadas que ya existen, por variante (una búsqueda para todas).
        existentes = {}
        for bom in Bom.search([('product_tmpl_id', '=', self.id), ('product_id', '!=', False),
                               ('mys_auto', '=', True)], order='id'):
            existentes.setdefault(bom.product_id.id, bom)
        digitos = self.env['mrp.bom.line']._fields['product_qty'].get_digits(self.env)[1]

        def huella(pares):
            """Líneas comparables (producto, cantidad redondeada como la guarda la LdM, unidad)."""
            return sorted((p.id, float_round(qty, precision_digits=digitos), uom.id) for p, qty, uom in pares)

        nuevas, cambiadas = [], {}
        sin_cambios = 0
        sin_medida = []
        for variant in self.product_variant_ids:
            largo = self._mys_medida(variant, largo_attr)
            # En difusión el alto no es atributo: sale de altura vía x vías.
            ancho = None if difusion else self._mys_medida(variant, ancho_attr)
            if largo is None or (ancho is None and not difusion):
                sin_medida.append(variant.display_name)
                continue
            vias = None
            if self.tipo_rejilla in DIFUSION:
                vias = self._mys_medida(variant, company.mys_vias_attribute_id)
                if not vias:
                    raise UserError(self.env._(
                        "La variante %(variante)s no tiene número de vías: añade el atributo %(atributo)s a la "
                        "rejilla (Ajustes > Fabricación > Rejillas > Difusión).",
                        variante=variant.display_name,
                        atributo=company.mys_vias_attribute_id.name or self.env._("de vías")))
            lineas = self._mys_lineas(
                largo, ancho,
                color=self._mys_valor(variant, company.mys_color_attribute_id),
                fijacion=self._mys_valor(variant, company.mys_fijacion_attribute_id),
                vias=vias,
                regulacion=self._mys_valor(variant, company.mys_regulacion_compuerta_attribute_id)
                if self.tipo_rejilla == COMPUERTA else None,
                variant=variant,
                memo=memo)
            if not lineas:
                raise UserError(self.env._("Indica al menos un componente en la pestaña Rejilla."))
            bom = existentes.get(variant.id)
            if bom and huella((l.product_id, l.product_qty, l.uom_id) for l in bom.bom_line_ids) == huella(
                    (p, qty, p.uom_id) for p, qty in lineas):
                sin_cambios += 1   # mismas líneas: no se reescribe
                continue
            vals_lineas = [{'product_id': p.id, 'product_qty': qty, 'uom_id': p.uom_id.id} for p, qty in lineas]
            if bom:
                cambiadas[bom] = vals_lineas
            else:
                nuevas.append({
                    'product_tmpl_id': self.id,
                    'product_id': variant.id,
                    'product_qty': 1.0,
                    'type': 'normal',
                    'mys_auto': True,
                    'bom_line_ids': [Command.create(vals) for vals in vals_lineas],
                })
        # Todo de una vez: LdM nuevas, y en las que cambian, fuera sus líneas y dentro las nuevas.
        Bom.create(nuevas)
        if cambiadas:
            Bom.concat(*cambiadas).bom_line_ids.unlink()
            self.env['mrp.bom.line'].create([
                dict(vals, bom_id=bom.id) for bom, lista in cambiadas.items() for vals in lista])
        creadas, actualizadas = len(nuevas), len(cambiadas)

        mensaje = self.env._("LdM creadas: %(c)s, actualizadas: %(a)s, sin cambios: %(s)s.",
                             c=creadas, a=actualizadas, s=sin_cambios)
        if quitadas:
            mensaje += " " + self.env._("Quitadas %(n)s LdM generadas que se habían quedado sin variante.", n=quitadas)
        sin_formula = self.mys_componente_ids.filtered(
            lambda l: l.tipo in SIN_FORMULA and not (l.tipo == 'lama_ajuste' and self.tipo_rejilla == COMPUERTA))
        if sin_formula:
            mensaje += " " + self.env._(
                "Aún sin fórmula, no se han incluido: %(tipos)s.",
                tipos=", ".join(sorted({self._mys_nombre_tipo(t) for t in sin_formula.mapped('tipo')})))
        if sin_medida:
            mensaje += " " + self.env._("Sin largo o ancho numérico: %(n)s variantes.", n=len(sin_medida))
        sobrantes = self._mys_atributos_sobrantes()
        if sobrantes:
            mensaje += " " + self.env._(
                "Una rejilla %(rejilla)s no usa el atributo %(atributos)s: sobra y solo multiplica las variantes.",
                rejilla=self._mys_nombre_rejilla(), atributos=", ".join(sobrantes.mapped('name')))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': self.env._("Listas de materiales"),
                'message': mensaje,
                'type': 'warning' if sin_medida or sin_formula or sobrantes or not (creadas or actualizadas or sin_cambios) else 'success',
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def unlink(self):
        # Al borrar una variante (p. ej. al añadir un atributo a la rejilla), Odoo dejaría sus LdM sin
        # variante, y una LdM sin variante vale para todas las de la plantilla. Las generadas por la
        # rejilla se borran con ella (se vuelven a generar con Actualizar LdM); las manuales no se tocan.
        self.env['mrp.bom'].with_context(active_test=False).search(
            [('product_id', 'in', self.ids), ('mys_auto', '=', True)])._mys_quitar()
        return super().unlink()

    def action_mys_update_bom(self):
        """La pestaña Rejilla también está en el formulario de la variante: el botón actúa sobre la plantilla."""
        return self.product_tmpl_id.action_mys_update_bom()
