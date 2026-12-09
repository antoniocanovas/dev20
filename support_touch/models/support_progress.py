from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .support_recent import RECENT_MODELS

# The elements whose progress is kept: the same as the recent ones
PROGRESS_MODELS = RECENT_MODELS
# Longest time saved of a video or an audio (seconds): 24 hours
MAX_POSITION = 24 * 3600


class SupportProgress(models.Model):
    """ What each user did with each element: archived it (it isn't offered any more until
    they bring it back to "In progress") and, for videos and podcasts, where they stopped, to go
    on from there. One row per user and element. """
    _name = 'support.progress'
    _description = "Progress of a user"
    _order = 'write_date desc, id desc'

    user_id = fields.Many2one('res.users', string="User", required=True, index=True, ondelete='cascade', default=lambda self: self.env.user)
    res_model = fields.Char(string="Model", required=True, index=True)
    res_id = fields.Many2oneReference(string="Record", model_field='res_model', required=True, index=True)
    archived = fields.Boolean(help="Archived by the user: not offered any more, but in the list of the archived ones.")
    date_archived = fields.Datetime(string="Archived on")
    position = fields.Float(string="Position (s)", help="Where the user stopped the video or the audio, in seconds.")
    duration = fields.Float(string="Duration (s)")
    company_id = fields.Many2one(
        'res.company', string="Company", required=True, index=True,
        default=lambda self: self.env.company,
    )

    _user_record_uniq = models.Constraint(
        'UNIQUE(user_id, res_model, res_id)',
        "The progress of an element is kept once per user.",
    )

    @api.constrains('res_model')
    def _check_res_model(self):
        for progress in self:
            if progress.res_model not in PROGRESS_MODELS:
                raise ValidationError(self.env._("The progress of this kind of element is not kept."))

    @api.model
    def _get(self, record, create=False):
        """ The progress of the current user on ``record`` (created if asked and missing). """
        record.ensure_one()
        progress = self.search([
            ('user_id', '=', self.env.uid), ('res_model', '=', record._name), ('res_id', '=', record.id),
        ], limit=1)
        if not progress and create:
            progress = self.create({
                'user_id': self.env.uid,
                'res_model': record._name,
                'res_id': record.id,
                'company_id': record.company_id.id,
            })
        return progress

    @api.model
    def _archived_ids(self, res_model):
        """ The ids of the elements of ``res_model`` archived by the current user. """
        return self.search([
            ('user_id', '=', self.env.uid), ('res_model', '=', res_model), ('archived', '=', True),
        ]).mapped('res_id')

    @api.model
    def _by_record(self, res_model, res_ids):
        """ The progress of the current user on some elements, by their id. """
        return {
            progress.res_id: progress
            for progress in self.search([
                ('user_id', '=', self.env.uid), ('res_model', '=', res_model), ('res_id', 'in', list(res_ids)),
            ])
        }

    @api.model
    def _set_archived(self, record, archived):
        progress = self._get(record, create=True)
        progress.write({
            'archived': bool(archived),
            'date_archived': fields.Datetime.now() if archived else False,
        })
        return progress

    @api.model
    def _set_position(self, record, position, duration=0.0):
        position = min(max(float(position), 0.0), MAX_POSITION)
        duration = min(max(float(duration or 0.0), 0.0), MAX_POSITION)
        progress = self._get(record, create=True)
        progress.write({'position': position, 'duration': duration or progress.duration})
        return progress
