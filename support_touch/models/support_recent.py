from odoo import api, fields, models
from odoo.exceptions import ValidationError

# The kinds of element remembered, by section of the screen
RECENT_MODELS = {
    'support.card': 'cards',
    'support.exam': 'exams',
    'support.video': 'videos',
    'support.podcast': 'podcasts',
    'support.chat': 'chats',
}
RECENT_LIMIT = 10


class SupportRecent(models.Model):
    """ The elements opened lately by each user, to go back to them: one row per user and
    element, with the date of the last time. """
    _name = 'support.recent'
    _description = "Recently opened"
    _order = 'date desc, id desc'

    user_id = fields.Many2one('res.users', string="User", required=True, index=True, ondelete='cascade', default=lambda self: self.env.user)
    res_model = fields.Char(string="Model", required=True)
    res_id = fields.Many2oneReference(string="Record", model_field='res_model', required=True)
    name = fields.Char(required=True)
    date = fields.Datetime(string="Last opened", required=True, default=fields.Datetime.now, index=True)
    company_id = fields.Many2one(
        'res.company', string="Company", required=True, index=True,
        default=lambda self: self.env.company,
    )

    _user_record_uniq = models.Constraint(
        'UNIQUE(user_id, res_model, res_id)',
        "An element is remembered once per user.",
    )

    @api.constrains('res_model')
    def _check_res_model(self):
        for recent in self:
            if recent.res_model not in RECENT_MODELS:
                raise ValidationError(self.env._("This kind of element is not remembered."))

    @api.model
    def _remember(self, record):
        """ Remember that the current user opened ``record`` now. """
        record.ensure_one()
        vals = {
            'name': record.display_name,
            'date': fields.Datetime.now(),
            'company_id': record.company_id.id,
        }
        recent = self.search([
            ('user_id', '=', self.env.uid), ('res_model', '=', record._name), ('res_id', '=', record.id),
        ], limit=1)
        if recent:
            recent.write(vals)
        else:
            recent = self.create({**vals, 'user_id': self.env.uid, 'res_model': record._name, 'res_id': record.id})
        return recent

    @api.model
    def _get_recent(self, res_model=None, limit=RECENT_LIMIT):
        """ The last elements opened by the current user that they can still open. """
        domain = [('user_id', '=', self.env.uid)]
        if res_model:
            domain.append(('res_model', '=', res_model))
        result = []
        # What the user archived is not offered again
        archived = {
            (progress.res_model, progress.res_id)
            for progress in self.env['support.progress'].search([('user_id', '=', self.env.uid), ('archived', '=', True)])
        }
        for recent in self.search(domain, limit=limit * 3 + len(archived)):
            if (recent.res_model, recent.res_id) in archived:
                continue
            record = self.env[recent.res_model].browse(recent.res_id).exists()
            if record and record._filtered_access('read') and (record.active if 'active' in record else True):
                result.append(recent)
                if len(result) == limit:
                    break
        return result
