from odoo import api, fields, models
from odoo.exceptions import UserError

MATERIALS = [
    ('paper', 'Paper and cardboard'),
    ('plastic', 'Plastic'),
    ('wood', 'Wood'),
    ('steel', 'Steel'),
    ('aluminium', 'Aluminium'),
    ('glass', 'Glass'),
    ('ceramic', 'Ceramic'),
    ('composite', 'Composite / multimaterial'),
    ('other', 'Other'),
]
PACKAGING_CLASSES = [
    ('domestic', 'Domestic'),
    ('commercial', 'Commercial'),
    ('industrial', 'Industrial'),
]


class L10nEsEnvasesCategory(models.Model):
    """Tariff line of the packaging SCRAP: material and type of packaging, with its rates over time."""
    _name = 'l10n_es_envases.category'
    _description = 'Packaging category'
    _order = 'packaging_class, material, code, name'

    name = fields.Char(string='Name', required=True, translate=True)
    code = fields.Char(string='Code', help="Code of the SCRAP tariff, e.g. PL-DOM.")
    active = fields.Boolean(default=True)
    material = fields.Selection(MATERIALS, string='Material', required=True, default='paper')
    packaging_class = fields.Selection(
        PACKAGING_CLASSES, string='Packaging class', required=True, default='domestic',
        help="Domestic: packaging that ends up in households. Commercial: in shops, offices, hotels, services... "
             "Industrial: in factories and warehouses (RD 1055/2022, art. 2).")
    reusable = fields.Boolean(
        string='Reusable', help="Reusable packaging is declared apart from single-use packaging (annex IV).")
    calc_type = fields.Selection(
        selection=[('weight', 'Per kg'), ('unit', 'Per unit')],
        string='Calculation', required=True, default='weight',
        help="Per kg: the rate is € per kg of packaging. Per unit: the rate is € per packaging unit.")
    scrap_partner_id = fields.Many2one(
        'res.partner', string='SCRAP', help="Collective scheme (Ecoembes, Cartón Circular...).")
    rate_ids = fields.One2many('l10n_es_envases.rate', 'category_id', string='Rates')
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
                "The packaging category %(category)s has no rate in force on %(date)s. "
                "Add it in Invoicing > Configuration > Packaging.",
                category=self.display_name, date=fields.Date.to_string(fields.Date.to_date(date))))
        return rate.amount


class L10nEsEnvasesRate(models.Model):
    _name = 'l10n_es_envases.rate'
    _description = 'Packaging rate'
    _order = 'category_id, date_from desc'

    category_id = fields.Many2one('l10n_es_envases.category', string='Category', required=True, ondelete='cascade',
                                  index=True)
    date_from = fields.Date(string='Valid from', required=True, default=fields.Date.context_today)
    amount = fields.Float(string='Amount (EUR)', digits='Product Price', required=True,
                          help="€ per kg or € per unit, depending on the category.")

    _category_date_unique = models.Constraint(
        'unique(category_id, date_from)',
        "There is already a rate for this category starting on that date.",
    )
