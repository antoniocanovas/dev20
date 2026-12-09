from odoo import api, fields, models
from odoo.exceptions import UserError


class L10nEsEcotasaCategory(models.Model):
    """Category of the SCRAP declaration (annex III of RD 110/2015) with its rates over time."""
    _name = 'l10n_es_ecotasa.category'
    _description = 'Ecotasa category'
    _order = 'code, name'

    name = fields.Char(string='Name', required=True, translate=True)
    code = fields.Char(string='Code', required=True, help="Category code of the SCRAP, e.g. 5.1.")
    active = fields.Boolean(default=True)
    flow = fields.Selection(
        selection=[('raee', 'WEEE (RAEE)'), ('batteries', 'Batteries')],
        string='Flow', required=True, default='raee',
        help="Waste stream of the category: WEEE (RAEE) or batteries. Packaging is not an ecotasa: it goes in a "
             "separate module.")
    battery_type = fields.Selection(
        selection=[
            ('portable', 'Portable'),
            ('lmt', 'Light means of transport (LMT)'),
            ('sli', 'Starting, lighting and ignition (SLI)'),
            ('industrial', 'Industrial'),
            ('ev', 'Electric vehicle'),
        ],
        string='Battery type',
        help="Type of battery of Regulation (EU) 2023/1542 (art. 3), for the batteries flow. Luminaires usually "
             "carry portable batteries.")
    channel = fields.Selection(
        selection=[('domestic', 'Domestic'), ('professional', 'Professional')],
        string='Channel', required=True, default='domestic')
    calc_type = fields.Selection(
        selection=[('unit', 'Per unit'), ('weight', 'Per kg')],
        string='Calculation', required=True, default='unit',
        help="Per unit: the rate is € per declarable unit. Per kg: the rate is € per kg.")
    ler_code = fields.Char(
        string='LER code', help="European List of Waste code of the waste (informative), e.g. 20 01 36-52 for "
                                "small domestic equipment or 20 01 34 for portable batteries.")
    scrap_partner_id = fields.Many2one('res.partner', string='SCRAP', help="Collective scheme (Ambilamp, Ecolum...).")
    rate_ids = fields.One2many('l10n_es_ecotasa.rate', 'category_id', string='Rates')
    current_rate = fields.Float(string='Current rate', compute='_compute_current_rate', digits='Product Price')

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for category in self:
            category.display_name = f"[{category.code}] {category.name}" if category.code else category.name

    @api.depends('rate_ids.date_from', 'rate_ids.amount')
    def _compute_current_rate(self):
        today = fields.Date.context_today(self)
        for category in self:
            rate = category._get_rate_record(today)
            category.current_rate = rate.amount if rate else 0.0

    def _get_rate_record(self, date):
        """Rate in force on ``date``: the most recent one starting on or before it (empty if none)."""
        self.ensure_one()
        date = fields.Date.to_date(date)
        rates = self.rate_ids.filtered(lambda r: r.date_from <= date)
        return rates.sorted('date_from', reverse=True)[:1]

    def _get_rate(self, date):
        """Amount in EUR of the rate in force on ``date``. Raise if there is none."""
        rate = self._get_rate_record(date)
        if not rate:
            raise UserError(self.env._(
                "The ecotasa category %(category)s has no rate in force on %(date)s. "
                "Add it in Invoicing > Configuration > Ecotasa.",
                category=self.display_name, date=fields.Date.to_string(fields.Date.to_date(date))))
        return rate.amount


class L10nEsEcotasaRate(models.Model):
    _name = 'l10n_es_ecotasa.rate'
    _description = 'Ecotasa rate'
    _order = 'category_id, date_from desc'

    category_id = fields.Many2one('l10n_es_ecotasa.category', string='Category', required=True, ondelete='cascade', index=True)
    date_from = fields.Date(string='Valid from', required=True, default=fields.Date.context_today)
    amount = fields.Float(string='Amount (EUR)', digits='Product Price', required=True,
                          help="€ per unit or € per kg, depending on the category.")

    _category_date_unique = models.Constraint(
        'unique(category_id, date_from)',
        "There is already a rate for this category starting on that date.",
    )
